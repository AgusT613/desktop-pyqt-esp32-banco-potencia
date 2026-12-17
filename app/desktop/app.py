from datetime import datetime
from pathlib import Path
import time
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QTabWidget,
    QPushButton,
    QFileDialog,
    QMessageBox,
)
from desktop.connection_panel import ConnectionPanel
from desktop.data_exporter import DataExporter
from desktop.hardware_status_panel import HardwareStatusPanel
from desktop.live_charts_view import LiveChartsView
from desktop.parameters_form import ParametersForm
from desktop.serial_monitor import SerialMonitor
from desktop.static_chart_view import StaticChartView
from desktop.theme import (
    DARK_THEME,
    DEFAULT_THEME,
    LIGHT_THEME,
    get_app_stylesheet,
    normalize_theme,
)


class DashboardApp(QMainWindow):
    """Main power-bench desktop application window."""

    def __init__(self, theme: str = DEFAULT_THEME):
        super().__init__()
        self.setWindowTitle("Dashboard - Banco de Potencia")
        self._theme = normalize_theme(theme)
        self._export_enabled = False
        self._reading_active = False
        self._session_start_monotonic: float | None = None
        self.exporter = DataExporter()

        self._setup_ui()
        self.apply_theme(self._theme)
        self._init_services()

    def _setup_ui(self):
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        # --- Tab 1: Real-time monitoring ---
        live_tab = QWidget()
        live_tab.setObjectName("tab_page")
        main_layout = QVBoxLayout(live_tab)

        # Top control row (serial connection + bench parameters + hardware health)
        top_row = QHBoxLayout()

        self.connection_panel = ConnectionPanel(
            "Conexión y Control Serial", theme=self._theme, parent=self
        )
        self.connection_panel.start_reading_requested.connect(self.start_reading)
        self.connection_panel.stop_reading_requested.connect(self.stop_reading)
        self.connection_panel.export_toggled.connect(self._on_export_toggled)
        self.connection_panel.export_folder_requested.connect(
            self.select_export_folder
        )
        self.connection_panel.update_export_folder(self.exporter.get_folder())
        top_row.addWidget(self.connection_panel)

        self.parameters_form = ParametersForm(
            "Parámetros del Banco de Potencia", theme=self._theme, parent=self
        )
        top_row.addWidget(self.parameters_form)

        self.hardware_status = HardwareStatusPanel(
            "Estado del Hardware", theme=self._theme, parent=self
        )
        top_row.addWidget(self.hardware_status)

        main_layout.addLayout(top_row)

        self.live_charts = LiveChartsView(theme=self._theme, parent=self)
        main_layout.addWidget(self.live_charts)

        self.tabs.addTab(live_tab, "Tiempo Real")

        # --- Tab 2: Static CSV chart viewer ---
        self.static_chart = StaticChartView(
            folder_provider=self.exporter.get_folder,
            theme=self._theme,
            parent=self,
        )
        self.static_chart.setObjectName("tab_page")
        self.tabs.addTab(self.static_chart, "Gráfico Estático")

        # Theme switch button in the top-right corner of the tab bar
        theme_container = QWidget()
        theme_container.setObjectName("theme_container")
        theme_layout = QHBoxLayout(theme_container)
        theme_layout.setContentsMargins(0, 2, 6, 2)
        self.btn_theme = QPushButton()
        self.btn_theme.setObjectName("btn_theme")
        self.btn_theme.clicked.connect(self.toggle_theme)
        theme_layout.addWidget(self.btn_theme)
        self.tabs.setCornerWidget(theme_container, Qt.Corner.TopRightCorner)

    def apply_theme(self, theme: str):
        """Apply the requested theme ('light' or 'dark') across the app and plots."""
        self._theme = normalize_theme(theme)
        self.setStyleSheet(get_app_stylesheet(self._theme))
        self.connection_panel.apply_theme(self._theme)
        self.parameters_form.apply_theme(self._theme)
        self.hardware_status.apply_theme(self._theme)
        self.live_charts.apply_theme(self._theme)
        self.static_chart.apply_theme(self._theme)

        if self._theme == LIGHT_THEME:
            self.btn_theme.setText("Tema: Claro (Cambiar a Oscuro)")
        else:
            self.btn_theme.setText("Tema: Oscuro (Cambiar a Claro)")

    def toggle_theme(self):
        """Toggle between light and dark themes."""
        next_theme = DARK_THEME if self._theme == LIGHT_THEME else LIGHT_THEME
        self.apply_theme(next_theme)

    def get_theme(self) -> str:
        """Return the active theme name ('light' or 'dark')."""
        return self._theme

    def _init_services(self):
        """Initialize the serial monitor and connect its Qt signals."""
        self.serial_worker = SerialMonitor(
            port=self.connection_panel.get_port(),
            baudrate=self.connection_panel.get_baudrate(),
            parent=self,
        )
        self.serial_worker.data_received.connect(self._process_incoming_data)
        self.serial_worker.invalid_line.connect(
            self.hardware_status.record_invalid_line
        )
        self.serial_worker.state_changed.connect(self._on_serial_state_changed)
        self.serial_worker.error_occurred.connect(self._show_serial_error)

    def select_export_folder(self) -> bool:
        """Open a folder picker to select where CSV session files are saved."""
        folder = QFileDialog.getExistingDirectory(
            self,
            "Seleccionar carpeta para exportar CSV",
            self.exporter.get_folder(),
        )
        if folder:
            self.exporter.set_folder(folder)
            self.connection_panel.update_export_folder(folder)
            return True
        return False

    def _start_export_file(self):
        """Create a new CSV session file if export is enabled and not yet recording."""
        if not self._export_enabled or self.exporter.is_recording():
            return
        try:
            path = self.exporter.start_file(
                mass_kg=self.parameters_form.get_flywheel_mass_kg(),
                diameter_cm=self.parameters_form.get_flywheel_diameter_cm(),
            )
            print(f"Exporting session to: {path}")
        except Exception as exc:
            self._export_enabled = False
            self.connection_panel.set_export_checked(False)
            QMessageBox.warning(
                self,
                "Error de Exportación",
                f"No se pudo iniciar el archivo CSV:\n{exc}",
            )

    def _close_export_file(self) -> tuple[str | None, int]:
        """Close the active CSV file without opening any modal dialog."""
        saved_path, sample_count = self.exporter.close_file()
        if saved_path and sample_count > 0:
            print(f"Saved CSV session ({sample_count} samples): {saved_path}")
        return saved_path, sample_count

    def _notify_export_saved(self, saved_path: str | None, sample_count: int):
        """Show confirmation dialog once reading and file writing have fully stopped."""
        if saved_path and sample_count > 0:
            QMessageBox.information(
                self,
                "Exportación Finalizada",
                f"Se guardaron {sample_count} muestras en:\n{Path(saved_path).name}\n\n"
                f"Carpeta: {Path(saved_path).parent}",
            )

    def start_reading(self, port: str, baudrate: int):
        """Validate initial bench params, open serial port, and send config to ESP32."""
        params_command = self.parameters_form.build_params_command()
        if params_command is None:
            QMessageBox.warning(
                self,
                "Parámetros inválidos",
                "Ingrese valores numéricos positivos para el peso y diámetro del volante antes de iniciar la lectura.",
            )
            return

        if self._export_enabled and not self.exporter.get_folder():
            if not self.select_export_folder():
                self._export_enabled = False
                self.connection_panel.set_export_checked(False)

        self.serial_worker.configure(port, baudrate)
        self.hardware_status.reset_metrics()
        if self.serial_worker.connect_port():
            self._reading_active = True
            self.serial_worker.send_command(params_command)
            print(f"Initial parameters sent to bench: {params_command}")
            self.parameters_form.set_inputs_enabled(False, params_command)

            self._session_start_monotonic = time.monotonic()
            self.live_charts.reset_data()
            self.live_charts.start_rendering()
            if self._export_enabled:
                self._start_export_file()
            self._update_export_indicator()

    def stop_reading(self, notify_export: bool = True):
        """Stop serial acquisition and close CSV before showing any modal dialog."""
        self._reading_active = False
        saved_path, sample_count = self._close_export_file()
        self.serial_worker.stop()
        self.live_charts.stop_rendering()
        self.parameters_form.set_inputs_enabled(True)
        self._update_export_indicator()
        if notify_export:
            self._notify_export_saved(saved_path, sample_count)

    def _on_serial_state_changed(self, connected: bool, message: str):
        self.connection_panel.update_connection_status(connected, message)
        self.hardware_status.update_connection(connected, message)
        if not connected:
            self._reading_active = False
            self.live_charts.stop_rendering()
            self.parameters_form.set_inputs_enabled(True)
            saved_path, sample_count = self._close_export_file()
            self._update_export_indicator()
            self._notify_export_saved(saved_path, sample_count)
            return
        self._update_export_indicator()

    def _on_export_toggled(self, enabled: bool):
        if enabled and not self.exporter.get_folder():
            if not self.select_export_folder():
                self._export_enabled = False
                self.connection_panel.set_export_checked(False)
                self._update_export_indicator()
                return

        self._export_enabled = enabled
        if enabled and self._reading_active and self.serial_worker.is_connected():
            if self._session_start_monotonic is None:
                self._session_start_monotonic = time.monotonic()
            self._start_export_file()
            self._update_export_indicator()
        elif not enabled and self.exporter.is_recording():
            saved_path, sample_count = self._close_export_file()
            self._update_export_indicator()
            self._notify_export_saved(saved_path, sample_count)
        else:
            self._update_export_indicator()

    def _process_incoming_data(self, payload: dict):
        """Update live plots, hardware status panel, and active CSV file."""
        if not self._reading_active:
            return

        self.live_charts.update_data(payload)
        self.hardware_status.record_packet(payload)

        if (
            self._export_enabled
            and self.serial_worker.is_connected()
            and self.exporter.is_recording()
        ):
            if self._session_start_monotonic is None:
                self._session_start_monotonic = time.monotonic()
            elapsed_s = time.monotonic() - self._session_start_monotonic
            self.exporter.record_sample(
                timestamp_iso=datetime.now().isoformat(timespec="milliseconds"),
                elapsed_s=elapsed_s,
                rpm1=float(payload.get("rpm1", 0.0)),
                power1=float(payload.get("power1", 0.0)),
            )
            self._update_export_indicator()

    def _update_export_indicator(self):
        self.connection_panel.update_export_status(
            enabled=self._export_enabled,
            samples=self.exporter.get_sample_count(),
            recording=self.exporter.is_recording(),
        )

    def _show_serial_error(self, message: str):
        self.hardware_status.record_serial_error(message)
        QMessageBox.warning(self, "Error de Conexión Serial", message)

    def closeEvent(self, event):
        """Safely close serial port and active CSV file on window close."""
        print("Closing application...")
        self.stop_reading(notify_export=False)
        event.accept()
