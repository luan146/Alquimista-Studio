from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from ...models import EntryStatus
from ...services.destinations import DRIVE_SYNC_STATE_NAME
from ...services.sync import SYNC_REPORT_NAME
from ...storage import MANIFEST_NAME, PACKAGE_INDEX_NAME, ManifestStore, confined_path
from ..components import button, card, metric_card, page_header


def build_sync_page(window: Any) -> QWidget:
    page, layout = page_header(
        "Central de Sincronização",
        "Acompanhe o estado da base baixada, verifique atualizações e mantenha seus pacotes prontos para o NotebookLM.",
        "↻",
    )

    # 1. KPIs do estado atual do projeto
    metrics_row = QHBoxLayout()
    metrics_row.setSpacing(12)

    downloaded_card, window.sync_metric_downloaded, _ = metric_card(
        "Páginas Baixadas", "0", "Ativas no manifesto"
    )
    packages_card, window.sync_metric_packages, _ = metric_card(
        "Pacotes Consolidados", "0", "Prontos para NotebookLM"
    )
    changed_card, window.sync_metric_changed, _ = metric_card(
        "Pacotes Alterados", "0", "Precisam atualizar no NotebookLM"
    )
    last_sync_card, window.sync_metric_last_sync, _ = metric_card(
        "Última Sincronização", "Nunca", "Data da última execução"
    )
    window.sync_metric_last_sync.setStyleSheet("font-size: 13pt; font-weight: 700;")

    metrics_row.addWidget(downloaded_card)
    metrics_row.addWidget(packages_card)
    metrics_row.addWidget(changed_card)
    metrics_row.addWidget(last_sync_card)
    layout.addLayout(metrics_row)

    # 2. Barra de ações rápidas
    actions_card, actions_layout = card()
    actions_layout.setContentsMargins(14, 12, 14, 12)
    actions_layout.setSpacing(10)

    actions_title = QLabel("Fluxo rápido de atualização")
    actions_title.setStyleSheet("font-size: 10.5pt; font-weight: 700;")
    actions_layout.addWidget(actions_title)

    actions_row = QHBoxLayout()
    actions_row.setSpacing(8)
    window.sync_hub_project_btn = button(
        "Verificar atualizações", window.sync_project, primary=True
    )
    window.sync_hub_selection_btn = button(
        "Sincronizar seleção", window.sync_selection
    )
    window.sync_hub_consolidate_btn = button(
        "Re-consolidar pacotes", window.run_consolidation
    )
    window.sync_hub_drive_btn = button(
        "Publicar no Google Drive", window.open_drive_publish_dialog
    )
    window.sync_hub_open_btn = button("Abrir pasta", window.open_output)
    window.sync_hub_add_source_btn = button(
        "+ Adicionar fonte", lambda: window._show_page("dashboard")
    )
    window.sync_hub_reopen_btn = button(
        "Reabrir último projeto", window.open_last_project
    )
    window.sync_hub_reopen_btn.setVisible(False)
    window.sync_hub_refresh_btn = button("Atualizar painel", window.refresh_sync_hub)

    for btn in (
        window.sync_hub_project_btn,
        window.sync_hub_selection_btn,
        window.sync_hub_consolidate_btn,
        window.sync_hub_drive_btn,
        window.sync_hub_open_btn,
        window.sync_hub_add_source_btn,
    ):
        actions_row.addWidget(btn)
    actions_row.addStretch()
    actions_row.addWidget(window.sync_hub_reopen_btn)
    actions_row.addWidget(window.sync_hub_refresh_btn)
    actions_layout.addLayout(actions_row)
    layout.addWidget(actions_card)

    # 3. Tabela de pacotes consolidados e status para NotebookLM / Drive
    packages_card_frame, packages_layout = card()
    packages_layout.setContentsMargins(14, 12, 14, 12)
    packages_layout.setSpacing(8)

    pkg_header = QHBoxLayout()
    pkg_title = QLabel("Pacotes consolidados (Prontos para NotebookLM)")
    pkg_title.setStyleSheet("font-size: 10.5pt; font-weight: 700;")
    pkg_header.addWidget(pkg_title)
    pkg_header.addStretch()
    window.sync_hub_packages_hint = QLabel("")
    window.sync_hub_packages_hint.setObjectName("subtitle")
    pkg_header.addWidget(window.sync_hub_packages_hint)
    packages_layout.addLayout(pkg_header)

    window.sync_packages_table = QTableWidget(0, 5)
    window.sync_packages_table.setHorizontalHeaderLabels(
        ["Arquivo", "Páginas", "Palavras (NotebookLM)", "Última alteração", "Google Drive"]
    )
    window.sync_packages_table.setSelectionBehavior(
        QAbstractItemView.SelectionBehavior.SelectRows
    )
    window.sync_packages_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    window.sync_packages_table.verticalHeader().setVisible(False)
    header = window.sync_packages_table.horizontalHeader()
    header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
    header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
    header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
    header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
    header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
    packages_layout.addWidget(window.sync_packages_table, 1)

    layout.addWidget(packages_card_frame, 1)
    return page


