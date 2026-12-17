from collections import deque
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel
from PyQt6.QtCore import pyqtSlot, QTimer
import pyqtgraph as pg
from desktop.tema import (
    TEMA_POR_DEFECTO,
    aplicar_tema_pyqtgraph,
    obtener_paleta,
)


class VistaGraficosBanco(QWidget):
    def __init__(
        self, max_pts: int = 100, tema: str = TEMA_POR_DEFECTO, parent=None
    ):
        super().__init__(parent)
        self.max_pts = max_pts
        self._tema = tema
        self.eje_x = list(range(self.max_pts))

        # Colas thread-safe para almacenar el historial de cada variable
        self.datos = {
            "rpm1": deque([0.0] * self.max_pts, maxlen=self.max_pts),
            "pot1": deque([0.0] * self.max_pts, maxlen=self.max_pts),
        }

        self.curvas = {}
        self.plots = {}
        self._config_plots = [
            ("rpm1", "Motor 1 - RPM", "rpm", "RPM Sensor 1", "Tiempo (muestras)"),
            (
                "pot1",
                "Motor 1 - Potencia",
                "pot",
                "Potencia Sensor 1 (W)",
                "Tiempo (muestras)",
            ),
        ]
        self._configurar_ui()
        self.aplicar_tema(self._tema)

        # Temporizador desacoplado para actualizar los gráficos a ~30 FPS (33 ms)
        self.timer_render = QTimer(self)
        self.timer_render.setInterval(33)
        self.timer_render.timeout.connect(self.renderizar_graficos)

    def _configurar_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Contenedor para valores numéricos en tiempo real
        layout_valores = QHBoxLayout()
        self.label_rpm = QLabel("Velocidad: 0.0 RPM")
        self.label_pot = QLabel("Potencia: 0.00 W")

        layout_valores.addWidget(self.label_rpm)
        layout_valores.addWidget(self.label_pot)
        layout_valores.addStretch()
        layout.addLayout(layout_valores)

        # Configuración de apariencia de PyQtGraph
        p = obtener_paleta(self._tema)
        pg.setConfigOption("background", p["plot_bg"])
        pg.setConfigOption("foreground", p["plot_fg"])
        pg.setConfigOptions(antialias=True)

        self.vista_graficos = pg.GraphicsLayoutWidget()
        layout.addWidget(self.vista_graficos)

        for fila, (clave, titulo, color_key, label_y, label_x) in enumerate(
            self._config_plots
        ):
            plot = self.vista_graficos.addPlot(row=fila, col=0, title=titulo)
            plot.setLabel("left", label_y)
            plot.setLabel("bottom", label_x)
            plot.setXRange(0, self.max_pts - 1)
            plot.enableAutoRange(axis=pg.ViewBox.YAxis, enable=True)
            plot.showGrid(x=True, y=True, alpha=0.3)

            pen = pg.mkPen(color=p[color_key], width=2)
            self.plots[clave] = plot
            self.curvas[clave] = plot.plot(self.eje_x, list(self.datos[clave]), pen=pen)

    def aplicar_tema(self, tema: str):
        """Actualiza los colores de etiquetas y gráficos en tiempo real."""
        self._tema = tema
        p = obtener_paleta(tema)
        self.label_rpm.setStyleSheet(
            f"color: {p['rpm']}; font-size: 16px; font-weight: bold; padding: 5px;"
        )
        self.label_pot.setStyleSheet(
            f"color: {p['pot']}; font-size: 16px; font-weight: bold; padding: 5px;"
        )
        aplicar_tema_pyqtgraph(
            self.vista_graficos, self.plots, self.curvas, self._config_plots, tema
        )

    @pyqtSlot(dict)
    def actualizar_datos(self, datos_json: dict):
        """Atrapa el JSON entrante y actualiza las colas en memoria sin forzar redibujado síncrono."""
        for clave in ["rpm1", "pot1"]:
            if clave in datos_json:
                valor = float(datos_json[clave])
                self.datos[clave].append(valor)
                if clave == "rpm1":
                    self.label_rpm.setText(f"Velocidad: {valor:.1f} RPM")
                elif clave == "pot1":
                    self.label_pot.setText(f"Potencia: {valor:.2f} W")

    def iniciar_render(self):
        """Inicia el refresco periódico de gráficos en tiempo real."""
        if not self.timer_render.isActive():
            self.timer_render.start()

    def detener_render(self):
        """Detiene el refresco periódico dejando el último frame visible."""
        if self.timer_render.isActive():
            self.timer_render.stop()
        self.renderizar_graficos()

    def reiniciar_datos(self):
        """Limpia el historial en memoria y reinicia las curvas y etiquetas a cero."""
        for clave in self.datos:
            self.datos[clave].clear()
            self.datos[clave].extend([0.0] * self.max_pts)
        for plot in self.plots.values():
            plot.setXRange(0, self.max_pts - 1)
            plot.enableAutoRange(axis=pg.ViewBox.YAxis, enable=True)
        self.label_rpm.setText("Velocidad: 0.0 RPM")
        self.label_pot.setText("Potencia: 0.00 W")
        self.renderizar_graficos()

    def renderizar_graficos(self):
        """Le pasa los datos actualizados al motor OpenGL de PyQtGraph."""
        for clave, curva in self.curvas.items():
            curva.setData(self.eje_x, list(self.datos[clave]))
