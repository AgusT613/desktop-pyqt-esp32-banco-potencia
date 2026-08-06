from collections import deque
from PyQt6.QtWidgets import QWidget, QVBoxLayout
from PyQt6.QtCore import pyqtSlot
import pyqtgraph as pg


class VistaGraficosBanco(QWidget):
    def __init__(self, max_pts: int = 100, parent=None):
        super().__init__(parent)
        self.max_pts = max_pts
        self.eje_x = list(range(self.max_pts))

        # Colas thread-safe para almacenar el historial de cada variable
        self.datos = {
            "rpm1": deque([0] * self.max_pts, maxlen=self.max_pts),
            "pot1": deque([0] * self.max_pts, maxlen=self.max_pts),
            "rpm2": deque([0] * self.max_pts, maxlen=self.max_pts),
            "pot2": deque([0] * self.max_pts, maxlen=self.max_pts),
        }

        self.curvas = {}
        self._configurar_ui()

    def _configurar_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # Configuración de apariencia de PyQtGraph
        pg.setConfigOption("background", "#1e1e1e")
        pg.setConfigOption("foreground", "#d4d4d4")
        pg.setConfigOptions(antialias=True)

        self.vista_graficos = pg.GraphicsLayoutWidget()
        layout.addWidget(self.vista_graficos)

        config_graficos = [
            # ("rpm1", "Motor 1 - RPM", "#3498db", (0, 10000), "x", "y"),
            (
                "rpm2",
                "Motor 2 - RPM",
                "#9b59b6",
                (0, 10000),
                "Tiempo (x)",
                "RPM Sensor 2 (y)",
            ),
            # ("pot1", "Motor 1 - Potencia", "#e74c3c", (0, 50)),
            (
                "pot2",
                "Motor 2 - Potencia",
                "#f1c40f",
                (0, 50),
                "Tiempo (x)",
                "Potencia Sensor 2 (x)",
            ),
        ]

        for i, (clave, titulo, color, limites_y, label_x, label_y) in enumerate(
            config_graficos
        ):
            layout = self.vista_graficos.addLayout()

            layout.addLabel(label_y, angle=-90)
            plot = layout.addPlot(title=titulo)
            plot.setYRange(*limites_y)
            plot.setXRange(0, self.max_pts - 1)
            plot.showGrid(x=True, y=True, alpha=0.3)
            layout.nextRow()
            layout.addLabel(label_x, colspan=2)

            self.vista_graficos.addItem(layout)

            pen = pg.mkPen(color=color, width=2)
            self.curvas[clave] = plot.plot(self.eje_x, list(self.datos[clave]), pen=pen)

            # Salto de línea para crear la grilla de gráficos
            if i == 1:
                self.vista_graficos.nextRow()

    @pyqtSlot(dict)
    def actualizar_datos(self, datos_json: dict):
        """Atrapa el JSON entrante y actualiza las colas en memoria."""
        for clave in ["rpm1", "rpm2", "pot1", "pot2"]:
            if clave in datos_json:
                self.datos[clave].append(datos_json[clave])

        self.renderizar_graficos()

    def renderizar_graficos(self):
        """Le pasa los datos actualizados al motor OpenGL de PyQtGraph."""
        for clave, curva in self.curvas.items():
            curva.setData(self.eje_x, list(self.datos[clave]))
