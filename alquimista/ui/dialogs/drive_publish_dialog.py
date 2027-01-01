from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QSettings, QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QProgressBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ...runtime import CancellationToken
from ...services.destinations import (
    DrivePublishReport,
    GoogleDriveOAuthManager,
    GoogleDrivePublishService,
    load_oauth_client_config,
)
from ..components import button, chip
from ..i18n import translate_text as tr
from ..theme import current_colors


class _OAuthWorker(QObject):
    finished = Signal()
    failed = Signal(str)

    def __init__(self, oauth: GoogleDriveOAuthManager, credentials_path: Path) -> None:
        super().__init__()
        self.oauth = oauth
        self.credentials_path = credentials_path

    def run(self) -> None:
        try:
            config = load_oauth_client_config(self.credentials_path)
            self.oauth.authorize_interactive(config)
            self.finished.emit()
        except Exception as exc:
            self.failed.emit(str(exc))


class _PublishWorker(QObject):
    finished = Signal(object)
    failed = Signal(str)
    progress = Signal(int, int, str)
    log_message = Signal(str)

    def __init__(
        self,
        oauth: GoogleDriveOAuthManager,
        packages_dir: Path,
        folder_id: str,
        convert_to_google_doc: bool,
        force_update: bool,
        token: CancellationToken,
    ) -> None:
        super().__init__()
        self.oauth = oauth
        self.packages_dir = packages_dir
        self.folder_id = folder_id
        self.convert_to_google_doc = convert_to_google_doc
        self.force_update = force_update
        self.token = token

    def run(self) -> None:
        try:
            self.log_message.emit(tr("Validando sessão do Google Drive..."))
            access_token = self.oauth.get_valid_access_token()
            service = GoogleDrivePublishService(
                token=self.token,
                log=lambda msg: self.log_message.emit(str(msg)),
                progress=lambda done, total, item: self.progress.emit(
                    int(done), int(total), str(item)
                ),
            )
            report = service.publish_packages(
                self.packages_dir,
                access_token,
                folder_id=self.folder_id,
                convert_to_google_doc=self.convert_to_google_doc,
                force_update=self.force_update,
            )
            self.finished.emit(report)
        except Exception as exc:
            self.failed.emit(str(exc))


