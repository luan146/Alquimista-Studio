from __future__ import annotations

from typing import Any

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...runtime import CancellationToken
from ...services.sync import (
    IncrementalSyncService,
    SyncItemAction,
    SyncOptions,
    SyncPlan,
    SyncReport,
    SyncScope,
)
from ..components import button


class _PlanWorker(QObject):
    finished = Signal(object)
    failed = Signal(str)
    log_message = Signal(str)

    def __init__(
        self,
        service: IncrementalSyncService,
        runtimes: list[Any],
        scope: SyncScope,
        target_source_id: str | None,
        token: CancellationToken,
    ) -> None:
        super().__init__()
        self.service = service
        self.runtimes = runtimes
        self.scope = scope
        self.target_source_id = target_source_id
        self.token = token

    def run(self) -> None:
        try:
            self.service.log = lambda msg: self.log_message.emit(str(msg))
            self.service.token = self.token
            plan = self.service.plan_sync(
                self.runtimes, scope=self.scope, target_source_id=self.target_source_id
            )
            self.finished.emit(plan)
        except Exception as exc:
            self.failed.emit(str(exc))


class _ApplyWorker(QObject):
    finished = Signal(object)
    failed = Signal(str)
    progress = Signal(int, int, str)
    log_message = Signal(str)

    def __init__(
        self,
        service: IncrementalSyncService,
        plan: SyncPlan,
        runtimes: list[Any],
        options: SyncOptions,
        token: CancellationToken,
    ) -> None:
        super().__init__()
        self.service = service
        self.plan = plan
        self.runtimes = runtimes
        self.options = options
        self.token = token

    def run(self) -> None:
        try:
            self.service.log = lambda msg: self.log_message.emit(str(msg))
            self.service.progress = lambda done, total, item: self.progress.emit(
                int(done), int(total), str(item)
            )
            self.service.token = self.token
            report = self.service.apply_sync(
                self.plan, self.runtimes, options=self.options
            )
            self.finished.emit(report)
        except Exception as exc:
            self.failed.emit(str(exc))


