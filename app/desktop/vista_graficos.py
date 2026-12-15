from collections import deque
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel
from PyQt6.QtCore import pyqtSlot, QTimer
import pyqtgraph as pg


class VistaGraficosBanco(QWidget):
    def __init__(self, max_pts: int = 100, parent=None):
        super().__init__(parent)
        self.max_pts = max_pts
        self.eje_x = list(range(self.max_pts))

        # Colas thread-safe para almacenar el historial de cada variable
        self.datos = {
            "rpm1": deque([0.0] * self.max_pts, maxlen=self.max_pts),
            "pot1": deque([0.0] * self.max_pts, maxlen=self.max_pts),
        }

        self.curvas = {}
        self.plots = {}
        self._configurar_ui()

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
        self.label_rpm.setStyleSheet("color: #3498db; font-size: 16px; font-weight: bold; padding: 5px;")
        self.label_pot = QLabel("Potencia: 0.00 W")
        self.label_pot.setStyleSheet("color: #e74c3c; font-size: 16px; font-weight: bold; padding: 5px;")
        
        layout_valores.addWidget(self.label_rpm)
        layout_valores.addWidget(self.label_pot)
        layout_valores.addStretch()
        layout.addLayout(layout_valores)

        # Configuración de apariencia de PyQtGraph
        pg.setConfigOption("background", "#1e1e1e")
        pg.setConfigOption("foreground", "#d4d4d4")
        pg.setConfigOptions(antialias=True)

        self.vista_graficos = pg.GraphicsLayoutWidget()
        layout.addWidget(self.vista_graficos)

        # Definición de gráficos para ambos sensores (Motor 1 y Motor 2)
        # (clave, titulo, color, fila, col, label_y)
        config_graficos = [
            ("rpm1", "Motor 1 - RPM", "#3498db", 0, 0, "RPM Sensor 1"),
            ("pot1", "Motor 1 - Potencia", "#e74c3c", 1, 0, "Potencia Sensor 1 (W)"),
        ]

        for clave, titulo, color, fila, col, label_y in config_graficos:
            plot = self.vista_graficos.addPlot(row=fila, col=col, title=titulo)
            plot.setLabel("left", label_y)
            plot.setLabel("bottom", "Tiempo (muestras)")
            plot.setXRange(0, self.max_pts - 1)
            plot.enableAutoRange(axis=pg.ViewBox.YAxis, enable=True)
            plot.showGrid(x=True, y=True, alpha=0.3)

            pen = pg.mkPen(color=color, width=2)
            self.plots[clave] = plot
            self.curvas[clave] = plot.plot(self.eje_x, list(self.datos[clave]), pen=pen)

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
