from pathlib import Path
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QFileDialog,
    QMessageBox,
    QFrame,
)
import pyqtgraph as pg
from desktop.data_exporter import DataExporter
from desktop.theme import (
    DEFAULT_THEME,
    apply_pyqtgraph_theme,
    get_palette,
)


class StaticChartView(QWidget):
    """Tab widget for loading an exported CSV session and inspecting full-run graphs."""

    def __init__(
        self,
        folder_provider=None,
        theme: str = DEFAULT_THEME,
        parent=None,
    ):
        super().__init__(parent)
        self._folder_provider = folder_provider
        self._theme = theme
        self._current_data: dict | None = None
        self.plots = {}
        self.curves = {}
        self._plot_configs = [
            (
                "rpm1",
                "Motor 1 - RPM (Sesión Completa)",
                "rpm",
                "RPM Sensor 1",
                "Tiempo (s)",
            ),
            (
                "power1",
                "Motor 1 - Potencia (Sesión Completa)",
                "power",
                "Potencia Sensor 1 (W)",
                "Tiempo (s)",
            ),
        ]

        self._setup_ui()
        self.apply_theme(self._theme)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # Top action bar
        action_bar = QHBoxLayout()

        self.btn_load_csv = QPushButton("Cargar Archivo CSV")
        self.btn_load_csv.setObjectName("btn_primary")
        self.btn_load_csv.clicked.connect(self.select_and_load_csv)

        self.btn_reset_view = QPushButton("Restablecer Vista")
        self.btn_reset_view.setEnabled(False)
        self.btn_reset_view.clicked.connect(self.reset_view)

        self.label_file = QLabel("Archivo: Ninguno cargado")

        action_bar.addWidget(self.btn_load_csv)
        action_bar.addWidget(self.btn_reset_view)
        action_bar.addSpacing(12)
        action_bar.addWidget(self.label_file, stretch=1)
        layout.addLayout(action_bar)

        # Session summary metrics strip
        stats_frame = QFrame()
        stats_frame.setObjectName("stats_frame")
        stats_layout = QHBoxLayout(stats_frame)
        stats_layout.setContentsMargins(10, 6, 10, 6)

        self.label_duration = QLabel("Duración: -- s")
        self.label_samples = QLabel("Muestras: 0")
        self.label_max_rpm = QLabel("RPM Máx: --")
        self.label_max_power = QLabel("Potencia Máx: -- W")
        self.label_avg_power = QLabel("Potencia Prom: -- W")
        self.label_params = QLabel("Banco: --")

        for label in (
            self.label_duration,
            self.label_samples,
            self.label_max_rpm,
            self.label_max_power,
            self.label_avg_power,
            self.label_params,
        ):
            stats_layout.addWidget(label)
        stats_layout.addStretch()
        layout.addWidget(stats_frame)

        # Static full-session PyQtGraph canvas
        p = get_palette(self._theme)
        pg.setConfigOption("background", p["plot_bg"])
        pg.setConfigOption("foreground", p["plot_fg"])

        self.graphics_widget = pg.GraphicsLayoutWidget()
        layout.addWidget(self.graphics_widget, stretch=1)

        for row, (key, title, color_key, y_label, x_label) in enumerate(
            self._plot_configs
        ):
            plot = self.graphics_widget.addPlot(row=row, col=0, title=title)
            plot.setLabel("left", y_label)
            plot.setLabel("bottom", x_label)
            plot.showGrid(x=True, y=True, alpha=0.3)
            plot.setMouseEnabled(x=True, y=True)
            pen = pg.mkPen(color=p[color_key], width=2)
            self.plots[key] = plot
            self.curves[key] = plot.plot([], [], pen=pen)

        # Link X axes so zooming and panning stay synchronized across both plots
        self.plots["power1"].setXLink(self.plots["rpm1"])

    def apply_theme(self, theme: str):
        """Update labels and static PyQtGraph canvases for the active theme."""
        self._theme = theme
        p = get_palette(theme)
        file_color = p["success"] if self._current_data else p["text_muted"]
        self.label_file.setStyleSheet(f"color: {file_color}; font-weight: bold;")
        self.label_max_rpm.setStyleSheet(f"color: {p['rpm']}; font-weight: bold;")
        self.label_max_power.setStyleSheet(f"color: {p['power']}; font-weight: bold;")
        apply_pyqtgraph_theme(
            self.graphics_widget, self.plots, self.curves, self._plot_configs, theme
        )

    def select_and_load_csv(self):
        """Prompt the user to pick a CSV file, defaulting to the export folder."""
        initial_folder = ""
        if callable(self._folder_provider):
            initial_folder = self._folder_provider() or ""

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar archivo CSV de sesión",
            initial_folder,
            "Archivos CSV (*.csv);;Todos los archivos (*)",
        )
        if path:
            self.load_file(path)

    def load_file(self, path: str):
        """Load the selected CSV file, plot the full session, and update summary metrics."""
        try:
            data = DataExporter.load_csv(path)
        except Exception as exc:
            QMessageBox.warning(
                self,
                "Error al cargar CSV",
                f"No se pudo leer el archivo seleccionado:\n{exc}",
            )
            return

        self._current_data = data
        elapsed = data["elapsed_s"]
        rpms = data["rpm1"]
        powers = data["power1"]

        self.curves["rpm1"].setData(elapsed, rpms)
        self.curves["power1"].setData(elapsed, powers)
        self.btn_reset_view.setEnabled(True)
        self.reset_view()

        file_path = Path(data["path"])
        self.label_file.setText(f"Archivo: {file_path.name}")
        self.label_file.setToolTip(str(file_path))
        p = get_palette(self._theme)
        self.label_file.setStyleSheet(f"color: {p['success']}; font-weight: bold;")

        duration = elapsed[-1] - elapsed[0] if len(elapsed) > 1 else elapsed[-1]
        max_rpm = max(rpms)
        max_power = max(powers)
        avg_power = sum(powers) / len(powers)

        self.label_duration.setText(f"Duración: {duration:.2f} s")
        self.label_samples.setText(f"Muestras: {len(elapsed)}")
        self.label_max_rpm.setText(f"RPM Máx: {max_rpm:.1f}")
        self.label_max_power.setText(f"Potencia Máx: {max_power:.2f} W")
        self.label_avg_power.setText(f"Potencia Prom: {avg_power:.2f} W")

        if data["mass_kg"] is not None and data["diameter_cm"] is not None:
            self.label_params.setText(
                f"Banco: {data['mass_kg']:.2f} kg / {data['diameter_cm']:.2f} cm"
            )
        else:
            self.label_params.setText("Banco: --")

    def reset_view(self):
        """Reset both plots to display the full session from start to finish."""
        for plot in self.plots.values():
            plot.enableAutoRange(enable=True)
            plot.autoRange()