class SyncPreviewDialog(QDialog):
    """Interactive preview and execution dialog for Incremental Synchronization."""

    def __init__(
        self,
        parent: QWidget | None,
        service: IncrementalSyncService,
        runtimes: list[Any],
        *,
        scope: SyncScope = SyncScope.SOURCE,
        target_source_id: str | None = None,
        source_name: str = "",
    ) -> None:
        super().__init__(parent)
        self.service = service
        self.runtimes = runtimes
        self.scope = scope
        self.target_source_id = target_source_id
        self.source_name = source_name
        self.token = CancellationToken()
        self.plan: SyncPlan | None = None
        self.report: SyncReport | None = None
        self._thread: QThread | None = None
        self._worker: QObject | None = None

        title_suffix = f" — {source_name}" if source_name else ""
        self.setWindowTitle(f"Sincronização Incremental{title_suffix}")
        self.resize(860, 620)
        self.setMinimumSize(680, 480)
        self._setup_ui()
        self._start_planning()

    def _setup_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(12)

        # Header
        header_row = QHBoxLayout()
        header_title = QLabel("Sincronização e Atualizações")
        header_title.setStyleSheet("font-size: 14pt; font-weight: 700;")
        header_row.addWidget(header_title)
        header_row.addStretch()
        self.scope_badge = QLabel(f"Escopo: {self.scope.value.upper()}")
        self.scope_badge.setObjectName("syncScopeBadge")
        header_row.addWidget(self.scope_badge)
        main_layout.addLayout(header_row)

        # Summary Cards
        summary_row = QHBoxLayout()
        summary_row.setSpacing(10)

        def make_stat_card(label: str, color: str) -> tuple[QFrame, QLabel, QLabel]:
            frame = QFrame()
            frame.setObjectName("syncStatCard")
            vbox = QVBoxLayout(frame)
            vbox.setContentsMargins(10, 8, 10, 8)
            vbox.setSpacing(2)
            val = QLabel("—")
            val.setStyleSheet(f"font-size: 16pt; font-weight: 700; color: {color};")
            val.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl = QLabel(label)
            lbl.setObjectName("subtitle")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            vbox.addWidget(val)
            vbox.addWidget(lbl)
            return frame, val, lbl

        card_new, self.val_new, _ = make_stat_card("Novos (+)", "#3FB97C")
        card_upd, self.val_upd, _ = make_stat_card("Alterados (~)", "#D99B38")
        card_rem, self.val_rem, _ = make_stat_card("Removidos (-)", "#E05D63")
        card_unc, self.val_unc, _ = make_stat_card("Inalterados (=)", "#8B93A3")

        summary_row.addWidget(card_new)
        summary_row.addWidget(card_upd)
        summary_row.addWidget(card_rem)
        summary_row.addWidget(card_unc)
        main_layout.addLayout(summary_row)

        # Selection toolbar
        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self.btn_select_changes = button(
            "Marcar mudanças",
            lambda: self._apply_check_filter({SyncItemAction.NEW, SyncItemAction.UPDATED, SyncItemAction.REMOVED}),
        )
        self.btn_select_new = button(
            "Somente novos",
            lambda: self._apply_check_filter({SyncItemAction.NEW}),
        )
        self.btn_select_updated = button(
            "Somente alterados",
            lambda: self._apply_check_filter({SyncItemAction.UPDATED}),
        )
        self.btn_select_none = button(
            "Desmarcar todos",
            lambda: self._apply_check_filter(set()),
        )
        self.chk_hide_unchanged = QCheckBox("Ocultar inalterados")
        self.chk_hide_unchanged.setChecked(True)
        self.chk_hide_unchanged.toggled.connect(self._apply_row_visibility)

        for widget in (
            self.btn_select_changes,
            self.btn_select_new,
            self.btn_select_updated,
            self.btn_select_none,
        ):
            widget.setEnabled(False)
            toolbar.addWidget(widget)
        toolbar.addStretch()
        toolbar.addWidget(self.chk_hide_unchanged)
        main_layout.addLayout(toolbar)

        # Table of items
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Ação", "Documento", "Contêiner", "Detalhes"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.itemChanged.connect(self._on_table_item_changed)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        main_layout.addWidget(self.table, 1)

        # Options
        options_row = QHBoxLayout()
        options_row.setSpacing(14)
        self.chk_update_selection = QCheckBox("Incluir novos itens na seleção do projeto")
        self.chk_update_selection.setChecked(True)
        self.chk_delete_files = QCheckBox("Excluir arquivos locais removidos")
        self.chk_delete_files.setChecked(True)
        self.chk_consolidate = QCheckBox("Re-consolidar pacotes automaticamente")
        self.chk_consolidate.setChecked(True)
        options_row.addWidget(self.chk_update_selection)
        options_row.addWidget(self.chk_delete_files)
        options_row.addWidget(self.chk_consolidate)
        options_row.addStretch()
        main_layout.addLayout(options_row)

        # Package diff summary (shown after consolidation)
        self.package_diff_label = QLabel("")
        self.package_diff_label.setObjectName("subtitle")
        self.package_diff_label.setWordWrap(True)
        self.package_diff_label.setVisible(False)
        main_layout.addWidget(self.package_diff_label)

        # Progress / Status
        self.status_label = QLabel("Inspecionando estado remoto e calculando diferenças...")
        self.status_label.setObjectName("subtitle")
        main_layout.addWidget(self.status_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)  # Indeterminate during planning
        self.progress_bar.setFixedHeight(10)
        main_layout.addWidget(self.progress_bar)

        # Footer Buttons
        btn_row = QHBoxLayout()
        self.cancel_button = button("Cancelar", self._on_cancel)
        self.sync_button = button("Confirmar e Sincronizar", self._on_confirm_sync, primary=True)
        self.sync_button.setEnabled(False)

        btn_row.addWidget(self.cancel_button)
        btn_row.addStretch()
        btn_row.addWidget(self.sync_button)
        main_layout.addLayout(btn_row)

    def _start_planning(self) -> None:
        self._thread = QThread(self)
        self._worker = _PlanWorker(
            self.service, self.runtimes, self.scope, self.target_source_id, self.token
        )
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._on_plan_finished)
        self._worker.failed.connect(self._on_plan_failed)
        self._worker.log_message.connect(self._on_log)
        self._thread.start()

    def _on_log(self, message: str) -> None:
        self.status_label.setText(message)

    def _on_plan_finished(self, plan: SyncPlan) -> None:
        self._cleanup_thread()
        self.plan = plan
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)

        self.val_new.setText(str(plan.new_count))
        self.val_upd.setText(str(plan.updated_count))
        self.val_rem.setText(str(plan.removed_count))
        self.val_unc.setText(str(plan.unchanged_count))

        # Populate table
        self.table.blockSignals(True)
        self.table.setRowCount(len(plan.items))
        actionable = {SyncItemAction.NEW, SyncItemAction.UPDATED, SyncItemAction.REMOVED}
        for row, item in enumerate(plan.items):
            status_text = {
                SyncItemAction.NEW: "+ Novo",
                SyncItemAction.UPDATED: "~ Alterado",
                SyncItemAction.REMOVED: "- Removido",
                SyncItemAction.UNCHANGED: "= Inalterado",
                SyncItemAction.FAILED: "Erro",
            }.get(item.action, item.action.value)

            status_item = QTableWidgetItem(status_text)
            status_item.setData(Qt.ItemDataRole.UserRole, item.document_key)
            status_item.setData(Qt.ItemDataRole.UserRole + 1, item.action)
            if item.action in actionable:
                status_item.setFlags(
                    status_item.flags() | Qt.ItemFlag.ItemIsUserCheckable
                )
                status_item.setCheckState(Qt.CheckState.Checked)
            color = {
                SyncItemAction.NEW: "#3FB97C",
                SyncItemAction.UPDATED: "#D99B38",
                SyncItemAction.REMOVED: "#E05D63",
                SyncItemAction.UNCHANGED: "#8B93A3",
                SyncItemAction.FAILED: "#E05D63",
            }.get(item.action, "#ECEEF2")
            status_item.setForeground(QColor(color))
            self.table.setItem(row, 0, status_item)
            self.table.setItem(row, 1, QTableWidgetItem(item.title))
            self.table.setItem(row, 2, QTableWidgetItem(item.container_id))
            self.table.setItem(row, 3, QTableWidgetItem(item.reason))
        self.table.blockSignals(False)
        self._apply_row_visibility()

        for widget in (
            self.btn_select_changes,
            self.btn_select_new,
            self.btn_select_updated,
            self.btn_select_none,
        ):
            widget.setEnabled(plan.has_changes)

        if plan.has_changes:
            self._update_sync_button_state()
        else:
            self.status_label.setText("Tudo atualizado! Nenhuma alteração pendente na fonte remota.")
            self.sync_button.setText("Sincronizado")
            self.sync_button.setEnabled(False)

    def selected_document_keys(self) -> set[str]:
        keys: set[str] = set()
        for row in range(self.table.rowCount()):
            cell = self.table.item(row, 0)
            if cell is None:
                continue
            if cell.flags() & Qt.ItemFlag.ItemIsUserCheckable:
                if cell.checkState() == Qt.CheckState.Checked:
                    key = cell.data(Qt.ItemDataRole.UserRole)
                    if key:
                        keys.add(str(key))
        return keys

    def _apply_check_filter(self, actions: set[SyncItemAction]) -> None:
        self.table.blockSignals(True)
        for row in range(self.table.rowCount()):
            cell = self.table.item(row, 0)
            if cell is None or not (cell.flags() & Qt.ItemFlag.ItemIsUserCheckable):
                continue
            action = cell.data(Qt.ItemDataRole.UserRole + 1)
            cell.setCheckState(
                Qt.CheckState.Checked if action in actions else Qt.CheckState.Unchecked
            )
        self.table.blockSignals(False)
        self._update_sync_button_state()

    def _apply_row_visibility(self) -> None:
        hide_unchanged = self.chk_hide_unchanged.isChecked()
        for row in range(self.table.rowCount()):
            cell = self.table.item(row, 0)
            action = cell.data(Qt.ItemDataRole.UserRole + 1) if cell else None
            self.table.setRowHidden(
                row,
                bool(hide_unchanged and action == SyncItemAction.UNCHANGED),
            )

    def _on_table_item_changed(self, item: QTableWidgetItem) -> None:
        if item.column() == 0:
            self._update_sync_button_state()

    def _update_sync_button_state(self) -> None:
        if not self.plan:
            return
        selected = self.selected_document_keys()
        count = len(selected)
        self.sync_button.setEnabled(count > 0)
        self.sync_button.setText(
            f"Confirmar e Sincronizar ({count})" if count > 0 else "Selecione itens para sincronizar"
        )
        self.status_label.setText(
            f"{count} item(ns) marcado(s) para sincronizar "
            f"(+{self.plan.new_count} novos, ~{self.plan.updated_count} alterados, -{self.plan.removed_count} removidos)."
        )

    def _on_plan_failed(self, error: str) -> None:
        self._cleanup_thread()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.status_label.setText(f"Erro durante a verificação remota: {error}")
        self.sync_button.setEnabled(False)

    def _on_confirm_sync(self) -> None:
        if not self.plan:
            return
        selected_keys = self.selected_document_keys()
        if not selected_keys:
            return
        self.sync_button.setEnabled(False)
        self.cancel_button.setText("Cancelar Execução")
        self.status_label.setText("Aplicando sincronização...")
        self.progress_bar.setRange(0, 0)

        options = SyncOptions(
            delete_removed_files=self.chk_delete_files.isChecked(),
            auto_consolidate=self.chk_consolidate.isChecked(),
            selected_document_keys=selected_keys,
            update_project_selection=self.chk_update_selection.isChecked(),
        )

        self._thread = QThread(self)
        self._worker = _ApplyWorker(
            self.service, self.plan, self.runtimes, options, self.token
        )
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_apply_progress)
        self._worker.finished.connect(self._on_apply_finished)
        self._worker.failed.connect(self._on_apply_failed)
        self._worker.log_message.connect(self._on_log)
        self._thread.start()

    def _on_apply_progress(self, done: int, total: int, item: str) -> None:
        if total > 0:
            self.progress_bar.setRange(0, total)
            self.progress_bar.setValue(done)
        self.status_label.setText(f"[{done}/{total}] {item}")

    def _on_apply_finished(self, report: SyncReport) -> None:
        self._cleanup_thread()
        self.report = report
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)
        self.status_label.setText(
            f"Sincronização concluída em {report.duration_seconds}s "
            f"(+{report.summary.get('new', 0)} novos, ~{report.summary.get('updated', 0)} alterados, "
            f"-{report.summary.get('removed', 0)} removidos)."
        )
        if report.consolidation_result:
            changes = report.consolidation_result.get("package_changes", [])
            changed_files = [
                f"{item['filename']} ({'novo' if item['status'] == 'new' else 'atualizado'})"
                for item in changes
                if item.get("status") in {"new", "updated"}
            ]
            unchanged_count = sum(1 for item in changes if item.get("status") == "unchanged")
            if changed_files:
                preview_list = ", ".join(changed_files[:6])
                extra = f" (+{len(changed_files) - 6})" if len(changed_files) > 6 else ""
                self.package_diff_label.setText(
                    f"Pacotes para enviar ao NotebookLM: {preview_list}{extra}. "
                    f"({unchanged_count} pacote(s) inalterado(s))."
                )
            else:
                self.package_diff_label.setText(
                    f"Nenhum pacote consolidado mudou de conteúdo ({unchanged_count} inalterado(s)). "
                    "Não é necessário reenviar arquivos para o NotebookLM."
                )
            self.package_diff_label.setVisible(True)
        self.cancel_button.setText("Concluir")
        self.sync_button.setText("Concluído")
        self.sync_button.setEnabled(False)

    def _on_apply_failed(self, error: str) -> None:
        self._cleanup_thread()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.status_label.setText(f"Erro na execução da sincronização: {error}")
        self.sync_button.setEnabled(True)

    def _on_cancel(self) -> None:
        if self._thread and self._thread.isRunning():
            self.token.cancel()
            self.status_label.setText("Cancelando operação...")
            self._thread.quit()
            self._thread.wait(2000)
        self.reject()

    def _cleanup_thread(self) -> None:
        if self._thread:
            self._thread.quit()
            self._thread.wait()
            self._thread = None
            self._worker = None

    def closeEvent(self, event: Any) -> None:
        self._on_cancel()
        super().closeEvent(event)


__all__ = ["SyncPreviewDialog"]
