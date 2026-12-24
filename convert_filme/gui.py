import json
import os
import shutil
import sys
from pathlib import Path

from PySide6.QtCore import QTimer, Qt, QSize
from PySide6.QtGui import QColor, QMovie
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QFrame,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QStyle,
)

from convert_filme.core import find_conversion_jobs
from convert_filme.settings import load_settings, save_settings
from convert_filme.worker import ConversionWorker


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Convert Filmes")
        self.setMinimumSize(900, 620)
        self.resize(1120, 760)
        self._origin = None
        self._custom_destination = None
        self._jobs = []
        self._statuses = []
        self._worker = None
        self._close_after_worker = False
        self._last_result = None
        self._build_interface()
        self._configure_tray_icon()
        QTimer.singleShot(0, self._restore_settings)

    def _build_interface(self):
        central = QWidget()
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(24, 22, 24, 20)
        main_layout.setSpacing(14)

        heading = QLabel("Convert Filmes")
        heading.setObjectName("heading")
        subtitle = QLabel("Selecione os arquivos MKV e acompanhe cada conversao.")
        subtitle.setObjectName("subtitle")
        main_layout.addWidget(heading)
        main_layout.addWidget(subtitle)

        path_panel = QFrame()
        path_panel.setObjectName("panel")
        path_layout = QVBoxLayout(path_panel)
        path_layout.setContentsMargins(16, 14, 16, 14)
        path_layout.setSpacing(10)

        origin_label = QLabel("PASTA DE ORIGEM")
        origin_label.setObjectName("sectionLabel")
        origin_row = QHBoxLayout()
        self.origin_field = self._path_field()
        self.origin_field.setPlaceholderText("Selecione a pasta que contem os arquivos MKV")
        self.origin_button = QPushButton("Selecionar pasta")
        self.origin_button.clicked.connect(self._select_origin)
        self.refresh_button = QPushButton("Atualizar lista")
        self.refresh_button.clicked.connect(self._refresh_list)
        origin_row.addWidget(self.origin_field, 1)
        origin_row.addWidget(self.origin_button)
        origin_row.addWidget(self.refresh_button)

        destination_label = QLabel("PASTA DE DESTINO")
        destination_label.setObjectName("sectionLabel")
        destination_row = QHBoxLayout()
        self.destination_field = self._path_field()
        self.destination_field.setPlaceholderText("Filmes_Corrigidos dentro da origem")
        self.destination_mode = QLabel("Padrao")
        self.destination_mode.setObjectName("modeLabel")
        self.destination_button = QPushButton("Selecionar destino")
        self.destination_button.clicked.connect(self._select_destination)
        self.default_button = QPushButton("Usar padrao")
        self.default_button.clicked.connect(self._use_default_destination)
        destination_row.addWidget(self.destination_field, 1)
        destination_row.addWidget(self.destination_mode)
        destination_row.addWidget(self.destination_button)
        destination_row.addWidget(self.default_button)

        path_layout.addWidget(origin_label)
        path_layout.addLayout(origin_row)
        path_layout.addWidget(destination_label)
        path_layout.addLayout(destination_row)
        main_layout.addWidget(path_panel)

        list_heading = QHBoxLayout()
        list_title = QLabel("Arquivos encontrados")
        list_title.setObjectName("sectionTitle")
        self.count_label = QLabel("Selecione uma pasta de origem")
        self.count_label.setObjectName("mutedLabel")
        list_heading.addWidget(list_title)
        list_heading.addStretch()
        list_heading.addWidget(self.count_label)
        main_layout.addLayout(list_heading)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Arquivo", "Subpasta", "Status", "Progresso"]
        )
        self.table.setObjectName("fileTable")
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(False)
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.table.setColumnWidth(2, 150)
        self.table.setColumnWidth(3, 190)
        main_layout.addWidget(self.table, 1)

        log_heading = QLabel("Atividade")
        log_heading.setObjectName("sectionTitle")
        main_layout.addWidget(log_heading)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(1000)
        self.log_view.setPlaceholderText("As mensagens do processamento aparecerao aqui.")
        self.log_view.setMaximumHeight(130)
        main_layout.addWidget(self.log_view)

        controls = QHBoxLayout()
        self.status_label = QLabel("Pronto")
        self.status_label.setObjectName("mutedLabel")
        controls.addWidget(self.status_label, 1)
        self.start_button = QPushButton("Iniciar conversao")
        self.start_button.setObjectName("primaryButton")
        self.start_button.setMinimumWidth(190)
        self.start_button.clicked.connect(self._toggle_processing)
        controls.addWidget(self.start_button)
        main_layout.addLayout(controls)

        self.setCentralWidget(central)
        self.statusBar().showMessage("Pronto para selecionar uma pasta.")
        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background: #f4f6fa;
                color: #202939;
                font-family: "Segoe UI";
                font-size: 10pt;
            }
            QLabel#heading { font-size: 22pt; font-weight: 700; color: #172554; }
            QLabel#subtitle, QLabel#mutedLabel { color: #64748b; }
            QLabel#sectionLabel {
                color: #64748b; font-size: 8pt; font-weight: 700;
                letter-spacing: 1px;
            }
            QLabel#sectionTitle { font-size: 12pt; font-weight: 650; color: #1e293b; }
            QLabel#modeLabel {
                color: #18794e; background: #dcfce7; border-radius: 8px;
                padding: 6px 10px; font-weight: 600;
            }
            QFrame#panel {
                background: white; border: 1px solid #e2e8f0; border-radius: 12px;
            }
            QLineEdit {
                background: #f8fafc; border: 1px solid #dbe2ea;
                border-radius: 7px; padding: 8px 10px; color: #334155;
            }
            QPushButton {
                background: white; border: 1px solid #cbd5e1; border-radius: 7px;
                padding: 8px 12px; color: #334155; font-weight: 600;
            }
            QPushButton:hover { background: #eef2ff; border-color: #a5b4fc; }
            QPushButton:disabled { color: #94a3b8; background: #f1f5f9; }
            QPushButton#primaryButton {
                background: #4f46e5; color: white; border: none; padding: 11px 16px;
            }
            QPushButton#primaryButton:hover { background: #4338ca; }
            QTableWidget#fileTable {
                background: white; alternate-background-color: #f8fafc;
                border: 1px solid #e2e8f0; border-radius: 10px;
                selection-background-color: #e0e7ff; selection-color: #1e1b4b;
            }
            QHeaderView::section {
                background: #f1f5f9; color: #475569; border: none;
                padding: 10px; font-size: 9pt; font-weight: 700;
            }
            QPlainTextEdit {
                background: #111827; color: #d1d5db; border: none;
                border-radius: 9px; padding: 10px;
                font-family: Consolas, "Cascadia Mono"; font-size: 9pt;
            }
            QStatusBar { color: #64748b; }
            QProgressBar {
                background: #e2e8f0; border: none; border-radius: 5px;
                height: 15px; text-align: center; color: #334155; font-size: 8pt;
            }
            QProgressBar::chunk { background: #6366f1; border-radius: 5px; }
            """
        )

    @staticmethod
    def _path_field():
        field = QLineEdit()
        field.setReadOnly(True)
        return field

    def _configure_tray_icon(self):
        self.tray_icon = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon = self.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)
        self.tray_icon = QSystemTrayIcon(icon, self)
        self.tray_icon.setToolTip("Convert Filmes")
        self.tray_icon.show()

    def _restore_settings(self):
        warnings = []
        try:
            settings = load_settings()
        except (OSError, ValueError, json.JSONDecodeError) as error:
            settings = {}
            warnings.append(f"Nao foi possivel ler as configuracoes: {error}")

        saved_origin = settings.get("origin", "")
        if saved_origin:
            candidate = Path(saved_origin).expanduser()
            if candidate.is_dir():
                self._origin = candidate.resolve()
                self.origin_field.setText(str(self._origin))
            else:
                warnings.append(
                    f"A ultima pasta de origem nao existe mais:\n{candidate}"
                )

        saved_destination = settings.get("destination", "")
        if saved_destination:
            candidate = Path(saved_destination).expanduser()
            if candidate.is_dir():
                self._custom_destination = candidate.resolve()
            else:
                warnings.append(
                    f"A ultima pasta de destino nao existe mais:\n{candidate}"
                )

        self._update_destination_field()
        if self._origin:
            self._refresh_list()
        if warnings:
            QMessageBox.warning(
                self,
                "Configuracao",
                "\n\n".join(warnings)
                + "\n\nSelecione novas pastas para continuar.",
            )

    def _persist_settings(self):
        try:
            save_settings(self._origin, self._custom_destination)
        except OSError as error:
            QMessageBox.warning(
                self,
                "Configuracao",
                f"Nao foi possivel salvar os caminhos selecionados:\n{error}",
            )

    def _select_origin(self):
        selected = QFileDialog.getExistingDirectory(
            self, "Selecionar pasta de origem", str(self._origin or Path.home())
        )
        if not selected:
            return
        self._origin = Path(selected).resolve()
        self._custom_destination = None
        self.origin_field.setText(str(self._origin))
        self._update_destination_field()
        self._persist_settings()
        self._refresh_list()

    def _select_destination(self):
        start_directory = self._custom_destination or self._default_destination()
        if not start_directory or not start_directory.is_dir():
            start_directory = self._origin or Path.home()
        selected = QFileDialog.getExistingDirectory(
            self, "Selecionar pasta de destino", str(start_directory)
        )
        if not selected:
            return
        self._custom_destination = Path(selected).resolve()
        self._update_destination_field()
        self._persist_settings()
        self._refresh_list()

    def _use_default_destination(self):
        self._custom_destination = None
        self._update_destination_field()
        self._persist_settings()
        self._refresh_list()

    def _default_destination(self):
        return self._origin / "Filmes_Corrigidos" if self._origin else None

    def _destination(self):
        return self._custom_destination or self._default_destination()

    def _update_destination_field(self):
        destination = self._destination()
        self.destination_field.setText(str(destination) if destination else "")
        is_default = self._custom_destination is None
        self.destination_mode.setText("Padrao" if is_default else "Personalizado")
        self.destination_mode.setStyleSheet(
            "color: #18794e; background: #dcfce7; border-radius: 8px; padding: 6px 10px;"
            if is_default
            else "color: #1d4ed8; background: #dbeafe; border-radius: 8px; padding: 6px 10px;"
        )
        self.destination_button.setEnabled(self._origin is not None)
        self.default_button.setEnabled(
            self._origin is not None and self._custom_destination is not None
        )

    def _refresh_list(self):
        if self._worker and self._worker.isRunning():
            return
        if not self._origin:
            self._jobs = []
            self._statuses = []
            self._populate_table()
            self.count_label.setText("Selecione uma pasta de origem")
            return

        destination = self._destination()
        try:
            self._jobs = find_conversion_jobs(self._origin, destination)
        except (OSError, ValueError) as error:
            self._jobs = []
            self._statuses = []
            self._populate_table()
            self.count_label.setText("Nao foi possivel listar arquivos")
            self.status_label.setText("Verifique as pastas selecionadas")
            QMessageBox.warning(self, "Nao foi possivel listar arquivos", str(error))
            return

        self._statuses = [
            ("Concluido", "Arquivo MP4 ja existe")
            if job.destination.is_file()
            else ("Na fila", "")
            for job in self._jobs
        ]
        self._populate_table()
        self._append_log(
            f"Lista atualizada: {len(self._jobs)} arquivo(s) MKV encontrado(s)."
        )
        self.status_label.setText("Lista atualizada")
        self.statusBar().showMessage(
            f"{len(self._jobs)} arquivo(s) encontrado(s). Nenhuma conversao foi iniciada."
        )

    def _populate_table(self):
        self.table.setRowCount(len(self._jobs))
        for row, job in enumerate(self._jobs):
            relative_path = job.source.parent.relative_to(self._origin)
            folder = str(relative_path) if str(relative_path) != "." else "Pasta principal"
            name_item = QTableWidgetItem(job.source.name)
            name_item.setToolTip(str(job.source))
            folder_item = QTableWidgetItem(folder)
            folder_item.setToolTip(str(job.source.parent))
            status_item = QTableWidgetItem()
            progress = QProgressBar()
            progress.setRange(0, 100)
            progress.setValue(100 if self._statuses[row][0] == "Concluido" else 0)
            progress.setFormat("%p%")
            self.table.setItem(row, 0, name_item)
            self.table.setItem(row, 1, folder_item)
            self.table.setItem(row, 2, status_item)
            self.table.setCellWidget(row, 3, progress)
            self._set_status(row, *self._statuses[row])

        queued = sum(status == "Na fila" for status, _ in self._statuses)
        completed = sum(status == "Concluido" for status, _ in self._statuses)
        failed = sum(status == "Erro" for status, _ in self._statuses)
        self.count_label.setText(
            f"{len(self._jobs)} arquivos  |  {queued} na fila  |  "
            f"{completed} concluidos  |  {failed} erros"
        )
        has_queue = any(
            status in ("Na fila", "Erro") for status, _ in self._statuses
        )
        self.start_button.setEnabled(has_queue and shutil.which("ffmpeg") is not None)
        if self._jobs and shutil.which("ffmpeg") is None:
            self.statusBar().showMessage(
                "FFmpeg nao encontrado no PATH. Instale-o para habilitar a conversao."
            )

    def _set_status(self, row, status, details=""):
        if row >= len(self._statuses):
            return
        self._statuses[row] = (status, details)
        item = self.table.item(row, 2)
        if item is None:
            return
        item.setText(status)
        item.setToolTip(details)
        colors = {
            "Na fila": "#64748b",
            "Processando": "#2563eb",
            "Concluido": "#15803d",
            "Erro": "#dc2626",
        }
        item.setForeground(QColor(colors.get(status, "#334155")))
        self._update_counts()

    def _update_counts(self):
        queued = sum(status == "Na fila" for status, _ in self._statuses)
        processing = sum(status == "Processando" for status, _ in self._statuses)
        completed = sum(status == "Concluido" for status, _ in self._statuses)
        failed = sum(status == "Erro" for status, _ in self._statuses)
        self.count_label.setText(
            f"{len(self._jobs)} arquivos  |  {queued} na fila  |  "
            f"{processing} processando  |  {completed} concluidos  |  {failed} erros"
        )

    def _toggle_processing(self):
        if self._worker and self._worker.isRunning():
            self._worker.request_stop()
            self.start_button.setEnabled(False)
            self.start_button.setText("Parando com seguranca...")
            self.status_label.setText(
                "A conversao atual sera concluida antes de parar."
            )
            self._append_log(
                "Parada solicitada. O arquivo atual sera concluido; os demais permanecem na fila."
            )
            return

        queued_jobs = [
            (index, job)
            for index, job in enumerate(self._jobs)
            if self._statuses[index][0] in ("Na fila", "Erro")
        ]
        if not queued_jobs:
            return
        if shutil.which("ffmpeg") is None:
            QMessageBox.critical(
                self,
                "FFmpeg nao encontrado",
                "Instale o FFmpeg e adicione-o ao PATH do Windows.",
            )
            return

        destination = self._destination()
        if destination is None:
            return
        try:
            destination.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            QMessageBox.critical(
                self, "Erro na pasta de destino", f"Nao foi possivel criar a pasta:\n{error}"
            )
            return

        self._last_result = None
        self._append_log(f"Iniciando processamento de {len(queued_jobs)} arquivo(s).")
        self.status_label.setText("Conversao em andamento")
        self.start_button.setText("Parar")
        self.start_button.setEnabled(True)
        self.origin_button.setEnabled(False)
        self.refresh_button.setEnabled(False)
        self.destination_button.setEnabled(False)
        self.default_button.setEnabled(False)

        jobs = list(self._jobs)
        already_completed = {
            index
            for index, (status, _) in enumerate(self._statuses)
            if status == "Concluido"
        }
        for index, (status, _) in enumerate(self._statuses):
            if status == "Erro":
                self._set_status(index, "Na fila")
        self._worker = ConversionWorker(jobs, already_completed, self)
        self._worker.status_changed.connect(self._set_status)
        self._worker.progress_changed.connect(self._set_progress)
        self._worker.log_message.connect(self._append_log)
        self._worker.batch_finished.connect(self._on_batch_finished)
        self._worker.finished.connect(self._on_worker_finished)
        self._worker.start()

    def _set_progress(self, row, value):
        progress = self.table.cellWidget(row, 3)
        if progress is not None:
            progress.setValue(value)

    def _append_log(self, message):
        self.log_view.appendPlainText(message)
        self.log_view.verticalScrollBar().setValue(
            self.log_view.verticalScrollBar().maximum()
        )

    def _on_batch_finished(self, completed, failed, stopped):
        self._last_result = (completed, failed, stopped)

    def _on_worker_finished(self):
        result = self._last_result or (0, 0, True)
        completed, failed, stopped = result
        worker = self._worker
        self._worker = None
        if worker is not None:
            worker.deleteLater()
        self.origin_button.setEnabled(True)
        self.refresh_button.setEnabled(True)
        self.destination_button.setEnabled(self._origin is not None)
        self.default_button.setEnabled(
            self._origin is not None and self._custom_destination is not None
        )
        self.start_button.setText("Iniciar conversao")
        can_start = any(
            status in ("Na fila", "Erro") for status, _ in self._statuses
        )
        self.start_button.setEnabled(
            can_start and shutil.which("ffmpeg") is not None
        )

        if stopped:
            queued = sum(status == "Na fila" for status, _ in self._statuses)
            message = (
                f"Parado com seguranca. {completed} concluido(s), {failed} erro(s); "
                f"{queued} arquivo(s) continuam na fila."
            )
            self.status_label.setText("Processamento interrompido")
            self.statusBar().showMessage(message)
            self._append_log(message)
        else:
            message = f"Processamento concluido: {completed} concluido(s), {failed} erro(s)."
            self.status_label.setText(message)
            self.statusBar().showMessage(message)
            self._append_log(message)
            self._notify_completion(completed, failed)

        if self._close_after_worker:
            self._close_after_worker = False
            QTimer.singleShot(0, self.close)

    def _notify_completion(self, completed, failed):
        gif_path = Path(__file__).resolve().parent.parent / "midia" / "hello-lizard.gif"
        dialog = QDialog(self)
        dialog.setWindowTitle("Conversao concluida")
        dialog.setModal(True)
        dialog.setMinimumWidth(340)

        layout = QVBoxLayout(dialog)
        gif_label = QLabel()
        gif_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        movie = QMovie(str(gif_path), parent=gif_label)
        if not movie.isValid():
            message = f"Nao foi possivel carregar o GIF de conclusao: {gif_path}"
            self._append_log(message)
            QMessageBox.warning(self, "Aviso", message)
            return

        movie.setScaledSize(QSize(260, 347))
        gif_label.setMovie(movie)
        layout.addWidget(gif_label)

        summary = QLabel(
            f"Conversoes finalizadas!\n"
            f"{completed} arquivo(s) concluido(s), {failed} com erro."
        )
        summary.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(summary)

        close_button = QPushButton("Fechar")
        close_button.clicked.connect(dialog.accept)
        layout.addWidget(close_button)

        movie.start()
        dialog.exec()
        movie.stop()

    def closeEvent(self, event):
        if self._worker and self._worker.isRunning():
            self._close_after_worker = True
            self._worker.request_stop()
            self.statusBar().showMessage(
                "Aguardando a conversao atual terminar para fechar com seguranca."
            )
            event.ignore()
            return
        if self.tray_icon:
            self.tray_icon.hide()
        event.accept()


def main():
    if os.name == "nt":
        os.environ.setdefault("QT_SCALE_FACTOR_ROUNDING_POLICY", "PassThrough")
    app = QApplication(sys.argv)
    app.setApplicationName("ConvertFilme")
    app.setOrganizationName("ConvertFilme")
    app.setStyle("Fusion")
    window = MainWindow()
    window.show()
    return app.exec()
