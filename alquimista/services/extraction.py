from __future__ import annotations

import threading
import time
from collections import Counter, defaultdict
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from functools import partial
from pathlib import Path
from typing import Any

from ..errors import (
    AlquimistaError,
    AuthenticationError,
    ExtractionCancelledError,
)
from ..image_text import image_text_reader
from ..markdown import (
    ImageReader,
    KnowledgeDocumentRenderer,
    images_as_text,
    sha256_text,
)
from ..models import (
    EntryStatus,
    KnowledgeDocumentMetadata,
    ManifestDocument,
    ManifestEntry,
    ProjectConfig,
    SourceConfig,
    now_iso,
    stable_json_hash,
)
from ..reports import ContainerReport, DocumentResult, ExecutionReport, SourceReport
from ..runtime import CancellationToken, LogCallback, ProgressCallback
from ..storage import (
    FAILURES_NAME,
    MANIFEST_NAME,
    REPORT_NAME,
    FileTransaction,
    ManifestStore,
    append_history,
    confined_path,
)
from .helpers import sanitize_filename
from .runtime import SelectedDocumentRef, SourceRuntime

# Finished documents are published (files + manifest) every N written files, so a
# crash loses at most this many. ponytail: each checkpoint rewrites the whole
# manifest JSON; append-only journal if manifests grow far beyond ~10k entries.
CHECKPOINT_FILES = 50


