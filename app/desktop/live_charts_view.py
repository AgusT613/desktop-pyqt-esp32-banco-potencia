from collections import deque
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel
from PyQt6.QtCore import pyqtSlot, QTimer
import pyqtgraph as pg
from desktop.theme import (
    DEFAULT_THEME,
    apply_pyqtgraph_theme,
    get_palette,
)


class LiveChartsView(QWidget):
    """Real-time PyQtGraph view for live motor RPM and power curves."""

    def __init__(
        self, max_pts: int = 100, theme: str = DEFAULT_THEME, parent=None
    ):
        super().__init__(parent)
        self.max_pts = max_pts
        self._theme = theme
        self.x_axis = list(range(self.max_pts))

        # Fixed-length ring buffers for each telemetry variable
        self.series = {
            "rpm1": deque([0.0] * self.max_pts, maxlen=self.max_pts),
            "power1": deque([0.0] * self.max_pts, maxlen=self.max_pts),
        }

        self.curves = {}
        self.plots = {}
        self._plot_configs = [
            ("rpm1", "Motor 1 - RPM", "rpm", "RPM Sensor 1", "Tiempo (muestras)"),
            (
                "power1",
                "Motor 1 - Potencia",
                "power",
                "Potencia Sensor 1 (W)",
                "Tiempo (muestras)",
            ),
        ]
        self._setup_ui()
        self.apply_theme(self._theme)

        # Decoupled render timer (~30 FPS / 33 ms)
        self.render_timer = QTimer(self)
        self.render_timer.setInterval(33)
        self.render_timer.timeout.connect(self.render_charts)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Real-time numeric readout strip
        values_layout = QHBoxLayout()
        self.label_rpm = QLabel("Velocidad: 0.0 RPM")
        self.label_power = QLabel("Potencia: 0.00 W")

        values_layout.addWidget(self.label_rpm)
        values_layout.addWidget(self.label_power)
        values_layout.addStretch()
        layout.addLayout(values_layout)

        # PyQtGraph appearance setup
        p = get_palette(self._theme)
        pg.setConfigOption("background", p["plot_bg"])
        pg.setConfigOption("foreground", p["plot_fg"])
        pg.setConfigOptions(antialias=True)

        self.graphics_widget = pg.GraphicsLayoutWidget()
        layout.addWidget(self.graphics_widget)

        for row, (key, title, color_key, y_label, x_label) in enumerate(
            self._plot_configs
        ):
            plot = self.graphics_widget.addPlot(row=row, col=0, title=title)
            plot.setLabel("left", y_label)
            plot.setLabel("bottom", x_label)
            plot.setXRange(0, self.max_pts - 1)
            plot.enableAutoRange(axis=pg.ViewBox.YAxis, enable=True)
            plot.showGrid(x=True, y=True, alpha=0.3)

            pen = pg.mkPen(color=p[color_key], width=2)
            self.plots[key] = plot
            self.curves[key] = plot.plot(
                self.x_axis, list(self.series[key]), pen=pen
            )

    def apply_theme(self, theme: str):
        """Update live readout labels and PyQtGraph canvases for the active theme."""
        self._theme = theme
        p = get_palette(theme)
        self.label_rpm.setStyleSheet(
            f"color: {p['rpm']}; font-size: 16px; font-weight: bold; padding: 5px;"
        )
        self.label_power.setStyleSheet(
            f"color: {p['power']}; font-size: 16px; font-weight: bold; padding: 5px;"
        )
        apply_pyqtgraph_theme(
            self.graphics_widget, self.plots, self.curves, self._plot_configs, theme
        )

    @pyqtSlot(dict)
    def update_data(self, payload: dict):
        """Append incoming telemetry values to memory buffers without synchronous redraw."""
        for key in ("rpm1", "power1"):
            if key in payload:
                value = float(payload[key])
                self.series[key].append(value)
                if key == "rpm1":
                    self.label_rpm.setText(f"Velocidad: {value:.1f} RPM")
                elif key == "power1":
                    self.label_power.setText(f"Potencia: {value:.2f} W")

    def start_rendering(self):
        """Start periodic real-time chart updates."""
        if not self.render_timer.isActive():
            self.render_timer.start()

    def stop_rendering(self):
        """Stop periodic updates while keeping the last rendered frame visible."""
        if self.render_timer.isActive():
            self.render_timer.stop()
        self.render_charts()

    def reset_data(self):
        """Clear in-memory buffers, restore plot ranges, and reset labels to zero."""
        for key in self.series:
            self.series[key].clear()
            self.series[key].extend([0.0] * self.max_pts)
        for plot in self.plots.values():
            plot.setXRange(0, self.max_pts - 1)
            plot.enableAutoRange(axis=pg.ViewBox.YAxis, enable=True)
        self.label_rpm.setText("Velocidad: 0.0 RPM")
        self.label_power.setText("Potencia: 0.00 W")
        self.render_charts()

    def render_charts(self):
        """Push updated buffers to the PyQtGraph curves."""
        for key, curve in self.curves.items():
            curve.setData(self.x_axis, list(self.series[key]))
