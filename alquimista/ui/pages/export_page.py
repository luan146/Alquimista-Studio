from __future__ import annotations

import json
from collections import defaultdict
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...services.destinations import DRIVE_SYNC_STATE_NAME, GoogleDriveOAuthManager
from ...services.helpers import sanitize_filename
from ...storage import MANIFEST_NAME, PACKAGE_INDEX_NAME, ManifestStore
from ..components import button, card, page_header

EXPORT_MODES = [
    (
        "by_section",
        "1 arquivo por seção principal (Recomendado)",
        "Cada página/pasta principal vira 1 arquivo juntando todas as subpáginas dentro dela.",
        "module",
        1,
    ),
    (
        "single",
        "Tudo em 1 arquivo único",
        "Junta todas as páginas selecionadas em um único arquivo Markdown.",
        "single",
        1,
    ),
    (
        "by_space",
        "1 arquivo por espaço inteiro",
        "Cada espaço ou categoria do site gera um único arquivo consolidado.",
        "space",
        1,
    ),
]


def build_export_page(window: Any) -> QWidget:
    page, layout = page_header(
        "Exportar e consolidar",
        "Escolha como juntar suas páginas, defina onde salvar e execute tudo em um único passo.",
        "→",
    )

    splitter = QSplitter(Qt.Orientation.Horizontal)

    # LEFT COLUMN: Simple 3-step controls
    left_scroll = QScrollArea()
    left_scroll.setWidgetResizable(True)
    left_scroll.setFrameShape(QFrame.Shape.NoFrame)
    left_host = QWidget()
    left_layout = QVBoxLayout(left_host)
    left_layout.setContentsMargins(0, 0, 10, 0)
    left_layout.setSpacing(12)

    # Block 1: How to combine pages (3 visual cards)
    mode_card, mode_layout = card()
    mode_layout.setContentsMargins(16, 14, 16, 14)
    mode_layout.setSpacing(8)

    mode_title = QLabel("1. Como juntar suas páginas?")
    mode_title.setStyleSheet("font-size: 10.5pt; font-weight: 700;")
    mode_layout.addWidget(mode_title)

    window.export_mode_group = QButtonGroup(page)
    window.export_mode_group.setExclusive(True)
    window.export_mode_buttons = {}

    for mode_key, title_text, desc_text, grouping, depth in EXPORT_MODES:
        choice_btn = QPushButton(f"{title_text}\n{desc_text}")
        choice_btn.setObjectName("exportModeCard")
        choice_btn.setCheckable(True)
        choice_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        choice_btn.clicked.connect(
            lambda _checked=False, g=grouping, d=depth: window.apply_export_grouping(g, d)
        )
        window.export_mode_group.addButton(choice_btn)
        window.export_mode_buttons[mode_key] = choice_btn
        mode_layout.addWidget(choice_btn)

    adv_row = QHBoxLayout()
    adv_row.addStretch()
    adv_btn = button(
        "Personalizar agrupamento e limites...",
        lambda: window._show_page("consolidation"),
    )
    adv_btn.setObjectName("markdownTextButton")
    adv_row.addWidget(adv_btn)
    mode_layout.addLayout(adv_row)
    left_layout.addWidget(mode_card)

    # Block 2: Where to save (Local folder + optional Google Drive)
    dest_card, dest_layout = card()
    dest_layout.setContentsMargins(16, 14, 16, 14)
    dest_layout.setSpacing(10)

    dest_title = QLabel("2. Onde salvar?")
    dest_title.setStyleSheet("font-size: 10.5pt; font-weight: 700;")
    dest_layout.addWidget(dest_title)

    folder_row = QHBoxLayout()
    folder_row.setSpacing(6)
    window.export_output_dir = QLineEdit()
    window.export_output_dir.setPlaceholderText("Escolha a pasta de saída no computador")
    window.export_output_dir.textEdited.connect(window._export_output_dir_edited)
    folder_row.addWidget(window.export_output_dir, 1)
    folder_row.addWidget(button("Escolher", window.choose_output))
    folder_row.addWidget(button("Abrir", window.open_output))
    dest_layout.addLayout(folder_row)

    # Google Drive toggle
    drive_box = QFrame()
    drive_box.setObjectName("syncStatCard")
    drive_layout = QVBoxLayout(drive_box)
    drive_layout.setContentsMargins(12, 10, 12, 10)
    drive_layout.setSpacing(6)

    drive_top = QHBoxLayout()
    window.export_publish_drive_chk = QCheckBox(
        "Enviar e atualizar automaticamente no Google Drive (Google Docs)"
    )
    window.export_publish_drive_chk.toggled.connect(
        lambda _checked: refresh_export_primary_button(window)
    )
    drive_top.addWidget(window.export_publish_drive_chk, 1)
    window.export_drive_badge = QLabel("Não conectado")
    window.export_drive_badge.setObjectName("syncScopeBadge")
    drive_top.addWidget(window.export_drive_badge)
    drive_layout.addLayout(drive_top)

    drive_sub = QHBoxLayout()
    drive_hint = QLabel(
        "Atualiza o mesmo Google Doc no lugar para sincronizar no NotebookLM sem re-upload."
    )
    drive_hint.setObjectName("subtitle")
    drive_hint.setWordWrap(True)
    drive_sub.addWidget(drive_hint, 1)
    drive_sub.addWidget(
        button("Configurar Drive", window.open_drive_publish_dialog)
    )
    drive_layout.addLayout(drive_sub)
    dest_layout.addWidget(drive_box)
    left_layout.addWidget(dest_card)

    # Block 3: Execute
    run_card, run_layout = card()
    run_layout.setContentsMargins(16, 14, 16, 14)
    run_layout.setSpacing(10)

    run_title = QLabel("3. Executar")
    run_title.setStyleSheet("font-size: 10.5pt; font-weight: 700;")
    run_layout.addWidget(run_title)

    window.export_selection_summary = QLabel("0 páginas selecionadas.")
    window.export_selection_summary.setObjectName("subtitle")
    window.export_selection_summary.setWordWrap(True)
    run_layout.addWidget(window.export_selection_summary)

    run_actions = QHBoxLayout()
    run_actions.setSpacing(8)
    window.export_run_button = button(
        "Extrair e consolidar agora", window.run_complete, primary=True
    )
    window.export_run_button.setMinimumHeight(38)
    window.export_consolidate_only_button = button(
        "Só re-consolidar", window.run_consolidation
    )
    window.export_consolidate_only_button.setToolTip(
        "Reorganiza os arquivos já baixados sem baixar da internet novamente."
    )
    window.export_cancel_button = button(
        "Cancelar", window.cancel_operation, danger=True
    )
    window.export_cancel_button.setEnabled(False)
    run_actions.addWidget(window.export_run_button, 1)
    run_actions.addWidget(window.export_consolidate_only_button)
    run_actions.addWidget(window.export_cancel_button)
    run_layout.addLayout(run_actions)

    window.export_progress = QProgressBar()
    window.export_progress.setRange(0, 100)
    window.export_progress.setValue(0)
    run_layout.addWidget(window.export_progress)

    window.export_status_label = QLabel("Pronto para exportar.")
    window.export_status_label.setObjectName("subtitle")
    window.export_status_label.setWordWrap(True)
    run_layout.addWidget(window.export_status_label)
    left_layout.addWidget(run_card)

    left_layout.addStretch()
    left_scroll.setWidget(left_host)
    splitter.addWidget(left_scroll)

    # RIGHT COLUMN: Visual Tree of Resulting Consolidated Files
    right_card, right_layout = card()
    right_layout.setContentsMargins(16, 14, 16, 14)
    right_layout.setSpacing(10)

    right_header = QHBoxLayout()
    right_titles = QVBoxLayout()
    right_titles.setSpacing(2)
    right_title = QLabel("Arquivos que serão gerados")
    right_title.setStyleSheet("font-size: 11.5pt; font-weight: 700;")
    right_titles.addWidget(right_title)
    window.export_tree_subtitle = QLabel(
        "Expanda um arquivo abaixo para ver exatamente quais páginas ficarão juntas dentro dele."
    )
    window.export_tree_subtitle.setObjectName("subtitle")
    window.export_tree_subtitle.setWordWrap(True)
    right_titles.addWidget(window.export_tree_subtitle)
    right_header.addLayout(right_titles, 1)
    right_header.addWidget(button("Atualizar prévia", window.refresh_export_page))
    right_layout.addLayout(right_header)

    window.export_packages_tree = QTreeWidget()
    window.export_packages_tree.setColumnCount(3)
    window.export_packages_tree.setHeaderLabels(
        ["Arquivo consolidado / Páginas incluídas", "Tamanho", "Status"]
    )
    window.export_packages_tree.setAlternatingRowColors(True)
    header = window.export_packages_tree.header()
    header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
    header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
    right_layout.addWidget(window.export_packages_tree, 1)

    right_footer = QHBoxLayout()
    right_footer.setSpacing(8)
    right_footer.addWidget(button("Abrir pasta de saída", window.open_output))
    right_footer.addWidget(
        button("Publicar no Google Drive", window.open_drive_publish_dialog)
    )
    right_footer.addStretch()
    right_footer.addWidget(
        button("Ir para Sincronizar →", lambda: window._show_page("sync"))
    )
    right_layout.addLayout(right_footer)

    splitter.addWidget(right_card)
    splitter.setSizes([540, 620])
    layout.addWidget(splitter, 1)

    return page


