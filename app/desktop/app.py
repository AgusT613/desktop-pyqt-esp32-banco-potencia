from collections import deque
from PyQt6.QtWidgets import QMainWindow, QWidget, QVBoxLayout
from PyQt6.QtCore import QTimer, pyqtSlot
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from desktop import monitor_serial


class DashboardApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Dashboard ESP32 - PyQt6")
        self.resize(1000, 700)

        # Modelos de datos encapsulados en deques
        self.puntos_maximos = 50
        self.eje_x = list(range(self.puntos_maximos))
        self.datos = {
            "temperatura": deque([0] * self.puntos_maximos, maxlen=self.puntos_maximos),
            "humedad": deque([0] * self.puntos_maximos, maxlen=self.puntos_maximos),
            "presion": deque([0] * self.puntos_maximos, maxlen=self.puntos_maximos),
            "luz": deque([0] * self.puntos_maximos, maxlen=self.puntos_maximos),
        }

        # Estado del blitting
        self.fondo_estatico = None
        self.redimensionando = False

        self._configurar_ui()
        self._iniciar_servicios()

    def _configurar_ui(self):
        # En Qt, los QMainWindow necesitan un widget central
        widget_central = QWidget()
        self.setCentralWidget(widget_central)
        layout = QVBoxLayout(widget_central)

        # Configuración de Matplotlib
        self.fig = Figure(figsize=(10, 7), dpi=100)
        self.fig.patch.set_facecolor("#2b2b2b")
        self.fig.subplots_adjust(hspace=0.4, wspace=0.3)

        self.graficas = {}
        configuraciones = [
            ("temperatura", 221, "Temperatura (°C)", "#e63946", (0, 50)),
            ("humedad", 222, "Humedad (%)", "#457b9d", (0, 100)),
            ("presion", 223, "Presión (hPa)", "#2a9d8f", (900, 1100)),
            ("luz", 224, "Luminosidad (lux)", "#f4a261", (0, 1023)),
        ]

        for clave, posicion, titulo, color, limites_y in configuraciones:
            ax = self.fig.add_subplot(posicion)
            ax.set_facecolor("#2b2b2b")
            ax.set_title(titulo, color="white")
            ax.set_ylim(limites_y)
            ax.tick_params(colors="white")
            for spine in ax.spines.values():
                spine.set_color("white")

            (linea,) = ax.plot(
                self.eje_x,
                list(self.datos[clave]),
                color=color,
                linewidth=2,
                animated=True,
            )
            self.graficas[clave] = {"ax": ax, "linea": linea}

        self.canvas = FigureCanvas(self.fig)
        layout.addWidget(self.canvas)

    def _iniciar_servicios(self):
        # 1. Hilo de lectura Serial
        self.worker = monitor_serial.MonitorSerial(puerto="COM3", baudrate=115200)
        # Conectamos la señal (emisor) con nuestro método (slot)
        self.worker.datos_recibidos.connect(self.actualizar_modelos)
        self.worker.start()

        # 2. Timer de UI para el blitting (10 FPS)
        self.timer_render = QTimer()
        self.timer_render.timeout.connect(self.renderizar_graficos)

        # Esperamos un instante a que Qt dibuje la ventana antes de capturar el fondo
        QTimer.singleShot(100, self._inicializar_blitting)

    def _inicializar_blitting(self):
        self.canvas.draw()
        self.fondo_estatico = self.canvas.copy_from_bbox(self.fig.bbox)
        self.timer_render.start(100)  # Inicia el loop de renderizado

    @pyqtSlot(dict)
    def actualizar_modelos(self, datos_json: dict):
        """Este 'Slot' atrapa el JSON y actualiza las colas de datos en memoria."""
        if "temp" in datos_json:
            self.datos["temperatura"].append(datos_json["temp"])
        if "hum" in datos_json:
            self.datos["humedad"].append(datos_json["hum"])
        if "presion" in datos_json:
            self.datos["presion"].append(datos_json["presion"])
        if "luz" in datos_json:
            self.datos["luz"].append(datos_json["luz"])

    def renderizar_graficos(self):
        """Bucle de renderizado asíncrono utilizando Blitting."""
        if self.redimensionando or self.fondo_estatico is None:
            return

        self.canvas.restore_region(self.fondo_estatico)

        for clave, componentes in self.graficas.items():
            linea = componentes["linea"]
            ax = componentes["ax"]

            linea.set_ydata(list(self.datos[clave]))
            ax.draw_artist(linea)

        self.canvas.blit(self.fig.bbox)

    # ==========================================
    # MANEJO NATIVO DE EVENTOS DE VENTANA
    # ==========================================
    def resizeEvent(self, event):
        """Sobrescribimos el evento nativo de Qt para el redimensionamiento (Debouncing)."""
        super().resizeEvent(event)
        self.redimensionando = True

        # Reiniciamos un temporizador single-shot. Si el usuario sigue moviendo,
        # se vuelve a reiniciar y nunca llega a 0.
        if hasattr(self, "timer_resize"):
            self.timer_resize.stop()

        self.timer_resize = QTimer()
        self.timer_resize.setSingleShot(True)
        self.timer_resize.timeout.connect(self._finalizar_redimension)
        self.timer_resize.start(200)

    def _finalizar_redimension(self):
        self.canvas.draw_idle()
        self.fondo_estatico = self.canvas.copy_from_bbox(self.fig.bbox)
        self.redimensionando = False

    def closeEvent(self, event):
        """Atrapa de forma limpia el cierre de la ventana ('X')."""
        print("Cerrando aplicación y deteniendo el hilo de hardware...")
        self.timer_render.stop()
        self.worker.detener()
        event.accept()
