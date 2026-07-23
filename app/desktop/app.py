from collections import deque
from PyQt6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QGroupBox,
    QFormLayout,
    QLineEdit,
    QPushButton,
    QMessageBox,
)
from PyQt6.QtGui import QDoubleValidator
from PyQt6.QtCore import QTimer, pyqtSlot, QLocale
import pyqtgraph as pg
from desktop import monitor_serial


class DashboardApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Dashboard - Banco de Potencia")

        # Modelos de datos
        self.puntos_maximos = 50
        self.eje_x = list(range(self.puntos_maximos))
        self.datos = {
            "POT-S1-RPM-S2": deque(
                [0] * self.puntos_maximos, maxlen=self.puntos_maximos
            ),
            "POT-S1-RPM-S1": deque(
                [0] * self.puntos_maximos, maxlen=self.puntos_maximos
            ),
            "POT-S1-TIEMPO": deque(
                [0] * self.puntos_maximos, maxlen=self.puntos_maximos
            ),
        }

        # Diccionario para almacenar las "curvas" (las líneas dibujadas)
        self.curvas = {}

        self._configurar_ui()
        self._iniciar_servicios()

    def _configurar_ui(self):
        widget_central = QWidget()
        self.setCentralWidget(widget_central)
        layout = QVBoxLayout(widget_central)

        # Apartado de configuracion del banco de potencia
        self.parametros = FormParametrosBancoPotencia("Parametros")
        layout.addWidget(self.parametros)

        # Opciones globales de PyQtGraph
        pg.setConfigOption("background", "#2b2b2b")
        pg.setConfigOption("foreground", "w")
        pg.setConfigOptions(antialias=True)  # Líneas suaves

        self.vista_graficos = pg.GraphicsLayoutWidget()
        layout.addWidget(self.vista_graficos)

        # Configuración de los 4 subplots
        configuraciones = [
            (
                "POT-S1-RPM-S2",
                "Potencia de S1 en funcion de RPM S2",
                "#e63946",
                (0, 50),
            ),
            (
                "POT-S1-RPM-S1",
                "Potencia de S1 en funcion de RPM S1",
                "#457b9d",
                (0, 100),
            ),
            (
                "POT-S1-TIEMPO",
                "Potencia de S1 en funcion del tiempo",
                "#2a9d8f",
                (900, 1100),
            ),
        ]

        for i, (clave, titulo, color, limites_y) in enumerate(configuraciones):
            # Agregamos un gráfico a la grilla
            plot = self.vista_graficos.addPlot(title=titulo)
            plot.setYRange(*limites_y)
            plot.showGrid(x=True, y=True, alpha=0.3)

            # Dibujamos la curva inicial y guardamos su referencia
            pen = pg.mkPen(color=color, width=2)
            self.curvas[clave] = plot.plot(self.eje_x, list(self.datos[clave]), pen=pen)

            # Cada 2 gráficos, saltamos a la siguiente fila de la grilla
            if i % 2 == 1:
                self.vista_graficos.nextRow()

    def _iniciar_servicios(self):
        # 1. Iniciamos el hilo secundario
        self.worker = monitor_serial.MonitorSerial(puerto="COM3", baudrate=115200)
        self.worker.datos_recibidos.connect(self.actualizar_modelos)
        self.worker.start()

        # 2. Timer de actualización a altísima velocidad (ej: 50ms -> 20 FPS)
        self.timer_render = QTimer()
        self.timer_render.timeout.connect(self.renderizar_graficos)
        self.timer_render.start(50)

    @pyqtSlot(dict)
    def actualizar_modelos(self, datos_json: dict):
        if "temp" in datos_json:
            self.datos["temperatura"].append(datos_json["temp"])
        if "hum" in datos_json:
            self.datos["humedad"].append(datos_json["hum"])
        if "presion" in datos_json:
            self.datos["presion"].append(datos_json["presion"])
        if "luz" in datos_json:
            self.datos["luz"].append(datos_json["luz"])

    def renderizar_graficos(self):
        # En PyQtGraph, actualizar un gráfico es tan simple como pasarle los nuevos datos.
        # El motor OpenGL se encarga de todo el redibujado instantáneo.
        for clave, curva in self.curvas.items():
            curva.setData(self.eje_x, list(self.datos[clave]))

    def closeEvent(self, event):
        print("Cerrando aplicación...")
        self.timer_render.stop()
        self.worker.detener()
        event.accept()


class FormParametrosBancoPotencia(QGroupBox):
    def __init__(self, title):
        super().__init__(title)

        self.parametros = {"peso": 0, "diametro": 0}

        # Widgets principales del formulario
        self.peso_volante_kg = QLineEdit()
        self.diametro_volante_cm = QLineEdit()
        self.setear_params = QPushButton("Setear Parametros")

        # Comportamientos
        self.peso_volante_kg.textChanged.connect(self.validar_formulario)
        self.diametro_volante_cm.textChanged.connect(self.validar_formulario)
        self.setear_params.clicked.connect(self.enviar_formulario)

        # Configuracion de widgets
        self._configurar_validadores()

        # Layout del formulario
        self._configurar_layout()

    def obtener_peso_volante_kg(self):
        return self.parametros["peso"]

    def obtener_diametro_volante_cm(self):
        return self.parametros["diametro"]

    def validar_formulario(self):
        peso_valido = self.peso_volante_kg.hasAcceptableInput()
        diametro_valido = self.diametro_volante_cm.hasAcceptableInput()
        formulario_valido = peso_valido and diametro_valido
        self.setear_params.setEnabled(formulario_valido)

    def enviar_formulario(self):
        peso = self.peso_volante_kg.text()
        diametro = self.diametro_volante_cm.text()

        locale_peso = self.peso_volante_kg.validator().locale()
        locale_diametro = self.diametro_volante_cm.validator().locale()

        valor_peso, ok_peso = locale_peso.toDouble(peso)
        valor_diametro, ok_diametro = locale_diametro.toDouble(diametro)

        if not ok_peso:
            QMessageBox.warning(
                self, "Error", "El valor de peso ingresado no es válido."
            )
            return

        if not ok_diametro:
            QMessageBox.warning(
                self, "Error", "El valor del diametro ingresado no es válido."
            )
            return

        self.parametros["peso"] = valor_peso
        self.parametros["diametro"] = valor_diametro
        QMessageBox.information(
            self, "Éxito", f"Valor ingresado: {valor_peso}kg y {valor_diametro}cm"
        )

    def _configurar_validadores(self):
        validacion_peso_volante = QDoubleValidator(0.0, 10000.0, 4)
        validacion_peso_volante.setLocale(QLocale(QLocale.Language.Spanish))
        self.peso_volante_kg.setValidator(validacion_peso_volante)

        validacion_diametro_volante = QDoubleValidator(0.0, 1000, 4)
        validacion_diametro_volante.setLocale(QLocale(QLocale.Language.Spanish))
        self.diametro_volante_cm.setValidator(validacion_diametro_volante)

        self.setear_params.setEnabled(False)

    def _configurar_layout(self):
        parametros_layout = QFormLayout()
        parametros_layout.addRow("Peso volante (kg):", self.peso_volante_kg)
        parametros_layout.addRow("Diametro volante (cm):", self.diametro_volante_cm)
        parametros_layout.addRow(self.setear_params)
        self.setLayout(parametros_layout)
