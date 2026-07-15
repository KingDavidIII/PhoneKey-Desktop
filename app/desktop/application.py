from __future__ import annotations

import argparse
import sys

from PySide6.QtCore import QLockFile
from PySide6.QtWidgets import QApplication, QMessageBox

from app import __version__
from app.bootstrap import app_data_dir
from app.config import SettingsRepository
from app.desktop.main_window import MainWindow
from app.logging_setup import configure_file_logging


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--minimized", action="store_true")
    return parser.parse_known_args()[0]


def run() -> int:
    args = _arguments()
    application = QApplication(sys.argv)
    application.setApplicationName("PhoneKey")
    application.setApplicationDisplayName("PhoneKey Desktop")
    application.setApplicationVersion(__version__)
    application.setOrganizationName("King David Labs")
    application.setQuitOnLastWindowClosed(False)

    lock = QLockFile(str(app_data_dir() / "phonekey.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        QMessageBox.information(
            None,
            "PhoneKey is already running",
            "PhoneKey Desktop is already open. Check the Windows system tray.",
        )
        return 0

    repository = SettingsRepository()
    settings = repository.load()
    configure_file_logging(settings.log_level)

    window = MainWindow(
        repository,
        settings,
        start_minimized=args.minimized,
    )
    window.initial_show()
    exit_code = application.exec()
    lock.unlock()
    return exit_code
