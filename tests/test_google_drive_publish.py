from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from alquimista.errors import AlquimistaError, AuthenticationError
from alquimista.models import ConsolidationOptions
from alquimista.services.destinations import (
    DRIVE_SYNC_STATE_NAME,
    GOOGLE_DOC_MIME,
    GoogleDrivePublishService,
    extract_drive_folder_id,
    load_oauth_client_config,
)


class _FakeResponse:
    def __init__(self, status_code: int, payload: dict[str, Any] | None = None, text: str = "") -> None:
        self.status_code = status_code
        self._payload = payload or {}
        self.text = text or json.dumps(self._payload)

    def json(self) -> dict[str, Any]:
        return self._payload


class _FakeHttpSession:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.next_responses: list[_FakeResponse] = []

    def request(self, method: str, url: str, **kwargs: Any) -> _FakeResponse:
        self.calls.append({"method": method, "url": url, **kwargs})
        if self.next_responses:
            return self.next_responses.pop(0)
        return _FakeResponse(
            200,
            {"id": f"file_{len(self.calls)}", "name": "Doc", "webViewLink": "https://docs.google.com/document/d/abc"},
        )


def test_consolidation_options_presets() -> None:
    notebooklm = ConsolidationOptions.preset("notebooklm")
    assert notebooklm.grouping == "space"
    assert notebooklm.include_package_header is True
    assert notebooklm.demote_page_headings == 1

    single = ConsolidationOptions.preset("single_file")
    assert single.grouping == "single"

    by_module = ConsolidationOptions.preset("by_module")
    assert by_module.grouping == "source_module"

    with pytest.raises(ValueError):
        ConsolidationOptions.preset("desconhecido")


def test_extract_drive_folder_id() -> None:
    assert extract_drive_folder_id("1AbCdEf_123") == "1AbCdEf_123"
    assert (
        extract_drive_folder_id("https://drive.google.com/drive/u/0/folders/1AbCdEf_123?usp=sharing")
        == "1AbCdEf_123"
    )
    assert extract_drive_folder_id("https://drive.google.com/open?id=9ZzYyXx") == "9ZzYyXx"
    assert extract_drive_folder_id("") == ""
    with pytest.raises(AlquimistaError):
        extract_drive_folder_id("https://example.com/sem-pasta")


def test_load_oauth_client_config(tmp_path: Path) -> None:
    creds = tmp_path / "credentials.json"
    creds.write_text(
        json.dumps(
            {
                "installed": {
                    "client_id": "cid-123.apps.googleusercontent.com",
                    "client_secret": "secret-xyz",
                }
            }
        ),
        encoding="utf-8",
    )
    cfg = load_oauth_client_config(creds)
    assert cfg.client_id == "cid-123.apps.googleusercontent.com"
    assert cfg.client_secret == "secret-xyz"

    bad = tmp_path / "bad.json"
    bad.write_text("{}", encoding="utf-8")
    with pytest.raises(AuthenticationError):
        load_oauth_client_config(bad)


def test_google_drive_publish_create_skip_and_inplace_update(tmp_path: Path) -> None:
    pkg_dir = tmp_path / "arquivos_consolidados"
    pkg_dir.mkdir()
    doc_path = pkg_dir / "espaco_docs.md"
    doc_path.write_text("# Docs\n\nConteudo v1\n", encoding="utf-8")

    session = _FakeHttpSession()
    service = GoogleDrivePublishService(http_session=session)  # type: ignore[arg-type]

    # 1. First publish creates a Google Doc in the target folder
    plan1 = service.plan_publish(pkg_dir)
    assert len(plan1) == 1
    assert plan1[0].action == "create"

    report1 = service.publish_packages(
        pkg_dir,
        access_token="tok-1",
        folder_id="https://drive.google.com/drive/folders/FOLDER99",
        convert_to_google_doc=True,
    )
    assert report1.created == 1
    assert report1.updated == 0
    assert report1.unchanged == 0
    assert report1.failed == 0
    assert len(session.calls) == 1
    assert session.calls[0]["method"] == "POST"
    assert GOOGLE_DOC_MIME.encode("utf-8") in session.calls[0]["data"]
    assert b"FOLDER99" in session.calls[0]["data"]
    assert (pkg_dir / DRIVE_SYNC_STATE_NAME).is_file()

    # 2. Second publish without file changes skips network upload
    report2 = service.publish_packages(pkg_dir, access_token="tok-1")
    assert report2.unchanged == 1
    assert report2.created == 0
    assert report2.updated == 0
    assert len(session.calls) == 1  # No new HTTP call

    # 3. Updating local file triggers PATCH on the same file_id (preserves NotebookLM link)
    doc_path.write_text("# Docs\n\nConteudo v2 atualizado!\n", encoding="utf-8")
    plan3 = service.plan_publish(pkg_dir)
    assert plan3[0].action == "update"
    assert plan3[0].existing_file_id == "file_1"

    report3 = service.publish_packages(pkg_dir, access_token="tok-1")
    assert report3.updated == 1
    assert len(session.calls) == 2
    assert session.calls[1]["method"] == "PATCH"
    assert "/files/file_1?" in session.calls[1]["url"]


def test_google_drive_publish_recreates_on_404(tmp_path: Path) -> None:
    pkg_dir = tmp_path / "arquivos_consolidados"
    pkg_dir.mkdir()
    doc_path = pkg_dir / "modulo_a.md"
    doc_path.write_text("# Modulo A v1\n", encoding="utf-8")

    session = _FakeHttpSession()
    service = GoogleDrivePublishService(http_session=session)  # type: ignore[arg-type]
    service.publish_packages(pkg_dir, access_token="tok-1")

    doc_path.write_text("# Modulo A v2\n", encoding="utf-8")
    session.next_responses = [
        _FakeResponse(404, {"error": "not found"}),
        _FakeResponse(
            200,
            {
                "id": "file_recreated",
                "name": "modulo_a",
                "webViewLink": "https://docs.google.com/d/new",
            },
        ),
    ]
    report = service.publish_packages(pkg_dir, access_token="tok-1")
    assert report.created == 1
    assert report.failed == 0
    assert report.files[0].file_id == "file_recreated"


def test_results_page_and_drive_dialog_ui(qtbot: Any, tmp_path: Path) -> None:
    from alquimista.storage import PACKAGE_INDEX_NAME
    from alquimista.ui.dialogs.drive_publish_dialog import GoogleDrivePublishDialog
    from alquimista.ui.main_window import MainWindow

    out_dir = tmp_path / "saida"
    pkg_dir = out_dir / "arquivos_consolidados"
    pkg_dir.mkdir(parents=True)
    (pkg_dir / "espaco_docs.md").write_text("# Docs\n", encoding="utf-8")
    (pkg_dir / PACKAGE_INDEX_NAME).write_text(
        json.dumps(
            {
                "packages": [
                    {
                        "filename": "espaco_docs.md",
                        "pages": 4,
                        "characters": 1200,
                        "content_hash": "abc123",
                        "change_status": "updated",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    window = MainWindow()
    qtbot.addWidget(window)
    window.project.output_dir = str(out_dir)
    window._show_page("results")
    assert hasattr(window, "result_drive_button")
    assert hasattr(window, "open_drive_publish_dialog")

    dialog = GoogleDrivePublishDialog(window, pkg_dir)
    qtbot.addWidget(dialog)
    assert dialog.table.rowCount() == 1
    assert dialog.table.item(0, 1).text() == "espaco_docs.md"
    dialog.close()

    window.dirty = False
    window.close()
