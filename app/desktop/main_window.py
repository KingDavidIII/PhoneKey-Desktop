from __future__ import annotations

import io
import logging
from typing import Any

import qrcode
from PySide6.QtCore import QByteArray, QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QCloseEvent, QDesktopServices, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QSystemTrayIcon,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app import __version__
from app.bootstrap import app_data_dir, resource_path
from app.config import AppSettings, SettingsRepository
from app.network import build_pairing_url, discover_lan_ipv4
from app.server_controller import ServerController
from app.server_settings import ServerSettings
from app.windows_startup import is_launch_at_login_enabled, set_launch_at_login

logger = logging.getLogger(__name__)


def _load_png_pixmap(data: bytes) -> QPixmap:
    """Load generated PNG bytes using Qt's binary-data type."""

    pixmap = QPixmap()

    if not pixmap.loadFromData(QByteArray(data)):
        raise RuntimeError("Unable to load the generated QR-code image.")

    return pixmap


class EventBridge(QObject):
    server_event = Signal(str, object)
    log_event = Signal(str)


class QtLogHandler(logging.Handler):
    def __init__(self, bridge: EventBridge) -> None:
        super().__init__()
        self._bridge = bridge

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._bridge.log_event.emit(self.format(record))
        except Exception:
            self.handleError(record)