class ExtractionService:
    def __init__(
        self,
        project: ProjectConfig,
        runtimes: list[SourceRuntime],
        project_dir: Path,
        *,
        partial_update_keys: set[str] | None = None,
        token: CancellationToken | None = None,
        log: LogCallback | None = None,
        progress: ProgressCallback | None = None,
    ) -> None:
        self.project = project
        self.runtimes = runtimes
        self.project_dir = project_dir.resolve()
        self.partial_update_keys = partial_update_keys
        self.output_dir = (
            Path(project.output_dir).resolve()
            if Path(project.output_dir).is_absolute()
            else (self.project_dir / project.output_dir).resolve()
        )
        self.token = token or CancellationToken()
        self.log = log or (lambda _message: None)
        self.progress = progress or (lambda _done, _total, _item: None)
        self.store = ManifestStore(
            self.output_dir / MANIFEST_NAME,
            project,
            log=self.log,
        )
        self._paths_lock = threading.Lock()
        self._assigned_relative_paths: dict[str, str] = {}

    @staticmethod
    def _unique_legacy_aliases(entries: list[ManifestEntry]) -> dict[str, ManifestEntry]:
        aliases: dict[str, ManifestEntry] = {}
        ambiguous: set[str] = set()
        for entry in entries:
            if not entry.page_id:
                continue
            # Disambiguated 3-part alias (preferred when container_id is known).
            if entry.container_id:
                full_alias = f"{entry.source_id}:{entry.container_id}:{entry.page_id}"
                if full_alias in aliases and aliases[full_alias] is not entry:
                    ambiguous.add(full_alias)
                else:
                    aliases[full_alias] = entry
            # Legacy 2-part alias kept as a last-resort fallback for manifests
            # written before container_id existed. It is deliberately dropped
            # when ambiguous (same page_id under the same source but different
            # containers) so a stale entry never silently shadows the wrong doc.
            alias = f"{entry.source_id}:{entry.page_id}"
            if alias in aliases and aliases[alias] is not entry:
                ambiguous.add(alias)
            else:
                aliases[alias] = entry
        for alias in ambiguous:
            aliases.pop(alias, None)
        return aliases

    def _relative_page_path(
        self, source: SourceConfig, metadata: dict[str, Any]
    ) -> Path:
        base = Path(self.project.extraction.pages_subdir)
        source_part = sanitize_filename(source.source_slug)
        space_part = sanitize_filename(metadata["space_key"] or "sem_espaco")
        title_part = sanitize_filename(metadata.get("title") or "Sem título")
        filename = f"{title_part}.md"
        layout = self.project.extraction.path_layout
        if layout == "source":
            relative = base / source_part / filename
        elif layout == "space":
            relative = base / space_part / filename
        elif layout == "flat":
            relative = base / f"{source_part}_{filename}"
        else:
            relative = base / source_part / space_part / filename
        key = relative.as_posix().casefold()
        with self._paths_lock:
            previous_page = self._assigned_relative_paths.get(key)
            if previous_page and previous_page != str(metadata["page_id"]):
                relative = relative.with_name(
                    f"{title_part}_{sanitize_filename(str(metadata['page_id']), 32)}.md"
                )
            self._assigned_relative_paths[relative.as_posix().casefold()] = str(metadata["page_id"])
        return relative

    @staticmethod
    def _metadata_hash(metadata: dict[str, Any]) -> str:
        return stable_json_hash(
            {
                key: metadata.get(key)
                for key in (
                    "source_name",
                    "source_type",
                    "container_id",
                    "container_type",
                    "container_name",
                    "document_id",
                    "space_key",
                    "space_name",
                    "root_page_id",
                    "root_title",
                    "title",
                    "module",
                    "submodule",
                    "path",
                    "source_url",
                    "confluence_version",
                    "updated_at",
                    "etag",
                    "author",
                    "labels",
                )
            }
        )

    def _structured_report(
        self,
        *,
        started: float,
        collected_at: str,
        current: dict[str, ManifestEntry],
        discovered_keys: set[str],
        selected_keys: set[str],
        counters: Counter[str],
        failures: dict[str, dict[str, str]],
    ) -> dict[str, Any]:
        """Build the stable report model while preserving legacy counters."""
        report = ExecutionReport.start(
            self.project.project_name,
            str(self.output_dir),
            str(self.store.path),
        )
        report.executed_at = collected_at
        report.duration_seconds = round(time.monotonic() - started, 2)
        report.pages_found = len(discovered_keys)
        report.pages_selected = len(selected_keys)
        report.counters = dict(counters)
        report.failures = len(failures)
        entries_by_source: dict[str, list[ManifestEntry]] = defaultdict(list)
        for entry in current.values():
            entries_by_source[entry.source_id].append(entry)
        for runtime in self.runtimes:
            source_entries = entries_by_source.get(runtime.source.id, [])
            containers: list[ContainerReport] = []
            for container_id, documents in (runtime.documents_by_container or {}).items():
                selected_documents = [
                    item for item in source_entries
                    if item.container_id == container_id and item.selected
                ]
                c_obj = (runtime.containers or {}).get(container_id)
                c_name = str(
                    getattr(c_obj, "name", None)
                    or (c_obj.get("name") if isinstance(c_obj, dict) else None)
                    or container_id
                )
                containers.append(
                    ContainerReport(
                        source_id=runtime.source.id,
                        source_type=runtime.source.source_type,
                        container_id=container_id,
                        name=c_name,
                        documents_found=len(documents),
                        documents_selected=len(selected_documents),
                        documents=[
                            DocumentResult(
                                source_id=item.source_id,
                                source_type=item.source_type,
                                container_id=item.container_id,
                                document_id=item.document_id or item.page_id,
                                title=item.title,
                                status=item.status.value,
                                error=item.error_message,
                                markdown_path=item.markdown_path,
                            )
                            for item in selected_documents
                        ],
                    )
                )
            report.sources.append(
                SourceReport(
                    source_id=runtime.source.id,
                    source_type=runtime.source.source_type,
                    name=runtime.source.name,
                    containers=containers,
                )
            )
        return report.as_dict()

    @staticmethod
    def _summary_value(summary: Any, name: str, default: Any = None) -> Any:
        if isinstance(summary, dict):
            return summary.get(name, default)
        return getattr(summary, name, default)

    def _summary_metadata(
        self,
        runtime: SourceRuntime,
        summary: Any,
        *,
        container_id: str,
        document_id: str,
        document_key: str,
    ) -> dict[str, Any]:
        """Build a manifest-compatible fallback from discovery metadata."""
        updated_at = self._summary_value(summary, "updated_at")
        created_at = self._summary_value(summary, "created_at")

        def iso(value: Any) -> str | None:
            return value.isoformat() if hasattr(value, "isoformat") else (str(value) if value else None)

        source = runtime.source
        title = str(self._summary_value(summary, "title", document_id) or document_id)
        path = list(self._summary_value(summary, "path", []) or [])
        return {
            "source_id": source.id,
            "source_type": source.source_type,
            "container_id": container_id,
            "container_type": "space",
            "container_name": str(
                self._summary_value(summary, "container_name", "")
                or source.space_name
                or container_id
            ),
            "document_id": document_id,
            "parent_id": self._summary_value(summary, "parent_id"),
            "page_id": document_id,
            "document_key": document_key,
            "title": title,
            "source_url": str(self._summary_value(summary, "original_url", "") or ""),
            "source_name": source.name,
            "space_key": source.space_key or container_id,
            "space_name": source.space_name,
            "path": path,
            "ancestors": list(self._summary_value(summary, "ancestors", []) or []),
            "created_at": iso(created_at),
            "updated_at": iso(updated_at),
            "etag": self._summary_value(summary, "etag"),
            "document_type": str(self._summary_value(summary, "document_type", "document")),
            "metadata": dict(self._summary_value(summary, "metadata", {}) or {}),
        }

    @staticmethod
    def _canonical_entry_key(entry: ManifestEntry, project: ProjectConfig) -> str:
        del project
        container = str(entry.container_id or entry.space_key or "__legacy__")
        document = str(entry.document_id or entry.page_id)
        return f"{entry.source_id}:{container}:{document}"

    @staticmethod
    def _key_matches(
        key: str,
        candidates: set[str],
        *,
        source_id: str | None = None,
        container_id: str | None = None,
        document_id: str | None = None,
    ) -> bool:
        if key in candidates:
            return True
        if source_id is None or document_id is None:
            return False
        aliases = {f"{source_id}:{document_id}"}
        if container_id:
            aliases.add(f"{source_id}:{container_id}:{document_id}")
        return bool(aliases.intersection(candidates))

    def _effective_keys(self, runtime: SourceRuntime) -> list[str]:
        if self.partial_update_keys is None:
            return list(runtime.selected_page_ids)
        result: list[str] = []
        for key in runtime.selected_page_ids:
            parts = key.split(":", 2)
            if len(parts) != 3:
                if key in self.partial_update_keys:
                    result.append(key)
                continue
            if self._key_matches(
                key,
                self.partial_update_keys,
                source_id=parts[0],
                container_id=parts[1],
                document_id=parts[2],
            ):
                result.append(key)
        return result

    def _reconcile_manifest(
        self,
        *,
        previous: dict[str, ManifestEntry],
        current: dict[str, ManifestEntry],
        discovered_keys: set[str],
        selected_keys: set[str],
        complete_containers: set[tuple[str, str]],
        counters: Counter[str],
        transaction: FileTransaction,
        collected_at: str,
    ) -> None:
        """Apply one manifest lifecycle to both extraction algorithms."""
        configured = {source.id: source for source in self.project.sources}
        enabled = {source.id for source in self.project.sources if source.enabled}
        current_canonical = {
            self._canonical_entry_key(entry, self.project): key
            for key, entry in current.items()
        }
        for key, old in previous.items():
            canonical = self._canonical_entry_key(old, self.project)
            if canonical in current_canonical or key in current:
                continue
            if self.partial_update_keys is not None and not self._key_matches(
                canonical,
                self.partial_update_keys,
                source_id=old.source_id,
                container_id=old.container_id or old.space_key,
                document_id=old.document_id or old.page_id,
            ):
                current[key] = old.model_copy(deep=True)
                continue

            entry = old.model_copy(deep=True)
            if old.source_id not in configured:
                entry.status = EntryStatus.SOURCE_REMOVED
                counters[EntryStatus.SOURCE_REMOVED.value] += 1
            elif old.source_id not in enabled:
                entry.status = EntryStatus.SOURCE_DISABLED
                counters[EntryStatus.SOURCE_DISABLED.value] += 1
            elif canonical in discovered_keys and canonical not in selected_keys:
                entry.status = EntryStatus.UNSELECTED
                counters[EntryStatus.UNSELECTED.value] += 1
                page_path = (
                    confined_path(self.output_dir, entry.markdown_path)
                    if entry.markdown_path
                    else None
                )
                if self.project.extraction.cleanup_unselected_files and page_path:
                    transaction.stage_delete(page_path)
                if not self.project.extraction.keep_unselected_manifest_entries:
                    continue
            elif (
                self.project.extraction.detect_remote_removals
                and (old.source_id, str(old.container_id or old.space_key or "__legacy__"))
                in complete_containers
            ):
                entry.status = EntryStatus.REMOVED
                counters[EntryStatus.REMOVED.value] += 1
                page_path = (
                    confined_path(self.output_dir, entry.markdown_path)
                    if entry.markdown_path
                    else None
                )
                if self.project.extraction.delete_removed_files and page_path:
                    transaction.stage_delete(page_path)
            else:
                # A partial snapshot cannot prove that a remote document is gone.
                current[key] = old.model_copy(deep=True)
                continue
            entry.active = False
            entry.selected = False
            entry.checked_at = collected_at
            entry.packages = []
            current[key] = entry

    def _has_preserved_markdown(self, old: ManifestEntry | None) -> bool:
        if old is None or not old.markdown_path.strip():
            return False
        if old.status in {
            EntryStatus.FAILED,
            EntryStatus.EMPTY_SKIPPED,
            EntryStatus.REMOVED,
            EntryStatus.UNSELECTED,
            EntryStatus.SOURCE_DISABLED,
            EntryStatus.SOURCE_REMOVED,
        }:
            return False
        return confined_path(self.output_dir, old.markdown_path).is_file()

    def _record_failure(
        self,
        *,
        runtime: SourceRuntime,
        summary: Any,
        key: str,
        container_id: str,
        document_id: str,
        old: ManifestEntry | None,
        exc: Exception,
        collected_at: str,
        current: dict[str, ManifestEntry],
        failures: dict[str, dict[str, str]],
        counters: Counter[str],
    ) -> None:
        self.log(
            f"Falha ao extrair página {document_id} ({self._summary_value(summary, 'title', document_id)}) "
            f"da fonte {runtime.source.name}: {exc}"
        )
        failures[key] = {
            "source": runtime.source.name,
            "page_id": document_id,
            "title": str(self._summary_value(summary, "title", document_id) or document_id),
            "error": str(exc),
        }
        if (
            self.project.extraction.preserve_previous_on_error
            and self._has_preserved_markdown(old)
        ):
            assert old is not None
            entry = old.model_copy(deep=True)
            entry.status = EntryStatus.PRESERVED_AFTER_ERROR
            entry.error_message = str(exc)
            entry.checked_at = collected_at
        else:
            entry = ManifestEntry(
                **self._summary_metadata(
                    runtime,
                    summary,
                    container_id=container_id,
                    document_id=document_id,
                    document_key=key,
                ),
                checked_at=collected_at,
                status=EntryStatus.FAILED,
                error_message=str(exc),
                active=True,
                selected=True,
            )
        current[key] = entry
        counters[entry.status.value] += 1

    def _unchanged_by_summary(
        self, summary: Any, old: ManifestEntry | None, transform_hash: str, path: Path | None = None
    ) -> bool:
        """True when the listing proves the local copy (``path``, default the old one) is current."""
        summary_updated = self._summary_value(summary, "updated_at")
        summary_updated_text = (
            summary_updated.isoformat()
            if hasattr(summary_updated, "isoformat")
            else summary_updated
        )
        summary_etag = self._summary_value(summary, "etag")
        return bool(
            old
            and summary_updated_text
            and (not summary_etag or old.etag == summary_etag)
            and old.updated_at == summary_updated_text
            and old.transform_config_hash == transform_hash
            and old.markdown_path
            and (path or confined_path(self.output_dir, old.markdown_path)).exists()
        )

    @staticmethod
    def _fetch_document(
        connector: Any, document_id: str, container_id: str, image_reader: ImageReader | None = None
    ) -> Any:
        try:
            document = connector.get_document(document_id, container_id=container_id)
        except TypeError as exc:
            if "container_id" not in str(exc):
                raise
            document = connector.get_document(document_id)
        if image_reader is not None and isinstance(getattr(document, "content", None), str):
            # Read the images here, in the download thread; rendering then hits the reader cache.
            images_as_text(document.content, image_reader)
        return document

    def _extract_generic_document(
        self,
        *,
        runtime: SourceRuntime,
        fetch: Callable[[], Any],
        summary: Any,
        key: str,
        container_id: str,
        document_id: str,
        old: ManifestEntry | None,
        renderer: KnowledgeDocumentRenderer,
        transform_hash: str,
        collected_at: str,
        transaction: FileTransaction,
        counters: Counter[str],
    ) -> ManifestEntry:
        if self._unchanged_by_summary(summary, old, transform_hash):
            assert old is not None
            entry = old.model_copy(deep=True)
            entry.status = EntryStatus.UNCHANGED
            entry.checked_at = collected_at
            entry.active = True
            entry.selected = True
            entry.error_message = ""
            counters[EntryStatus.UNCHANGED.value] += 1
            return entry
        document = fetch()
        prepared = renderer.prepare(
            document,
            runtime.source,
            metadata_overrides={"container_id": container_id, "document_key": key},
        )
        normalized = prepared.metadata
        relative = self._relative_page_path(runtime.source, normalized)
        absolute = confined_path(self.output_dir, relative)
        metadata_hash = self._metadata_hash(normalized)
        if self._unchanged_by_summary(summary, old, transform_hash, absolute):
            assert old is not None
            entry = old.model_copy(deep=True)
            entry.status = EntryStatus.UNCHANGED
            entry.checked_at = collected_at
            entry.active = True
            entry.selected = True
            entry.error_message = ""
            counters[EntryStatus.UNCHANGED.value] += 1
            return entry
        if (
            old
            and self.project.extraction.use_version_shortcut
            and not self.project.extraction.force_reprocess
            # Without a date or ETag (local files, some APIs) "same version" proves
            # nothing; fall through and compare the content hash.
            and (normalized.get("etag") or normalized.get("updated_at"))
            and (not normalized.get("etag") or old.etag == normalized.get("etag"))
            and old.updated_at == normalized.get("updated_at")
            and old.metadata_hash == metadata_hash
            and old.transform_config_hash == transform_hash
            and absolute.exists()
        ):
            entry = old.model_copy(deep=True)
            entry.status = EntryStatus.UNCHANGED
            entry.checked_at = collected_at
            entry.active = True
            entry.selected = True
            entry.error_message = ""
            counters[EntryStatus.UNCHANGED.value] += 1
            return entry
        content = prepared.content
        if not content and not self.project.markdown.include_empty_pages:
            counters[EntryStatus.EMPTY_SKIPPED.value] += 1
            if old:
                entry = old.model_copy(deep=True)
                entry.status = EntryStatus.EMPTY_SKIPPED
                entry.checked_at = collected_at
                entry.error_message = ""
                entry.active = False
                entry.selected = True
                entry.packages = []
            else:
                entry = ManifestEntry(
                    **normalized,
                    checked_at=collected_at,
                    status=EntryStatus.EMPTY_SKIPPED,
                    active=False,
                    selected=True,
                )
            return entry
        content_hash = prepared.content_hash
        old_file_exists = bool(
            old
            and old.markdown_path
            and confined_path(self.output_dir, old.markdown_path).exists()
        )
        if old is None:
            status = EntryStatus.NEW
        elif old.content_hash != content_hash:
            status = EntryStatus.UPDATED
        elif not absolute.exists() and not old_file_exists:
            status = EntryStatus.REPAIRED
        elif old.transform_config_hash != transform_hash:
            status = EntryStatus.FORMAT_UPDATED
        elif old.metadata_hash != metadata_hash:
            status = EntryStatus.METADATA_UPDATED
        elif not absolute.exists():
            status = EntryStatus.REPAIRED
        else:
            status = EntryStatus.UNCHANGED
        output = renderer.render_prepared(prepared, collected_at, status.value)
        if status != EntryStatus.UNCHANGED or not absolute.exists():
            transaction.stage_text(absolute, output)
        if old and old.markdown_path and old.markdown_path != relative.as_posix():
            old_path = confined_path(self.output_dir, old.markdown_path)
            if old_path != absolute:
                transaction.stage_delete(old_path)
        entry = ManifestEntry(
            **normalized,
            collected_at=collected_at,
            checked_at=collected_at,
            first_collected_at=old.first_collected_at if old else collected_at,
            last_successful_at=collected_at,
            content_hash=content_hash,
            metadata_hash=metadata_hash,
            transform_config_hash=transform_hash,
            document_hash=sha256_text(output),
            markdown_path=relative.as_posix(),
            packages=old.packages if old else [],
            status=status,
            error_message="",
            active=True,
            selected=True,
        )
        counters[status.value] += 1
        return entry

    def _run_generic(self, transaction: FileTransaction) -> dict[str, Any]:
        """Run extraction through the platform-neutral connector contract."""
        started = time.monotonic()
        previous_document = self.store.load()
        previous = {entry.document_key: entry for entry in previous_document.entries}
        legacy_aliases = self._unique_legacy_aliases(previous_document.entries)
        current: dict[str, ManifestEntry] = {}
        failures: dict[str, dict[str, str]] = {}
        counters: Counter[str] = Counter()
        transform_hash = self.project.markdown.signature()
        collected_at = now_iso()
        discovered_keys: set[str] = set()
        selected_keys: set[str] = set()
        total = sum(
            len(runtime.selected_page_ids)
            for runtime in self.runtimes
            if runtime.source.enabled
        )
        completed = 0
        if self.store.path.exists():
            transaction.stage_text(
                self.store.path.with_suffix(self.store.path.suffix + ".bak"),
                self.store.path.read_text(encoding="utf-8"),
            )

        def checkpoint() -> None:
            """Publish finished documents so a crash or cancel does not lose them."""
            nonlocal transaction
            self._stage_manifest(
                transaction,
                previous=previous,
                current=dict(current),
                discovered_keys=discovered_keys,
                selected_keys=selected_keys,
                counters=Counter(),
                collected_at=collected_at,
            )
            transaction.commit()
            transaction = FileTransaction(self.output_dir)

        try:
            for runtime in self.runtimes:
                self.token.check()
                if not runtime.source.enabled or runtime.connector is None:
                    continue
                connector = runtime.connector
                markdown = self.project.markdown
                image_reader = (
                    image_text_reader(connector) if markdown.images_as_text and markdown.read_image_text else None
                )
                renderer = KnowledgeDocumentRenderer(markdown, image_reader)
                workers = self.project.extraction.parallel_downloads
                pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix="alquimista-fetch")
                try:
                    refs = list(runtime.selected_documents)
                    if not refs:
                        refs = [
                            SelectedDocumentRef(
                                source_id=runtime.source.id,
                                container_id=parts[1],
                                document_id=parts[2],
                                metadata=(runtime.documents_by_container or {})
                                .get(parts[1], {})
                                .get(parts[2]),
                            )
                            for key in self._effective_keys(runtime)
                            if len(parts := key.split(":", 2)) == 3
                        ]
                    if self.partial_update_keys is not None:
                        refs = [
                            item
                            for item in refs
                            if self._key_matches(
                                item.document_key,
                                self.partial_update_keys,
                                source_id=item.source_id,
                                container_id=item.container_id,
                                document_id=item.document_id,
                            )
                        ]
                    downloads: dict[int, Future[Any]] = {}
                    refs = [ref for ref in refs if ref.source_id == runtime.source.id]
                    olds = [
                        previous.get(ref.document_key)
                        or legacy_aliases.get(f"{runtime.source.id}:{ref.container_id}:{ref.document_id}")
                        or legacy_aliases.get(f"{runtime.source.id}:{ref.document_id}")
                        for ref in refs
                    ]
                    summaries = [
                        ref.metadata
                        or (runtime.documents_by_container or {}).get(ref.container_id, {}).get(ref.document_id)
                        for ref in refs
                    ]
                    ahead = 0
                    for position, ref in enumerate(refs):
                        self.token.check()
                        # Download up to 2x workers documents ahead; rendering, naming and
                        # staging stay on this thread, in order, so paths stay deterministic.
                        while ahead < min(position + 2 * workers, len(refs)):
                            if summaries[ahead] is None or not self._unchanged_by_summary(
                                summaries[ahead], olds[ahead], transform_hash
                            ):
                                downloads[ahead] = pool.submit(
                                    self._fetch_document,
                                    connector,
                                    refs[ahead].document_id,
                                    refs[ahead].container_id,
                                    image_reader,
                                )
                            ahead += 1
                        download = downloads.pop(position, None)
                        key = ref.document_key
                        container_id = ref.container_id
                        document_id = ref.document_id
                        summary = summaries[position]
                        if summary is None:
                            summary = KnowledgeDocumentMetadata(
                                id=document_id,
                                container_id=container_id,
                                title=document_id,
                                metadata={"synthetic": True},
                            )
                        discovered_keys.add(key)
                        selected_keys.add(key)
                        completed += 1
                        summary_title = str(
                            self._summary_value(summary, "title", document_id) or document_id
                        )
                        self.progress(completed, total, summary_title)
                        self.log(f"{runtime.source.name} [{completed}/{total}] {summary_title}")
                        # Prefer the disambiguated 3-part legacy alias when the
                        # container is known, then fall back to the 2-part alias
                        # for manifests written before container_id existed.
                        old = olds[position]
                        try:
                            current[key] = self._extract_generic_document(
                                runtime=runtime,
                                fetch=download.result
                                if download
                                else partial(self._fetch_document, connector, document_id, container_id, image_reader),
                                summary=summary,
                                key=key,
                                container_id=container_id,
                                document_id=document_id,
                                old=old,
                                renderer=renderer,
                                transform_hash=transform_hash,
                                collected_at=collected_at,
                                transaction=transaction,
                                counters=counters,
                            )
                        except (ExtractionCancelledError, AuthenticationError):
                            # An expired token/session fails every remaining document
                            # the same way: stop and keep what is done.
                            raise
                        except Exception as exc:
                            self._record_failure(
                                runtime=runtime,
                                summary=summary,
                                key=key,
                                container_id=container_id,
                                document_id=document_id,
                                old=old,
                                exc=exc,
                                collected_at=collected_at,
                                current=current,
                                failures=failures,
                                counters=counters,
                            )
                        if len(transaction.staged) >= CHECKPOINT_FILES:
                            checkpoint()

                finally:
                    pool.shutdown(wait=True, cancel_futures=True)
                    connector.close()
        except (ExtractionCancelledError, AuthenticationError) as exc:
            reason = "cancelada" if isinstance(exc, ExtractionCancelledError) else f"interrompida ({exc})"
            self.log(f"Extração {reason}; salvando os documentos já concluídos.")
            self._stage_manifest(
                transaction,
                previous=previous,
                current=current,
                discovered_keys=discovered_keys,
                selected_keys=selected_keys,
                counters=counters,
                collected_at=collected_at,
            )
            transaction.stage_json(self.output_dir / FAILURES_NAME, failures)
            transaction.commit()
            self._record_history(
                self._structured_report(
                    started=started,
                    collected_at=collected_at,
                    current=current,
                    discovered_keys=discovered_keys,
                    selected_keys=selected_keys,
                    counters=counters,
                    failures=failures,
                ),
                "cancelled" if isinstance(exc, ExtractionCancelledError) else "interrupted",
            )
            raise
        else:
            manifest = self._stage_manifest(
                transaction,
                previous=previous,
                current=current,
                discovered_keys=discovered_keys,
                selected_keys=selected_keys,
                counters=counters,
                collected_at=collected_at,
            )
            transaction.stage_json(self.output_dir / FAILURES_NAME, failures)
            report = self._structured_report(
                started=started,
                collected_at=collected_at,
                current=current,
                discovered_keys=discovered_keys,
                selected_keys=selected_keys,
                counters=counters,
                failures=failures,
            )
            transaction.stage_json(self.output_dir / REPORT_NAME, report)
            transaction.commit()
        finally:
            transaction.close()
        try:
            self.store.index.rebuild(manifest)
        except Exception as exc:
            self.log(f"Índice SQLite não atualizado; o manifesto JSON permanece válido: {exc}")
        self._record_history(report, "completed")
        self.log("Extração concluída.")
        return report

    def _record_history(self, report: dict[str, Any], status: str) -> None:
        try:
            append_history(self.output_dir, report, status=status)
        except OSError as exc:
            self.log(f"Histórico de execuções não atualizado: {exc}")

    def _stage_manifest(
        self,
        transaction: FileTransaction,
        *,
        previous: dict[str, ManifestEntry],
        current: dict[str, ManifestEntry],
        discovered_keys: set[str],
        selected_keys: set[str],
        counters: Counter[str],
        collected_at: str,
    ) -> ManifestDocument:
        self._reconcile_manifest(
            previous=previous,
            current=current,
            discovered_keys=discovered_keys,
            selected_keys=selected_keys,
            complete_containers=set(),
            counters=counters,
            transaction=transaction,
            collected_at=collected_at,
        )
        manifest = ManifestDocument(
            project_id=self.project.project_id,
            project_name=self.project.project_name,
            generated_at=collected_at,
            entries=sorted(
                current.values(),
                key=lambda item: (
                    item.source_name.casefold(),
                    [part.casefold() for part in item.path],
                    item.title.casefold(),
                ),
            ),
        )
        transaction.stage_json(self.store.path, manifest.model_dump(mode="json"))
        return manifest

    def run(self) -> dict[str, Any]:
        self.log(
            f"[Extração] Iniciando: saída={self.output_dir}; "
            f"manifesto={self.store.path}; runtimes={len(self.runtimes)}"
        )
        self.output_dir.mkdir(parents=True, exist_ok=True)
        with FileTransaction(self.output_dir) as transaction:
            return self._run(transaction)

    def _run(self, transaction: FileTransaction) -> dict[str, Any]:
        if any(runtime.connector is None for runtime in self.runtimes):
            raise AlquimistaError("Todo runtime de extração precisa de um conector.")
        return self._run_generic(transaction)


__all__ = ["ExtractionService"]
