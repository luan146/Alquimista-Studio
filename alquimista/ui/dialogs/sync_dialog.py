from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, Qt, QThread, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices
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
from ..components import button, chip
from ..i18n import translate_text as tr
from ..theme import current_colors

RuntimesOrFactory = list[Any] | Callable[[CancellationToken], list[Any]]


class _PlanWorker(QObject):
    finished = Signal(object)
    failed = Signal(str)
    log_message = Signal(str)

    def __init__(
        self,
        service: IncrementalSyncService,
        runtimes: RuntimesOrFactory,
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
            # Connecting to the sources may take a while (or fail on auth):
            # it runs here, off the UI thread, together with the planning.
            runtimes = self.runtimes(self.token) if callable(self.runtimes) else self.runtimes
            plan = self.service.plan_sync(
                runtimes, scope=self.scope, target_source_id=self.target_source_id
            )
            self.finished.emit((plan, runtimes))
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
        runtimes: RuntimesOrFactory,
        *,
        scope: SyncScope = SyncScope.SOURCE,
        target_source_id: str | None = None,
        source_name: str = "",
        on_publish_drive: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.service = service
        self._runtimes_source = runtimes
        self.runtimes: list[Any] = []  # filled once planning has prepared the sources
        self.scope = scope
        self.target_source_id = target_source_id
        self.source_name = source_name
        self._on_publish_drive = on_publish_drive
        self.token = CancellationToken()
        self.plan: SyncPlan | None = None
        self.report: SyncReport | None = None
        self._thread: QThread | None = None
        self._worker: QObject | None = None
        self._closing = False

        title_suffix = f" — {source_name}" if source_name else ""
        self.setWindowTitle(f"{tr('Sincronização Incremental')}{title_suffix}")
        self.resize(780, 560)
        self.setMinimumSize(640, 440)
        self._setup_ui()
        self._start_planning()

    def _setup_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(14)

        # Header
        header_row = QHBoxLayout()
        header_title = QLabel(tr("Prévia de Mudanças"))
        header_title.setObjectName("pageTitle")
        header_row.addWidget(header_title)
        header_row.addStretch()
        self.scope_badge = chip(tr("Escopo: {scope}").format(scope=self.scope.value.upper()), "accent")
        header_row.addWidget(self.scope_badge)
        main_layout.addLayout(header_row)

        # Summary Cards
        summary_row = QHBoxLayout()
        summary_row.setSpacing(10)

        def make_stat_card(label: str, color: str) -> tuple[QFrame, QLabel, QLabel]:
            frame = QFrame()
            frame.setObjectName("statCard")
            vbox = QVBoxLayout(frame)
            vbox.setContentsMargins(10, 8, 10, 8)
            vbox.setSpacing(2)
            val = QLabel("—")
            val.setStyleSheet(f"font-size: 16pt; font-weight: 700; color: {color};")
            val.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl = QLabel(tr(label))
            lbl.setObjectName("subtitle")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            vbox.addWidget(val)
            vbox.addWidget(lbl)
            return frame, val, lbl

        colors = current_colors()
        card_new, self.val_new, _ = make_stat_card("Novos (+)", colors["success"])
        card_upd, self.val_upd, _ = make_stat_card("Alterados (~)", colors["warning"])
        card_rem, self.val_rem, _ = make_stat_card("Removidos (-)", colors["danger"])
        card_unc, self.val_unc, _ = make_stat_card("Inalterados (=)", colors["muted"])

        summary_row.addWidget(card_new)
        summary_row.addWidget(card_upd)
        summary_row.addWidget(card_rem)
        summary_row.addWidget(card_unc)
        main_layout.addLayout(summary_row)

        # Table of items
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([tr(h) for h in ("Status", "Documento", "Contêiner", "Detalhes")])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        main_layout.addWidget(self.table, 1)

        # Options
        options_row = QHBoxLayout()
        self.chk_delete_files = QCheckBox(tr("Excluir arquivos locais de documentos removidos na fonte"))
        self.chk_delete_files.setChecked(True)
        self.chk_consolidate = QCheckBox(tr("Atualizar consolidação de pacotes ao concluir"))
        self.chk_consolidate.setChecked(True)
        options_row.addWidget(self.chk_delete_files)
        options_row.addWidget(self.chk_consolidate)
        options_row.addStretch()
        main_layout.addLayout(options_row)

        # Progress / Status
        self.status_label = QLabel(tr("Inspecionando estado remoto e calculando diferenças..."))
        self.status_label.setObjectName("subtitle")
        main_layout.addWidget(self.status_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 0)  # Indeterminate during planning
        self.progress_bar.setFixedHeight(12)
        main_layout.addWidget(self.progress_bar)

        # Footer Buttons
        btn_row = QHBoxLayout()
        self.cancel_button = button(tr("Cancelar"), self._on_cancel)
        self.sync_button = button(tr("🔄 Confirmar e Sincronizar"), self._on_confirm_sync, primary=True)
        self.sync_button.setEnabled(False)
        self.summary_button = button(tr("Ver o que mudou"), self._open_summary)
        self.summary_button.setVisible(False)
        self.drive_button = button(tr("☁ Publicar no Google Drive"), self._open_drive_publish)
        self.drive_button.setVisible(False)

        btn_row.addWidget(self.cancel_button)
        btn_row.addStretch()
        btn_row.addWidget(self.drive_button)
        btn_row.addWidget(self.summary_button)
        btn_row.addWidget(self.sync_button)
        main_layout.addLayout(btn_row)

    def _start_planning(self) -> None:
        self._thread = QThread(self)
        self._worker = _PlanWorker(
            self.service, self._runtimes_source, self.scope, self.target_source_id, self.token
        )
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._on_plan_finished)
        self._worker.failed.connect(self._on_plan_failed)
        self._worker.log_message.connect(self._on_log)
        self._thread.start()

    def _on_log(self, message: str) -> None:
        self.status_label.setText(message)

    def _on_plan_finished(self, result: tuple[SyncPlan, list[Any]]) -> None:
        self._cleanup_thread()
        plan, self.runtimes = result
        self.plan = plan
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)

        self.val_new.setText(str(plan.new_count))
        self.val_upd.setText(str(plan.updated_count))
        self.val_rem.setText(str(plan.removed_count))
        self.val_unc.setText(str(plan.unchanged_count))

        # Populate table
        self.table.setRowCount(len(plan.items))
        for row, item in enumerate(plan.items):
            status_text = tr({
                SyncItemAction.NEW: "+ Novo",
                SyncItemAction.UPDATED: "~ Alterado",
                SyncItemAction.REMOVED: "- Removido",
                SyncItemAction.UNCHANGED: "= Inalterado",
                SyncItemAction.FAILED: "✕ Erro",
            }.get(item.action, item.action.value))

            status_item = QTableWidgetItem(status_text)
            colors = current_colors()
            color = {
                SyncItemAction.NEW: colors["success"],
                SyncItemAction.UPDATED: colors["warning"],
                SyncItemAction.REMOVED: colors["danger"],
                SyncItemAction.UNCHANGED: colors["muted"],
                SyncItemAction.FAILED: colors["danger"],
            }.get(item.action, colors["text"])
            status_item.setForeground(QColor(color))
            self.table.setItem(row, 0, status_item)
            self.table.setItem(row, 1, QTableWidgetItem(item.title))
            self.table.setItem(row, 2, QTableWidgetItem(item.container_id))
            self.table.setItem(row, 3, QTableWidgetItem(item.reason))

        if plan.has_changes:
            self.status_label.setText(
                tr("Pronto para sincronizar: {new} novos, {updated} alterados, {removed} removidos.").format(
                    new=plan.new_count, updated=plan.updated_count, removed=plan.removed_count
                )
            )
            self.sync_button.setEnabled(True)
        else:
            self.status_label.setText(tr("Tudo atualizado! Nenhuma alteração pendente na fonte remota."))
            self.sync_button.setText(tr("Sincronizado"))
            self.sync_button.setEnabled(False)

    def _on_plan_failed(self, error: str) -> None:
        self._cleanup_thread()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.status_label.setText(tr("Erro durante a verificação remota: {error}").format(error=error))
        self.sync_button.setEnabled(False)

    def _on_confirm_sync(self) -> None:
        if not self.plan:
            return
        self.sync_button.setEnabled(False)
        self.cancel_button.setText(tr("Cancelar Execução"))
        self.status_label.setText(tr("Aplicando sincronização..."))
        self.progress_bar.setRange(0, 0)

        options = SyncOptions(
            delete_removed_files=self.chk_delete_files.isChecked(),
            auto_consolidate=self.chk_consolidate.isChecked(),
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
        if report.failures:
            self.status_label.setText(
                tr(
                    "Sincronização concluída com {count} falha(s) em {seconds}s. Veja o relatório de sincronização."
                ).format(count=len(report.failures), seconds=report.duration_seconds)
            )
        else:
            self.status_label.setText(
                tr("Sincronização concluída com sucesso em {seconds}s!").format(seconds=report.duration_seconds)
            )
        self.cancel_button.setText(tr("Concluir"))
        self.sync_button.setText(tr("Concluído"))
        self.sync_button.setEnabled(False)
        self.summary_button.setVisible(report.summary_path is not None)
        self.drive_button.setVisible(self._on_publish_drive is not None)

    def _open_summary(self) -> None:
        if self.report and self.report.summary_path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.report.summary_path)))

    def _open_drive_publish(self) -> None:
        if self._on_publish_drive is not None:
            self._on_publish_drive()

    def _on_apply_failed(self, error: str) -> None:
        self._cleanup_thread()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.status_label.setText(tr("Erro na execução da sincronização: {error}").format(error=error))
        self.sync_button.setEnabled(True)

    def _on_cancel(self) -> None:
        self.reject()

    def reject(self) -> None:
        # Covers Cancel, Esc and the window close button. Destroying a running
        # QThread aborts the process, so cancel cooperatively and close only
        # once the worker has reported back (see _cleanup_thread).
        if self._thread and self._thread.isRunning():
            self._closing = True
            self.token.cancel()
            self.cancel_button.setEnabled(False)
            self.sync_button.setEnabled(False)
            self.status_label.setText(tr("Cancelando operação..."))
            return
        super().reject()

    def _cleanup_thread(self) -> None:
        if self._thread:
            self._thread.quit()
            self._thread.wait()
            self._thread = None
            self._worker = None
        if self._closing:
            self.reject()


__all__ = ["SyncPreviewDialog"]
