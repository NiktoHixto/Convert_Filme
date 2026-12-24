import subprocess
import threading

from PySide6.QtCore import QThread, Signal

from convert_filme.core import (
    ConversionError,
    convert_file,
)


class ConversionWorker(QThread):
    status_changed = Signal(int, str, str)
    progress_changed = Signal(int, int)
    log_message = Signal(str)
    batch_finished = Signal(int, int, bool)

    def __init__(self, jobs, already_completed, parent=None):
        super().__init__(parent)
        self._jobs = list(jobs)
        self._already_completed = set(already_completed)
        self._stop_requested = threading.Event()

    def request_stop(self):
        self._stop_requested.set()

    def run(self):
        completed_count = len(self._already_completed)
        failed_count = 0
        stopped = False

        for index, job in enumerate(self._jobs):
            if index in self._already_completed:
                continue
            if self._stop_requested.is_set():
                stopped = True
                break

            self.status_changed.emit(index, "Processando", "")
            self.progress_changed.emit(index, 0)
            self.log_message.emit(f"Iniciando: {job.source}")

            try:
                job.destination.parent.mkdir(parents=True, exist_ok=True)
                convert_file(
                    job,
                    lambda value, row=index: self.progress_changed.emit(row, value),
                    self.log_message.emit,
                )
                completed_count += 1
                self.status_changed.emit(index, "Concluido", "")
                self.log_message.emit(f"Concluido: {job.destination}")
            except (
                ConversionError,
                FileNotFoundError,
                OSError,
                subprocess.SubprocessError,
            ) as error:
                failed_count += 1
                details = str(error) or error.__class__.__name__
                self.status_changed.emit(index, "Erro", details)
                self.log_message.emit(f"Erro em {job.source}: {details}")
                try:
                    job.destination.unlink(missing_ok=True)
                except OSError as cleanup_error:
                    self.log_message.emit(
                        f"Nao foi possivel remover o arquivo parcial "
                        f"{job.destination}: {cleanup_error}"
                    )

        if self._stop_requested.is_set():
            stopped = True
        self.batch_finished.emit(completed_count, failed_count, stopped)