class GoogleDrivePublishDialog(QDialog):
    """Dialog to connect Google Drive and publish/update consolidated packages as Google Docs."""

    def __init__(
        self,
        parent: QWidget | None,
        packages_dir: Path,
        settings: QSettings | None = None,
    ) -> None:
        super().__init__(parent)
        self.packages_dir = packages_dir.resolve()
        self.settings = settings
        self.oauth = GoogleDriveOAuthManager()
        self.service = GoogleDrivePublishService()
        self.token = CancellationToken()
        self.report: DrivePublishReport | None = None
        self._thread: QThread | None = None
        self._worker: QObject | None = None
        self._closing = False

        self.setWindowTitle(tr("Publicar pacotes no Google Drive (NotebookLM)"))
        self.resize(820, 600)
        self.setMinimumSize(660, 480)
        self._setup_ui()
        self._load_saved_preferences()
        self._refresh_connection_state()
        self._refresh_plan_table()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        header = QHBoxLayout()
        title = QLabel(tr("Publicação no Google Drive"))
        title.setObjectName("pageTitle")
        header.addWidget(title)
        header.addStretch()
        self.connection_badge = chip(tr("Desconectado"), "neutral")
        header.addWidget(self.connection_badge)
        layout.addLayout(header)

        subtitle = QLabel(
            tr(
                "Os pacotes são enviados como Google Docs e atualizados no mesmo arquivo (mesmo file_id), "
                "permitindo sincronizar no NotebookLM sem apagar e reenviar manualmente."
            )
        )
        subtitle.setObjectName("subtitle")
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)

        config_frame = QFrame()
        config_frame.setObjectName("statCard")
        config_layout = QVBoxLayout(config_frame)
        config_layout.setContentsMargins(12, 12, 12, 12)
        config_layout.setSpacing(8)

        creds_row = QHBoxLayout()
        creds_row.addWidget(QLabel(tr("Credenciais OAuth (JSON):")))
        self.creds_input = QLineEdit()
        self.creds_input.setPlaceholderText(
            tr("Selecione o credentials.json (OAuth Desktop do Google Cloud)")
        )
        creds_row.addWidget(self.creds_input, 1)
        self.btn_browse_creds = button(tr("Procurar"), self._browse_credentials)
        creds_row.addWidget(self.btn_browse_creds)
        self.btn_connect = button(tr("Conectar Google"), self._connect_google, primary=True)
        creds_row.addWidget(self.btn_connect)
        self.btn_disconnect = button(tr("Desconectar"), self._disconnect_google)
        creds_row.addWidget(self.btn_disconnect)
        config_layout.addLayout(creds_row)

        folder_row = QHBoxLayout()
        folder_row.addWidget(QLabel(tr("Pasta do Drive (link ou ID):")))
        self.folder_input = QLineEdit()
        self.folder_input.setPlaceholderText(
            tr("Opcional: cole o link da pasta do Google Drive ou deixe vazio para Meu Drive")
        )
        folder_row.addWidget(self.folder_input, 1)
        config_layout.addLayout(folder_row)

        opts_row = QHBoxLayout()
        self.chk_convert_docs = QCheckBox(
            tr("Converter para Google Docs (recomendado para sincronizar no NotebookLM)")
        )
        self.chk_convert_docs.setChecked(True)
        self.chk_force_update = QCheckBox(
            tr("Forçar reenvio mesmo de pacotes inalterados")
        )
        self.chk_force_update.setChecked(False)
        opts_row.addWidget(self.chk_convert_docs)
        opts_row.addWidget(self.chk_force_update)
        opts_row.addStretch()
        config_layout.addLayout(opts_row)

        layout.addWidget(config_frame)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            [tr(h) for h in ("Ação / Status", "Pacote", "Documento no Drive", "Detalhes")]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        tbl_header = self.table.horizontalHeader()
        tbl_header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        tbl_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        tbl_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        tbl_header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table, 1)

        self.status_label = QLabel(tr("Pronto para publicar pacotes consolidados."))
        self.status_label.setObjectName("subtitle")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFixedHeight(10)
        layout.addWidget(self.progress_bar)

        footer = QHBoxLayout()
        self.btn_close = button(tr("Fechar"), self._on_close)
        self.btn_publish = button(
            tr("Publicar / Atualizar no Drive"), self._start_publish, primary=True
        )
        footer.addWidget(self.btn_close)
        footer.addStretch()
        footer.addWidget(self.btn_publish)
        layout.addLayout(footer)

    def _load_saved_preferences(self) -> None:
        if self.settings is None:
            return
        saved_creds = str(self.settings.value("google_drive/credentials_path", "") or "")
        saved_folder = str(self.settings.value("google_drive/folder_id", "") or "")
        if saved_creds:
            self.creds_input.setText(saved_creds)
        if saved_folder:
            self.folder_input.setText(saved_folder)

    def _save_preferences(self) -> None:
        if self.settings is None:
            return
        self.settings.setValue("google_drive/credentials_path", self.creds_input.text().strip())
        self.settings.setValue("google_drive/folder_id", self.folder_input.text().strip())
        self.settings.sync()

    def _refresh_connection_state(self) -> None:
        connected = self.oauth.is_connected()
        self.connection_badge.setText(tr("Conectado") if connected else tr("Desconectado"))
        self.connection_badge.setProperty("kind", "success" if connected else "neutral")
        style = self.connection_badge.style()
        if style is not None:
            style.unpolish(self.connection_badge)
            style.polish(self.connection_badge)
        self.btn_disconnect.setEnabled(connected)
        self.btn_publish.setEnabled(connected and self.table.rowCount() > 0)

    def _refresh_plan_table(self) -> None:
        plan = self.service.plan_publish(self.packages_dir)
        self.table.setRowCount(len(plan))
        theme_colors = current_colors()
        colors = {
            "create": theme_colors["success"],
            "update": theme_colors["warning"],
            "unchanged": theme_colors["muted"],
        }
        labels = {
            "create": tr("+ Criar Doc"),
            "update": tr("~ Atualizar no lugar"),
            "unchanged": tr("= Inalterado"),
        }
        for row, item in enumerate(plan):
            status_cell = QTableWidgetItem(labels.get(item.action, item.action))
            status_cell.setForeground(QColor(colors.get(item.action, theme_colors["text"])))
            self.table.setItem(row, 0, status_cell)
            self.table.setItem(row, 1, QTableWidgetItem(item.filename))
            self.table.setItem(row, 2, QTableWidgetItem(item.doc_name))
            detail = (
                f"file_id: {item.existing_file_id}"
                if item.existing_file_id
                else tr("Novo arquivo no Drive")
            )
            self.table.setItem(row, 3, QTableWidgetItem(detail))

        if not plan:
            self.status_label.setText(
                tr(
                    "Nenhum pacote consolidado (.md) encontrado em {path}. "
                    "Execute a consolidação primeiro."
                ).format(path=self.packages_dir)
            )
        else:
            to_send = sum(1 for item in plan if item.action in {"create", "update"})
            self.status_label.setText(
                tr(
                    "{total} pacote(s) encontrados: {to_send} para enviar/atualizar, "
                    "{unchanged} inalterado(s)."
                ).format(total=len(plan), to_send=to_send, unchanged=len(plan) - to_send)
            )
        self._refresh_connection_state()

    def _browse_credentials(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            self,
            tr("Selecionar credentials.json do Google Cloud"),
            self.creds_input.text() or str(Path.home()),
            tr("Arquivos JSON (*.json)"),
        )
        if selected:
            self.creds_input.setText(selected)
            self._save_preferences()

    def _connect_google(self) -> None:
        creds_text = self.creds_input.text().strip()
        if not creds_text:
            self.status_label.setText(
                tr(
                    "Selecione primeiro o arquivo credentials.json "
                    "(OAuth Desktop do Google Cloud Console)."
                )
            )
            return
        self._save_preferences()
        self.btn_connect.setEnabled(False)
        self.btn_publish.setEnabled(False)
        self.progress_bar.setRange(0, 0)
        self.status_label.setText(
            tr("Abrindo navegador para autorizar acesso ao Google Drive...")
        )

        self._thread = QThread(self)
        self._worker = _OAuthWorker(self.oauth, Path(creds_text))
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._on_oauth_finished)
        self._worker.failed.connect(self._on_oauth_failed)
        self._thread.start()

    def _on_oauth_finished(self) -> None:
        self._cleanup_thread()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)
        self.btn_connect.setEnabled(True)
        self.status_label.setText(
            tr("Conta Google conectada com sucesso (sessão protegida via DPAPI).")
        )
        self._refresh_connection_state()

    def _on_oauth_failed(self, error: str) -> None:
        self._cleanup_thread()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.btn_connect.setEnabled(True)
        self.status_label.setText(
            tr("Falha ao conectar Google Drive: {error}").format(error=error)
        )
        self._refresh_connection_state()

    def _disconnect_google(self) -> None:
        self.oauth.disconnect()
        self.status_label.setText(tr("Sessão do Google Drive removida."))
        self._refresh_connection_state()

    def _start_publish(self) -> None:
        self._save_preferences()
        self.token = CancellationToken()
        self.btn_publish.setEnabled(False)
        self.btn_connect.setEnabled(False)
        self.progress_bar.setRange(0, 0)
        self.status_label.setText(tr("Publicando pacotes no Google Drive..."))

        self._thread = QThread(self)
        self._worker = _PublishWorker(
            self.oauth,
            self.packages_dir,
            self.folder_input.text().strip(),
            self.chk_convert_docs.isChecked(),
            self.chk_force_update.isChecked(),
            self.token,
        )
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_publish_progress)
        self._worker.log_message.connect(self.status_label.setText)
        self._worker.finished.connect(self._on_publish_finished)
        self._worker.failed.connect(self._on_publish_failed)
        self._thread.start()

    def _on_publish_progress(self, done: int, total: int, item: str) -> None:
        if total > 0:
            self.progress_bar.setRange(0, total)
            self.progress_bar.setValue(done)
        self.status_label.setText(f"[{done}/{total}] {item}")

    def _on_publish_finished(self, report: DrivePublishReport) -> None:
        self._cleanup_thread()
        self.report = report
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100)
        self.btn_connect.setEnabled(True)
        self.btn_publish.setEnabled(True)

        self.table.setRowCount(len(report.files))
        theme_colors = current_colors()
        colors = {
            "created": theme_colors["success"],
            "updated": theme_colors["warning"],
            "unchanged": theme_colors["muted"],
            "failed": theme_colors["danger"],
        }
        for row, item in enumerate(report.files):
            cell = QTableWidgetItem(item.status)
            cell.setForeground(QColor(colors.get(item.status, theme_colors["text"])))
            self.table.setItem(row, 0, cell)
            self.table.setItem(row, 1, QTableWidgetItem(item.filename))
            self.table.setItem(row, 2, QTableWidgetItem(item.doc_name))
            detail = item.error or item.web_view_link or item.file_id
            self.table.setItem(row, 3, QTableWidgetItem(detail))

        self.status_label.setText(
            tr(
                "Concluído em {seconds}s: +{created} criado(s), ~{updated} atualizado(s), "
                "={unchanged} inalterado(s), {failed} falha(s)."
            ).format(
                seconds=report.duration_seconds,
                created=report.created,
                updated=report.updated,
                unchanged=report.unchanged,
                failed=report.failed,
            )
        )

    def _on_publish_failed(self, error: str) -> None:
        self._cleanup_thread()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.btn_connect.setEnabled(True)
        self.btn_publish.setEnabled(True)
        self.status_label.setText(tr("Erro na publicação: {error}").format(error=error))

    def _on_close(self) -> None:
        self.reject()

    def reject(self) -> None:
        if self._thread and self._thread.isRunning():
            self._closing = True
            self.token.cancel()
            self.btn_close.setEnabled(False)
            self.btn_publish.setEnabled(False)
            self.btn_connect.setEnabled(False)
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
            self._closing = False
            super().reject()


__all__ = ["GoogleDrivePublishDialog"]
