import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from convert_filme.core import ConversionError, ConversionJob
from convert_filme.gui import MainWindow
from convert_filme.settings import load_settings, save_settings
from convert_filme.worker import ConversionWorker
import convert_filme.settings as settings_module


APP = QApplication.instance() or QApplication([])
APP.setApplicationName("ConvertFilmeTests")
APP.setOrganizationName("ConvertFilmeTests")


class GuiTests(unittest.TestCase):
    def test_scans_selected_source_without_starting_conversion(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "source"
            (source / "Season 1").mkdir(parents=True)
            (source / "Season 1" / "Episode.mkv").touch()

            with patch("convert_filme.gui.load_settings", return_value={}):
                window = MainWindow()
                APP.processEvents()
                window._origin = source
                window.origin_field.setText(str(source))
                window._update_destination_field()
                window._refresh_list()

                self.assertEqual(len(window._jobs), 1)
                self.assertEqual(window._statuses[0][0], "Na fila")
                self.assertEqual(
                    window._jobs[0].destination,
                    source / "Filmes_Corrigidos" / "Episode.mp4",
                )
                self.assertFalse(window._jobs[0].destination.exists())
                (source / "New Film.mkv").touch()
                window._refresh_list()
                self.assertEqual(len(window._jobs), 2)
                window.close()

    def test_folder_picker_handlers_select_and_persist_paths(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source = root / "source"
            custom_destination = root / "custom-output"
            source.mkdir()
            custom_destination.mkdir()
            (source / "Film.mkv").touch()

            with (
                patch("convert_filme.gui.load_settings", return_value={}),
                patch("convert_filme.gui.save_settings") as save_settings_mock,
                patch(
                    "convert_filme.gui.QFileDialog.getExistingDirectory",
                    side_effect=[str(source), str(custom_destination)],
                ),
            ):
                window = MainWindow()
                APP.processEvents()
                window._select_origin()
                self.assertEqual(window._origin, source)
                self.assertEqual(
                    window._destination(), source / "Filmes_Corrigidos"
                )
                self.assertEqual(len(window._jobs), 1)

                window._select_destination()
                self.assertEqual(window._custom_destination, custom_destination)
                self.assertEqual(window._destination(), custom_destination)
                self.assertEqual(save_settings_mock.call_count, 2)

                window._use_default_destination()
                self.assertIsNone(window._custom_destination)
                self.assertEqual(
                    window._destination(), source / "Filmes_Corrigidos"
                )
                window.close()

    def test_start_button_runs_queue_and_updates_row_status(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            source = Path(temporary_directory) / "source"
            source.mkdir()
            (source / "Film.mkv").touch()

            with (
                patch("convert_filme.gui.load_settings", return_value={}),
                patch("convert_filme.gui.shutil.which", return_value="ffmpeg.exe"),
                patch(
                    "convert_filme.worker.convert_file",
                    side_effect=lambda job, progress, log: (
                        job.destination.write_bytes(b"mp4"),
                        progress(100),
                    ),
                ),
                patch.object(MainWindow, "_notify_completion") as completion_alert,
            ):
                window = MainWindow()
                APP.processEvents()
                window._origin = source
                window.origin_field.setText(str(source))
                window._update_destination_field()
                window._refresh_list()

                window._toggle_processing()
                worker = window._worker
                event_loop = QEventLoop()
                worker.finished.connect(event_loop.quit)
                QTimer.singleShot(5000, event_loop.quit)
                event_loop.exec()
                worker.wait()

                self.assertEqual(window._statuses[0][0], "Concluido")
                self.assertEqual(window.table.cellWidget(0, 3).value(), 100)
                self.assertTrue(window._jobs[0].destination.is_file())
                completion_alert.assert_called_once_with(1, 0)
                window.close()

    def test_settings_round_trip(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            settings_file = Path(temporary_directory) / "settings.json"
            with patch.object(settings_module, "_settings_file", return_value=settings_file):
                save_settings(Path("source"), Path("destination"))
                self.assertEqual(
                    load_settings(),
                    {"origin": "source", "destination": "destination"},
                )


class WorkerTests(unittest.TestCase):
    def _run_worker(self, worker, timeout_ms=5000):
        event_loop = QEventLoop()
        results = []
        worker.batch_finished.connect(lambda *values: results.append(values))
        worker.finished.connect(event_loop.quit)
        worker.start()
        QTimer.singleShot(timeout_ms, event_loop.quit)
        event_loop.exec()
        if worker.isRunning():
            worker.wait()
        return results

    def test_stop_finishes_current_file_and_leaves_next_one_queued(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            jobs = [
                ConversionJob(root / "one.mkv", root / "one.mp4"),
                ConversionJob(root / "two.mkv", root / "two.mp4"),
            ]
            worker = ConversionWorker(jobs, set())
            status_updates = []
            worker.status_changed.connect(
                lambda index, status, details: status_updates.append((index, status))
            )
            started = []

            def fake_convert(job, progress_callback, log_callback):
                started.append(job.source.name)
                time.sleep(0.1)
                progress_callback(100)

            with patch("convert_filme.worker.convert_file", side_effect=fake_convert):
                worker.status_changed.connect(
                    lambda index, status, details: (
                        QTimer.singleShot(0, worker.request_stop)
                        if index == 0 and status == "Processando"
                        else None
                    )
                )
                results = self._run_worker(worker)

            self.assertEqual(started, ["one.mkv"])
            self.assertEqual(results, [(1, 0, True)])
            self.assertIn((0, "Concluido"), status_updates)
            self.assertNotIn((1, "Processando"), status_updates)

    def test_file_error_does_not_prevent_following_conversion(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            jobs = [
                ConversionJob(root / "bad.mkv", root / "bad.mp4"),
                ConversionJob(root / "good.mkv", root / "good.mp4"),
            ]
            worker = ConversionWorker(jobs, set())
            status_updates = []
            worker.status_changed.connect(
                lambda index, status, details: status_updates.append((index, status))
            )

            def fake_convert(job, progress_callback, log_callback):
                if job.source.name == "bad.mkv":
                    raise ConversionError("arquivo invalido")

            with patch("convert_filme.worker.convert_file", side_effect=fake_convert):
                results = self._run_worker(worker)

            self.assertEqual(results, [(1, 1, False)])
            self.assertIn((0, "Erro"), status_updates)
            self.assertIn((1, "Concluido"), status_updates)


if __name__ == "__main__":
    unittest.main()