def refresh_export_primary_button(window: Any) -> None:
    if not hasattr(window, "export_run_button"):
        return
    with_drive = bool(
        hasattr(window, "export_publish_drive_chk")
        and window.export_publish_drive_chk.isChecked()
    )
    window.export_run_button.setText(
        "Extrair, consolidar e publicar no Drive"
        if with_drive
        else "Extrair e consolidar agora"
    )


def _group_name_for_page(
    grouping: str,
    module_depth: int,
    source_name: str,
    space_name: str,
    path: list[str],
) -> str:
    if grouping == "single":
        return "Base completa"
    if grouping == "source":
        return source_name or "Fonte"
    if grouping == "space":
        return space_name or "Espaco"
    if grouping in {"module", "source_module", "module_submodule", "source_module_submodule"}:
        hierarchy = path[1:-1] if len(path) > 2 else (path[:-1] if len(path) > 1 else path)
        if not hierarchy:
            hierarchy = [space_name or "Geral"]
        depth = max(1, min(module_depth, len(hierarchy)))
        prefix = f"{source_name} — " if grouping.startswith("source_") and source_name else ""
        return prefix + " / ".join(hierarchy[:depth])
    return space_name or "Pacote"


def refresh_export_page(window: Any) -> None:
    """Sync the unified Export page with current project options, selection, and generated packages."""
    if not hasattr(window, "export_packages_tree"):
        return

    # 1. Sync output dir field without triggering loops
    if hasattr(window, "export_output_dir"):
        current_out = str(window.project.output_dir or "")
        if window.export_output_dir.text() != current_out:
            window.export_output_dir.blockSignals(True)
            window.export_output_dir.setText(current_out)
            window.export_output_dir.blockSignals(False)

    # 2. Sync active export mode card
    grouping = window.project.consolidation.grouping
    active_key = (
        "single"
        if grouping == "single"
        else ("by_space" if grouping == "space" else "by_section")
    )
    for key, btn in window.export_mode_buttons.items():
        btn.blockSignals(True)
        btn.setChecked(key == active_key)
        btn.blockSignals(False)

    # 3. Google Drive status badge
    connected = GoogleDriveOAuthManager().is_connected()
    window.export_drive_badge.setText("Conectado" if connected else "Não conectado")
    refresh_export_primary_button(window)

    # 4. Selection summary
    total_selected = sum(
        len(window.project.selected_keys_for(src.id))
        for src in window.project.sources
        if src.enabled
    )
    active_sources = sum(1 for src in window.project.sources if src.enabled)
    window.export_selection_summary.setText(
        f"{total_selected} página(s) selecionada(s) em {active_sources} fonte(s) ativa(s)."
        if total_selected
        else "Nenhuma página selecionada ainda. Volte em 'Espaços e seleção' para marcar as páginas."
    )

    # 5. Populate visual packages tree (live prediction from selection OR actual generated packages)
    tree: QTreeWidget = window.export_packages_tree
    tree.clear()

    packages_dir = window.workspace_controller.resolve_packages_dir(
        window.project, window._project_dir()
    )
    base_dir = window.workspace_controller.resolve_base_output_dir(
        window.project, window._project_dir()
    )

    # Try building live preview from selected pages in memory first; fall back to packages_index.json
    grouped_pages: dict[str, list[str]] = defaultdict(list)
    source_by_id = {src.id: src for src in window.project.sources}
    for src in window.project.sources:
        if not src.enabled:
            continue
        selected_keys = set(window.project.selected_keys_for(src.id))
        if not selected_keys:
            continue
        data = window.trees.get(src.id)
        if data:
            for page in window._tree_pages(data):
                pid = str(page.get("id") or "")
                cid = window._page_container_id(src, page)
                doc_key = f"{src.id}:{cid}:{pid}"
                if doc_key not in selected_keys and pid not in selected_keys:
                    continue
                title = str(page.get("title") or pid)
                ancestors = [
                    str(a.get("title") or "")
                    for a in (page.get("ancestors") or [])
                    if isinstance(a, dict) and a.get("title")
                ]
                path = ancestors + [title]
                group_label = _group_name_for_page(
                    grouping,
                    window.project.consolidation.module_depth,
                    src.name,
                    src.space_name or cid or src.space_key or "Espaco",
                    path,
                )
                grouped_pages[group_label].append(title)

    # Also read generated packages_index.json + drive_sync_state.json for real stats
    index_packages: list[dict[str, Any]] = []
    index_path = packages_dir / PACKAGE_INDEX_NAME
    if index_path.is_file():
        try:
            raw_idx = json.loads(index_path.read_text(encoding="utf-8"))
            if isinstance(raw_idx.get("packages"), list):
                index_packages = raw_idx["packages"]
        except Exception:
            index_packages = []

    drive_files: dict[str, Any] = {}
    drive_state_path = packages_dir / DRIVE_SYNC_STATE_NAME
    if drive_state_path.is_file():
        try:
            raw_drv = json.loads(drive_state_path.read_text(encoding="utf-8"))
            drive_files = dict(raw_drv.get("files") or {})
        except Exception:
            drive_files = {}

    manifest_titles: dict[str, str] = {}
    manifest_path = base_dir / MANIFEST_NAME
    if manifest_path.is_file():
        try:
            manifest = ManifestStore(manifest_path, window.project).load()
            manifest_titles = {e.document_key: e.title for e in manifest.entries}
        except Exception:
            manifest_titles = {}

    if index_packages and not grouped_pages:
        # Show already-generated consolidated files with their included pages
        for pkg in index_packages:
            fname = str(pkg.get("filename") or "")
            pages_count = int(pkg.get("pages") or 0)
            words = int(pkg.get("words") or (int(pkg.get("characters") or 0) // 6))
            change_status = str(pkg.get("change_status") or "unchanged")
            in_drive = fname in drive_files
            status_label = {
                "new": "Novo",
                "updated": "Atualizado",
                "unchanged": "Pronto",
            }.get(change_status, "Pronto")
            if in_drive:
                status_label += " · Drive"
            root = QTreeWidgetItem(
                [
                    f"{fname}  ({pages_count} pág.)",
                    f"~{words:,} palavras".replace(",", "."),
                    status_label,
                ]
            )
            if change_status in {"new", "updated"}:
                root.setForeground(2, QColor("#3FB97C" if change_status == "new" else "#D99B38"))
            for key in pkg.get("document_keys", []):
                title = manifest_titles.get(key, key)
                root.addChild(QTreeWidgetItem([title, "", ""]))
            tree.addTopLevelItem(root)
        window.export_tree_subtitle.setText(
            f"{len(index_packages)} arquivo(s) consolidado(s) na pasta de saída. Expanda para ver as páginas dentro de cada um."
        )
    elif grouped_pages:
        prefix = (
            sanitize_filename(window.project.consolidation.filename_prefix, 30) + "_"
            if window.project.consolidation.filename_prefix.strip()
            else ""
        )
        for group_label, page_titles in sorted(grouped_pages.items()):
            fname = f"{prefix}{sanitize_filename(group_label)}.md"
            root = QTreeWidgetItem(
                [
                    f"{fname}  ({len(page_titles)} pág.)",
                    f"{len(page_titles)} página(s)",
                    "Prévia",
                ]
            )
            root.setForeground(2, QColor("#8A93A2"))
            for title in page_titles:
                root.addChild(QTreeWidgetItem([title, "", ""]))
            tree.addTopLevelItem(root)
            root.setExpanded(len(grouped_pages) <= 5)
        window.export_tree_subtitle.setText(
            f"Prévia: suas {total_selected} página(s) serão agrupadas em {len(grouped_pages)} arquivo(s) consolidado(s)."
        )
    else:
        empty_item = QTreeWidgetItem(
            [
                "Selecione páginas em 'Espaços e seleção' para ver aqui os arquivos que serão gerados.",
                "",
                "",
            ]
        )
        empty_item.setForeground(0, QColor("#8A93A2"))
        tree.addTopLevelItem(empty_item)
        window.export_tree_subtitle.setText(
            "Expanda um arquivo abaixo para ver exatamente quais páginas ficarão juntas dentro dele."
        )
    _ = source_by_id


__all__ = ["build_export_page", "refresh_export_page", "refresh_export_primary_button"]