class MainWindow(QMainWindow):
    def __init__(
        self,
        repository: SettingsRepository,
        settings: AppSettings,
        *,
        start_minimized: bool = False,
    ) -> None:
        super().__init__()
        self._repository = repository
        self._settings = settings
        self._forced_minimized = start_minimized
        self._quitting = False
        self._last_client = "None"
        self._bridge = EventBridge()
        self._bridge.server_event.connect(self._handle_server_event)
        self._bridge.log_event.connect(self._append_log)
        self._controller = ServerController(self._emit_server_event)

        self._configure_logging_bridge()
        self._build_window()
        self._build_tray()
        self._sync_controls_from_settings()
        self._refresh_pairing_details()
        self._set_server_state("stopped")

        if self._settings.auto_start_server:
            QTimer.singleShot(150, self.start_server)

    def _configure_logging_bridge(self) -> None:
        handler = QtLogHandler(self._bridge)
        handler.setFormatter(
            logging.Formatter("%(asctime)s | %(levelname)s | %(message)s", "%H:%M:%S")
        )
        logging.getLogger().addHandler(handler)
        self._qt_log_handler = handler

    def _build_window(self) -> None:
        self.setWindowTitle(f"PhoneKey Desktop {__version__}")
        self.setMinimumSize(1180, 900)
        self.resize(1220, 940)
        self.setWindowIcon(QIcon(str(resource_path("app/assets/phonekey.ico"))))

        root = QWidget()
        root.setObjectName("appRoot")
        self.setCentralWidget(root)
        page = QVBoxLayout(root)
        page.setContentsMargins(28, 24, 28, 24)
        page.setSpacing(18)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("PhoneKey Desktop")
        title.setObjectName("title")
        subtitle = QLabel("Use your phone as a secure wireless keyboard and clipboard for this PC")
        subtitle.setObjectName("subtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()
        self.status_badge = QLabel("Stopped")
        self.status_badge.setObjectName("statusBadge")
        self.status_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.addWidget(self.status_badge)
        page.addLayout(header)

        main_grid = QGridLayout()
        main_grid.setHorizontalSpacing(18)
        main_grid.setVerticalSpacing(18)
        main_grid.setColumnStretch(0, 4)
        main_grid.setColumnStretch(1, 6)
        page.addLayout(main_grid, 1)

        pairing_box = QGroupBox("Phone pairing")
        pairing_box.setObjectName("pairingBox")
        pairing_box.setMinimumWidth(500)
        pairing_box.setMinimumHeight(510)
        pairing_box.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.MinimumExpanding,
        )

        pairing_layout = QVBoxLayout(pairing_box)
        pairing_layout.setContentsMargins(24, 30, 24, 22)
        pairing_layout.setSpacing(12)

        qr_container = QWidget()
        qr_container.setObjectName("qrContainer")
        qr_container.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )

        qr_container_layout = QVBoxLayout(qr_container)
        qr_container_layout.setContentsMargins(0, 0, 0, 0)
        qr_container_layout.setSpacing(0)

        self.qr_label = QLabel()
        self.qr_label.setObjectName("qrPanel")
        self.qr_label.setFixedSize(230, 230)
        self.qr_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qr_label.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Fixed,
        )
        self.qr_label.setToolTip("Scan this QR code with your phone.")

        qr_container_layout.addWidget(
            self.qr_label,
            alignment=Qt.AlignmentFlag.AlignHCenter,
        )
        pairing_layout.addWidget(qr_container)

        url_title = QLabel("Pairing address")
        url_title.setObjectName("fieldLabel")
        url_title.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Fixed,
        )
        pairing_layout.addWidget(url_title)

        self.url_label = QPlainTextEdit()
        self.url_label.setObjectName("urlField")
        self.url_label.setReadOnly(True)
        self.url_label.setFixedHeight(72)
        self.url_label.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        self.url_label.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.url_label.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.url_label.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.url_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        self.url_label.setToolTip("Complete address used to connect your phone.")
        pairing_layout.addWidget(self.url_label)

        pair_buttons = QHBoxLayout()
        pair_buttons.setContentsMargins(0, 0, 0, 0)
        pair_buttons.setSpacing(12)

        self.copy_button = QPushButton("Copy pairing link")
        self.copy_button.setMinimumHeight(48)
        self.copy_button.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        self.copy_button.setToolTip("Copy the complete pairing address to the Windows clipboard.")
        self.copy_button.clicked.connect(self.copy_pairing_url)

        self.preview_button = QPushButton("Open phone UI")
        self.preview_button.setMinimumHeight(48)
        self.preview_button.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        self.preview_button.setToolTip("Open the phone keyboard interface in this PC's browser.")
        self.preview_button.clicked.connect(self.open_phone_ui)

        pair_buttons.addWidget(self.copy_button)
        pair_buttons.addWidget(self.preview_button)
        pairing_layout.addLayout(pair_buttons)

        main_grid.addWidget(
            pairing_box,
            0,
            0,
            2,
            1,
            Qt.AlignmentFlag.AlignTop,
        )

        status_box = QGroupBox("Server control")
        status_box.setMinimumHeight(238)
        status_layout = QVBoxLayout(status_box)
        status_layout.setSpacing(12)

        self.connection_label = QLabel("No phone connected")
        self.connection_label.setObjectName("connectionTitle")
        self.device_detail = QLabel("Last device: None")
        self.device_detail.setObjectName("muted")
        status_layout.addWidget(self.connection_label)
        status_layout.addWidget(self.device_detail)

        self.server_button = QPushButton("Start PhoneKey server")
        self.server_button.setObjectName("serverActionButton")
        self.server_button.setProperty("mode", "start")
        self.server_button.setMinimumHeight(44)
        self.server_button.clicked.connect(self._toggle_server_from_ui)
        status_layout.addWidget(self.server_button)

        server_help = QLabel("Turns phone keyboard access on or off on this PC.")
        server_help.setObjectName("muted")
        server_help.setWordWrap(True)
        status_layout.addWidget(server_help)

        self.rotate_button = QPushButton("Rotate pairing key")
        self.rotate_button.setMinimumHeight(40)
        self.rotate_button.clicked.connect(self.rotate_pairing_key)
        status_layout.addWidget(self.rotate_button)
        main_grid.addWidget(status_box, 0, 1)

        settings_box = QGroupBox("Application settings")
        settings_box.setMinimumHeight(260)
        settings_layout = QGridLayout(settings_box)
        settings_layout.setVerticalSpacing(12)
        settings_layout.setColumnStretch(0, 1)
        settings_layout.setColumnStretch(1, 1)

        settings_layout.addWidget(QLabel("Network port"), 0, 0)
        self.port_input = QSpinBox()
        self.port_input.setRange(1024, 65_535)
        self.port_input.setMinimumHeight(38)
        self.port_input.setMinimumWidth(160)
        self.port_input.setToolTip("Restart the server after changing the port.")
        settings_layout.addWidget(self.port_input, 0, 1)

        self.auto_start_checkbox = QCheckBox("Start server when PhoneKey opens")
        self.start_minimized_checkbox = QCheckBox("Start minimised to the system tray")
        self.minimise_to_tray_checkbox = QCheckBox("Keep running when the window closes")
        self.login_checkbox = QCheckBox("Start PhoneKey when I sign in to Windows")
        settings_layout.addWidget(self.auto_start_checkbox, 1, 0, 1, 2)
        settings_layout.addWidget(self.start_minimized_checkbox, 2, 0, 1, 2)
        settings_layout.addWidget(self.minimise_to_tray_checkbox, 3, 0, 1, 2)
        settings_layout.addWidget(self.login_checkbox, 4, 0, 1, 2)

        self.auto_start_checkbox.toggled.connect(self._save_ui_settings)
        self.start_minimized_checkbox.toggled.connect(self._save_ui_settings)
        self.minimise_to_tray_checkbox.toggled.connect(self._save_ui_settings)
        self.login_checkbox.toggled.connect(self._toggle_launch_at_login)
        self.port_input.valueChanged.connect(self._port_changed)
        main_grid.addWidget(settings_box, 1, 1)

        log_box = QGroupBox("Activity")
        log_layout = QVBoxLayout(log_box)
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.document().setMaximumBlockCount(800)
        self.log_view.setPlaceholderText("Server activity will appear here.")
        log_layout.addWidget(self.log_view)
        page.addWidget(log_box, 1)

        footer = QHBoxLayout()
        self.data_button = QPushButton("Open app data folder")
        self.data_button.clicked.connect(self.open_app_data)
        footer.addWidget(self.data_button)
        footer.addStretch()
        footer_text = QLabel(f"PhoneKey Desktop v{__version__} • Local network only")
        footer_text.setObjectName("muted")
        footer.addWidget(footer_text)
        page.addLayout(footer)

        self.setStyleSheet(self._stylesheet())

    def _build_tray(self) -> None:
        icon = QIcon(str(resource_path("app/assets/phonekey.ico")))
        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip("PhoneKey Desktop")
        self.tray.activated.connect(self._tray_activated)

        menu = QMenu()
        show_action = QAction("Open PhoneKey", self)
        show_action.triggered.connect(self.show_from_tray)
        self.tray_toggle_action = QAction("Start server", self)
        self.tray_toggle_action.triggered.connect(self._toggle_server_from_tray)
        quit_action = QAction("Exit", self)
        quit_action.triggered.connect(self.quit_application)
        menu.addAction(show_action)
        menu.addAction(self.tray_toggle_action)
        menu.addSeparator()
        menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        self.tray.show()

    def _sync_controls_from_settings(self) -> None:
        controls = (
            self.port_input,
            self.auto_start_checkbox,
            self.start_minimized_checkbox,
            self.minimise_to_tray_checkbox,
            self.login_checkbox,
        )
        for control in controls:
            control.blockSignals(True)

        self.port_input.setValue(self._settings.port)
        self.auto_start_checkbox.setChecked(self._settings.auto_start_server)
        self.start_minimized_checkbox.setChecked(self._settings.start_minimized)
        self.minimise_to_tray_checkbox.setChecked(self._settings.minimise_to_tray)
        self.login_checkbox.setChecked(is_launch_at_login_enabled())

        for control in controls:
            control.blockSignals(False)

    def start_server(self) -> None:
        if self._controller.is_running:
            return

        self._settings.port = self.port_input.value()
        self._save_settings()
        self._refresh_pairing_details()
        self._controller.start(ServerSettings.from_app_settings(self._settings))

    def stop_server(self) -> None:
        self.server_button.setEnabled(False)
        self._controller.stop()

    def _toggle_server_from_ui(self) -> None:
        if self._controller.state == "running":
            self.stop_server()
        else:
            self.start_server()

    def rotate_pairing_key(self) -> None:
        was_running = self._controller.is_running
        if was_running:
            answer = QMessageBox.question(
                self,
                "Rotate pairing key",
                "This disconnects currently paired phones. Continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            self._controller.stop(wait=True)

        self._settings.rotate_pairing_key()
        self._save_settings()
        self._refresh_pairing_details()
        self._append_log("Pairing key rotated. Existing phone sessions are no longer authorised.")
        if was_running:
            self.start_server()

    def copy_pairing_url(self) -> None:
        QApplication.clipboard().setText(self._pairing_url())
        self.statusBar().showMessage("Pairing link copied.", 2500)

    def open_phone_ui(self) -> None:
        QDesktopServices.openUrl(QUrl(self._pairing_url()))

    def open_app_data(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(app_data_dir())))

    def show_from_tray(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def quit_application(self) -> None:
        self._quitting = True
        self.tray.hide()
        self._controller.stop(wait=True)
        logging.getLogger().removeHandler(self._qt_log_handler)
        QApplication.quit()

    def initial_show(self) -> None:
        should_hide = self._forced_minimized or self._settings.start_minimized
        if should_hide and QSystemTrayIcon.isSystemTrayAvailable():
            self.hide()
            self.tray.showMessage(
                "PhoneKey Desktop",
                "PhoneKey is running in the system tray.",
                QSystemTrayIcon.MessageIcon.Information,
                2500,
            )
        else:
            self.show()

    def closeEvent(self, event: QCloseEvent) -> None:
        if (
            not self._quitting
            and self._settings.minimise_to_tray
            and QSystemTrayIcon.isSystemTrayAvailable()
        ):
            event.ignore()
            self.hide()
            self.tray.showMessage(
                "PhoneKey is still running",
                "Use the tray icon to reopen or exit PhoneKey.",
                QSystemTrayIcon.MessageIcon.Information,
                2000,
            )
            return

        self._quitting = True
        self._controller.stop(wait=True)
        event.accept()

    def _emit_server_event(self, event_name: str, payload: dict[str, Any]) -> None:
        self._bridge.server_event.emit(event_name, payload)

    def _handle_server_event(self, event_name: str, payload: object) -> None:
        data = payload if isinstance(payload, dict) else {}

        if event_name == "server_starting":
            self._set_server_state("starting")
            self._append_log(f"Starting local server on port {data.get('port')}…")
        elif event_name == "server_started":
            self._set_server_state("running")
            self._append_log("PhoneKey server is ready for phone connections.")
        elif event_name == "server_stopping":
            self._set_server_state("stopping")
        elif event_name == "server_stopped":
            self._set_server_state("stopped")
            self.connection_label.setText("No phone connected")
            self._append_log("PhoneKey server stopped.")
        elif event_name == "server_error":
            self._set_server_state("error")
            message = str(data.get("message", "Unknown server error"))
            self._append_log(f"Server error: {message}")
            QMessageBox.critical(
                self,
                "PhoneKey could not start",
                f"The local server failed to start.\n\n{message}\n\n"
                "The selected port may already be in use.",
            )
        elif event_name == "client_connected":
            count = int(data.get("count", 1))
            self._last_client = str(data.get("address", "Unknown"))
            self.connection_label.setText(
                f"{count} phone connected" if count == 1 else f"{count} phones connected"
            )
            self.device_detail.setText(f"Last device: {self._last_client}")
            self._append_log(f"Phone connected from {self._last_client}.")
            self.tray.showMessage(
                "Phone connected",
                f"Device {self._last_client} is ready to type.",
                QSystemTrayIcon.MessageIcon.Information,
                2000,
            )
        elif event_name == "client_disconnected":
            count = int(data.get("count", 0))
            self.connection_label.setText(
                "No phone connected"
                if count == 0
                else f"{count} phone connected"
                if count == 1
                else f"{count} phones connected"
            )
            self._append_log(f"Phone disconnected from {data.get('address', 'Unknown')}.")

    def _set_server_state(self, state: str) -> None:
        labels = {
            "stopped": "Stopped",
            "starting": "Starting…",
            "running": "Running",
            "stopping": "Stopping…",
            "error": "Error",
        }
        self.status_badge.setText(labels[state])
        self.status_badge.setProperty("state", state)
        self.status_badge.style().unpolish(self.status_badge)
        self.status_badge.style().polish(self.status_badge)

        running = state == "running"
        busy = state in {"starting", "stopping"}

        button_labels = {
            "stopped": "Start PhoneKey server",
            "starting": "Starting PhoneKey…",
            "running": "Stop PhoneKey server",
            "stopping": "Stopping PhoneKey…",
            "error": "Start PhoneKey server",
        }
        self.server_button.setText(button_labels[state])
        self.server_button.setEnabled(not busy)
        self.server_button.setProperty("mode", "stop" if running else "start")
        self.server_button.style().unpolish(self.server_button)
        self.server_button.style().polish(self.server_button)

        self.port_input.setEnabled(not running and not busy)
        self.rotate_button.setEnabled(not busy)
        self.tray_toggle_action.setText("Stop server" if running else "Start server")
        self.tray.setToolTip(f"PhoneKey Desktop — {labels[state]}")

    def _toggle_server_from_tray(self) -> None:
        if self._controller.state == "running":
            self.stop_server()
        else:
            self.start_server()

    def _tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in {
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        }:
            self.show_from_tray()

    def _pairing_url(self) -> str:
        return build_pairing_url(
            discover_lan_ipv4(),
            self._settings.port,
            self._settings.session_token,
        )

    def _refresh_pairing_details(self) -> None:
        url = self._pairing_url()
        self.url_label.setPlainText(url)

        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_Q,
            box_size=10,
            border=4,
        )
        qr.add_data(url)
        qr.make(fit=True)

        image = qr.make_image(
            fill_color="#111827",
            back_color="#ffffff",
        ).convert("RGB")

        buffer = io.BytesIO()
        image.save(buffer, format="PNG")

        pixmap = _load_png_pixmap(buffer.getvalue())

        self.qr_label.setPixmap(
            pixmap.scaled(
                206,
                206,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.FastTransformation,
            )
        )

    def _port_changed(self, value: int) -> None:
        self._settings.port = value
        self._save_settings()
        self._refresh_pairing_details()

    def _save_ui_settings(self) -> None:
        self._settings.auto_start_server = self.auto_start_checkbox.isChecked()
        self._settings.start_minimized = self.start_minimized_checkbox.isChecked()
        self._settings.minimise_to_tray = self.minimise_to_tray_checkbox.isChecked()
        self._save_settings()

    def _toggle_launch_at_login(self, enabled: bool) -> None:
        try:
            set_launch_at_login(enabled)
        except OSError as exc:
            self.login_checkbox.blockSignals(True)
            self.login_checkbox.setChecked(not enabled)
            self.login_checkbox.blockSignals(False)
            QMessageBox.warning(
                self,
                "Windows startup setting",
                f"PhoneKey could not update the Windows startup setting.\n\n{exc}",
            )
            return

        self._settings.launch_at_login = enabled
        self._save_settings()

    def _save_settings(self) -> None:
        try:
            self._repository.save(self._settings)
        except OSError as exc:
            logger.error("Could not save application settings: %s", exc)

    def _append_log(self, message: str) -> None:
        self.log_view.append(message)

    @staticmethod
    def _stylesheet() -> str:
        return """
        QMainWindow {
            background: #090d16;
        }
        QWidget {
            color: #e5e7eb;
            font-family: "Segoe UI";
            font-size: 13px;
        }
        QWidget#appRoot {
            background: #090d16;
        }
        QLabel#title {
            font-size: 28px;
            font-weight: 700;
            color: #f8fafc;
        }
        QLabel#subtitle, QLabel#muted {
            color: #9aa8bb;
            background: transparent;
        }
        QLabel#statusBadge {
            min-width: 104px;
            min-height: 46px;
            padding: 8px 14px;
            border-radius: 15px;
            font-weight: 700;
            background: #27272a;
            color: #e4e4e7;
        }
        QLabel#statusBadge[state="running"] {
            background: #063f2b;
            color: #6ee7b7;
        }
        QLabel#statusBadge[state="starting"], QLabel#statusBadge[state="stopping"] {
            background: #3b2f08;
            color: #fde68a;
        }
        QLabel#statusBadge[state="error"] {
            background: #4c1111;
            color: #fca5a5;
        }
        QGroupBox {
            background: #111827;
            border: 1px solid #243044;
            border-radius: 14px;
            margin-top: 14px;
            padding: 16px;
            font-weight: 700;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 16px;
            padding: 0 6px;
            color: #dbe4f0;
            background: #111827;
        }
        QGroupBox#pairingBox {
            background-color: #111827;
            border: 1px solid #334155;
            border-radius: 16px;
            margin-top: 14px;
            padding-top: 10px;
        }

        QGroupBox#pairingBox::title {
            subcontrol-origin: margin;
            subcontrol-position: top left;
            left: 18px;
            padding: 0 8px;
            color: #f8fafc;
            background-color: #111827;
            font-weight: 700;
        }

        QWidget#qrContainer {
            background: transparent;
        }

        QLabel#qrPanel {
            background: #ffffff;
            border: 1px solid #475569;
            border-radius: 12px;
            padding: 10px;
        }
        QLabel#fieldLabel {
            color: #cbd5e1;
            background: transparent;
            font-size: 12px;
            font-weight: 700;
            padding: 0;
        }

        QPlainTextEdit#urlField {
            background-color: #070b12;
            border: 1px solid #3b82f6;
            border-radius: 9px;
            padding: 8px 10px;
            color: #93c5fd;
            selection-background-color: #2563eb;
            selection-color: #ffffff;
            font-family: Consolas, "Courier New", monospace;
            font-size: 12px;
        }

        QPlainTextEdit#urlField:focus {
            border-color: #60a5fa;
        }
        QLabel#connectionTitle {
            font-size: 20px;
            font-weight: 700;
            color: #f8fafc;
            background: transparent;
        }
        QPushButton {
            min-height: 22px;
            background: #1d283a;
            color: #f1f5f9;
            border: 1px solid #3a4a61;
            border-radius: 8px;
            padding: 9px 13px;
            font-weight: 600;
        }
        QPushButton:hover {
            background: #2a3a52;
            border-color: #52657f;
        }
        QPushButton:pressed {
            background: #162033;
        }
        QPushButton:disabled {
            color: #a7b2c2;
            background: #182231;
            border-color: #2b394d;
        }
        QPushButton#serverActionButton[mode="start"] {
            background: #2563eb;
            border-color: #60a5fa;
            color: #ffffff;
            font-size: 14px;
            font-weight: 700;
        }
        QPushButton#serverActionButton[mode="start"]:hover {
            background: #1d4ed8;
        }
        QPushButton#serverActionButton[mode="stop"] {
            background: #991b1b;
            border-color: #ef4444;
            color: #ffffff;
            font-size: 14px;
            font-weight: 700;
        }
        QPushButton#serverActionButton[mode="stop"]:hover {
            background: #7f1d1d;
        }
        QSpinBox, QTextEdit {
            background: #070b12;
            border: 1px solid #33445c;
            border-radius: 8px;
            padding: 7px 10px;
            color: #f1f5f9;
            selection-background-color: #2563eb;
        }
        QSpinBox:disabled {
            color: #a7b2c2;
            background: #151d2a;
        }
        QSpinBox::up-button, QSpinBox::down-button {
            width: 22px;
            background: #1d283a;
            border-left: 1px solid #33445c;
        }
        QCheckBox {
            min-height: 24px;
            padding: 3px 0;
            spacing: 9px;
            color: #e2e8f0;
            background: transparent;
        }
        QCheckBox::indicator {
            width: 18px;
            height: 18px;
        }
        QTextEdit {
            font-family: Consolas;
        }
        QStatusBar {
            color: #93c5fd;
            background: #090d16;
        }
        """