def refresh_sync_hub(window: Any) -> None:
    """Populate the Sync Hub metrics and consolidated packages table from disk state."""
    if not hasattr(window, "sync_packages_table"):
        return

    if hasattr(window, "sync_hub_reopen_btn") and hasattr(window, "workspace_controller"):
        last_path = window.workspace_controller.last_project_path()
        can_reopen = bool(last_path and window.project_path is None)
        window.sync_hub_reopen_btn.setVisible(can_reopen)
        if can_reopen and last_path is not None:
            window.sync_hub_reopen_btn.setToolTip(str(last_path))

    project_dir = window._project_dir()
    output_dir = Path(window.project.output_dir)
    base_dir = (
        output_dir if output_dir.is_absolute() else project_dir / output_dir
    ).resolve()
    packages_dir = confined_path(base_dir, window.project.consolidation.output_subdir)

    # 1. Manifest stats
    downloaded_count = 0
    manifest_path = base_dir / MANIFEST_NAME
    if manifest_path.is_file():
        try:
            manifest = ManifestStore(manifest_path, window.project).load()
            downloaded_count = sum(
                1
                for entry in manifest.entries
                if entry.active and entry.status not in {EntryStatus.REMOVED, EntryStatus.FAILED}
            )
        except Exception:
            downloaded_count = 0
    window.sync_metric_downloaded.setText(str(downloaded_count))

    # 2. Last sync timestamp
    last_sync_label = "Nunca"
    sync_report_path = base_dir / SYNC_REPORT_NAME
    if sync_report_path.is_file():
        try:
            report_data = json.loads(sync_report_path.read_text(encoding="utf-8"))
            generated_at = str(report_data.get("generated_at") or "")
            if generated_at:
                last_sync_label = generated_at.replace("T", " ")[:16]
        except Exception:
            pass
    window.sync_metric_last_sync.setText(last_sync_label)

    # 3. Packages index + Google Drive sync state
    packages: list[dict[str, Any]] = []
    index_path = packages_dir / PACKAGE_INDEX_NAME
    if index_path.is_file():
        try:
            index_data = json.loads(index_path.read_text(encoding="utf-8"))
            raw_packages = index_data.get("packages", [])
            if isinstance(raw_packages, list):
                packages = raw_packages
        except Exception:
            packages = []

    drive_files: dict[str, Any] = {}
    drive_state_path = packages_dir / DRIVE_SYNC_STATE_NAME
    if drive_state_path.is_file():
        try:
            drive_state = json.loads(drive_state_path.read_text(encoding="utf-8"))
            if isinstance(drive_state, dict):
                drive_files = dict(drive_state.get("files") or {})
        except Exception:
            drive_files = {}

    changed_count = sum(
        1 for pkg in packages if pkg.get("change_status") in {"new", "updated"}
    )
    window.sync_metric_packages.setText(str(len(packages)))
    window.sync_metric_changed.setText(str(changed_count))

    if not packages:
        window.sync_hub_packages_hint.setText(
            "Nenhum pacote consolidado ainda. Extraia e consolide ou clique em 'Verificar atualizações'."
        )
    elif changed_count > 0:
        window.sync_hub_packages_hint.setText(
            f"{changed_count} pacote(s) mudaram — atualize somente esses no NotebookLM ou clique em 'Publicar no Google Drive'."
        )
    else:
        window.sync_hub_packages_hint.setText(
            "Todos os pacotes estão sincronizados e inalterados."
        )

    table = window.sync_packages_table
    table.setRowCount(len(packages))
    status_labels = {
        "new": ("Novo", "#3FB97C"),
        "updated": ("Atualizado", "#D99B38"),
        "unchanged": ("Inalterado", "#8B93A3"),
    }
    for row, pkg in enumerate(packages):
        filename = str(pkg.get("filename") or "")
        pages = int(pkg.get("pages") or 0)
        chars = int(pkg.get("characters") or 0)
        words = int(pkg.get("words") or (chars // 6 if chars else 0))
        nb_warning = bool(pkg.get("notebooklm_warning")) or words > 450_000
        change_status = str(pkg.get("change_status") or "unchanged")
        content_hash = str(pkg.get("content_hash") or "")

        label_text, color_hex = status_labels.get(change_status, ("Pronto", "#8B93A3"))
        status_item = QTableWidgetItem(label_text)
        status_item.setForeground(QColor(color_hex))

        drive_rec = drive_files.get(filename)
        if drive_rec and drive_rec.get("file_id"):
            if content_hash and drive_rec.get("content_hash") == content_hash:
                drive_text, drive_color = "Sincronizado (Doc)", "#3FB97C"
            else:
                drive_text, drive_color = "Desatualizado", "#D99B38"
        else:
            drive_text, drive_color = "Não enviado", "#8B93A3"
        drive_item = QTableWidgetItem(drive_text)
        drive_item.setForeground(QColor(drive_color))

        words_text = f"~{words:,} palavras".replace(",", ".")
        if nb_warning:
            words_text += " (próximo ao limite)"
        words_item = QTableWidgetItem(words_text)
        if nb_warning:
            words_item.setForeground(QColor("#D99B38"))

        table.setItem(row, 0, QTableWidgetItem(filename))
        table.setItem(row, 1, QTableWidgetItem(str(pages)))
        table.setItem(row, 2, words_item)
        table.setItem(row, 3, status_item)
        table.setItem(row, 4, drive_item)


__all__ = ["build_sync_page", "refresh_sync_hub"]
