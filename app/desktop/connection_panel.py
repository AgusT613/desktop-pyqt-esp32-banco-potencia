from PyQt6.QtWidgets import (
    QGroupBox,
    QFormLayout,
    QHBoxLayout,
    QComboBox,
    QPushButton,
    QLabel,
)
from PyQt6.QtCore import pyqtSignal
from desktop.serial_monitor import SerialMonitor
from desktop.theme import DEFAULT_THEME, get_palette


STANDARD_BAUDRATES = [
    9600,
    19200,
    38400,
    57600,
    115200,
    230400,
    460800,
    921600,
]


class ConnectionPanel(QGroupBox):
    """Serial port/baudrate configuration, reading controls, and CSV export controls."""

    start_reading_requested = pyqtSignal(str, int)
    stop_reading_requested = pyqtSignal()
    export_toggled = pyqtSignal(bool)
    export_folder_requested = pyqtSignal()

    def __init__(
        self,
        title: str = "Conexión y Control Serial",
        theme: str = DEFAULT_THEME,
        parent=None,
    ):
        super().__init__(title, parent)
        self._connected = False
        self._theme = theme
        self._current_folder = ""
        self._status_message = "Desconectado"
        self._export_state = (False, 0, False)

        self._setup_ui()
        self.refresh_ports()
        self.apply_theme(self._theme)

    def _setup_ui(self):
        self.combo_port = QComboBox()
        self.combo_port.setMinimumWidth(200)

        self.btn_refresh = QPushButton("Refrescar")
        self.btn_refresh.clicked.connect(self.refresh_ports)

        self.combo_baudrate = QComboBox()
        for baud in STANDARD_BAUDRATES:
            self.combo_baudrate.addItem(str(baud), baud)
        default_idx = self.combo_baudrate.findData(115200)
        if default_idx >= 0:
            self.combo_baudrate.setCurrentIndex(default_idx)

        self.btn_start = QPushButton("Iniciar Lectura")
        self.btn_start.setObjectName("btn_start")
        self.btn_start.clicked.connect(self._request_start)

        self.btn_stop = QPushButton("Detener Lectura")
        self.btn_stop.setObjectName("btn_stop")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self.stop_reading_requested.emit)

        self.btn_export = QPushButton("Exportar Datos: OFF")
        self.btn_export.setObjectName("btn_export")
        self.btn_export.setCheckable(True)
        self.btn_export.toggled.connect(self._on_export_toggled)

        self.btn_folder = QPushButton("Carpeta...")
        self.btn_folder.clicked.connect(self.export_folder_requested.emit)

        self.label_folder = QLabel("Sin carpeta seleccionada")
        self.label_status = QLabel("Estado: Desconectado")
        self.label_export = QLabel("Captura: Inactiva")

        self._setup_layout()

    def _setup_layout(self):
        layout = QFormLayout()

        port_row = QHBoxLayout()
        port_row.addWidget(self.combo_port, stretch=1)
        port_row.addWidget(self.btn_refresh)

        reading_row = QHBoxLayout()
        reading_row.addWidget(self.btn_start)
        reading_row.addWidget(self.btn_stop)

        export_row = QHBoxLayout()
        export_row.addWidget(self.btn_export)
        export_row.addWidget(self.label_export, stretch=1)

        folder_row = QHBoxLayout()
        folder_row.addWidget(self.btn_folder)
        folder_row.addWidget(self.label_folder, stretch=1)

        layout.addRow("Puerto:", port_row)
        layout.addRow("Baudrate:", self.combo_baudrate)
        layout.addRow("Lectura:", reading_row)
        layout.addRow("Exportación:", export_row)
        layout.addRow("Destino CSV:", folder_row)
        layout.addRow(self.label_status)

        self.setLayout(layout)

    def apply_theme(self, theme: str):
        """Reapply semantic colors when switching between light and dark themes."""
        self._theme = theme
        self.update_export_folder(self._current_folder)
        self.update_connection_status(self._connected, self._status_message)
        enabled, samples, recording = self._export_state
        self.update_export_status(enabled, samples, recording)

    def refresh_ports(self):
        """Reload available serial ports while preserving the current selection."""
        previous_port = self.get_port()
        self.combo_port.clear()

        ports = SerialMonitor.get_port_info()
        if not ports:
            self.combo_port.addItem("Sin puertos disponibles", "")
            self.btn_start.setEnabled(False)
            return

        for name, description in ports:
            label = f"{name} - {description}" if description else name
            self.combo_port.addItem(label, name)

        if previous_port:
            idx = self.combo_port.findData(previous_port)
            if idx >= 0:
                self.combo_port.setCurrentIndex(idx)

        self.btn_start.setEnabled(not self._connected)

    def get_port(self) -> str:
        """Return the selected serial port name (e.g., COM3 or /dev/ttyUSB0)."""
        data = self.combo_port.currentData()
        return data if isinstance(data, str) else ""

    def get_baudrate(self) -> int:
        """Return the selected serial baudrate."""
        data = self.combo_baudrate.currentData()
        return int(data) if data is not None else 115200

    def is_export_enabled(self) -> bool:
        """Return True if the real-time export toggle is checked."""
        return self.btn_export.isChecked()

    def set_export_checked(self, checked: bool):
        """Programmatically set export toggle state without re-emitting export_toggled."""
        self.btn_export.blockSignals(True)
        self.btn_export.setChecked(checked)
        self.btn_export.setText(
            "Exportar Datos: ON" if checked else "Exportar Datos: OFF"
        )
        self.btn_export.blockSignals(False)

    def update_export_folder(self, folder: str):
        """Display the selected CSV destination folder with a full-path tooltip."""
        self._current_folder = folder
        p = get_palette(self._theme)
        if folder:
            text = folder if len(folder) <= 38 else f"...{folder[-35:]}"
            self.label_folder.setText(text)
            self.label_folder.setToolTip(folder)
            self.label_folder.setStyleSheet(f"color: {p['text']}; font-weight: normal;")
        else:
            self.label_folder.setText("Sin carpeta seleccionada")
            self.label_folder.setToolTip("")
            self.label_folder.setStyleSheet(
                f"color: {p['text_muted']}; font-weight: normal;"
            )

    def set_config_enabled(self, enabled: bool):
        """Enable or lock serial port and baudrate controls."""
        self.combo_port.setEnabled(enabled)
        self.btn_refresh.setEnabled(enabled)
        self.combo_baudrate.setEnabled(enabled)

    def update_connection_status(self, connected: bool, message: str):
        """Sync buttons, selector locks, and status label with connection state."""
        self._connected = connected
        self._status_message = message
        p = get_palette(self._theme)

        self.set_config_enabled(not connected)
        self.btn_start.setEnabled(not connected and bool(self.get_port()))
        self.btn_stop.setEnabled(connected)

        self.label_status.setText(f"Estado: {message}")
        if connected:
            color = p["success"]
        elif message == "Desconectado":
            color = p["text_muted"]
        else:
            color = p["warning"]
        self.label_status.setStyleSheet(f"color: {color}; font-weight: bold;")

    def update_export_status(
        self, enabled: bool, samples: int = 0, recording: bool = False
    ):
        """Update the live CSV capture status indicator."""
        self._export_state = (enabled, samples, recording)
        p = get_palette(self._theme)
        if enabled and recording:
            self.label_export.setText(f"Grabando ({samples} muestras)")
            self.label_export.setStyleSheet(
                f"color: {p['warning']}; font-weight: bold;"
            )
        elif enabled:
            text = (
                f"Habilitada ({samples} muestras)"
                if samples > 0
                else "Habilitada (en espera)"
            )
            self.label_export.setText(text)
            self.label_export.setStyleSheet(f"color: {p['info']}; font-weight: bold;")
        else:
            text = (
                f"Inactiva ({samples} capturadas)" if samples > 0 else "Inactiva"
            )
            self.label_export.setText(text)
            self.label_export.setStyleSheet(
                f"color: {p['text_muted']}; font-weight: normal;"
            )

    def _on_export_toggled(self, checked: bool):
        self.btn_export.setText(
            "Exportar Datos: ON" if checked else "Exportar Datos: OFF"
        )
        self.export_toggled.emit(checked)

    def _request_start(self):
        port = self.get_port()
        baudrate = self.get_baudrate()
        if port:
            self.start_reading_requested.emit(port, baudrate)
