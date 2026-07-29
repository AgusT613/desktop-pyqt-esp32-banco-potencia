from collections import deque
from PyQt6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGroupBox,
    QLabel,
    QFormLayout,
    QLineEdit,
    QPushButton,
    QMessageBox,
    QDoubleSpinBox,
)
from PyQt6.QtGui import QDoubleValidator
from PyQt6.QtCore import pyqtSlot, QLocale
import pyqtgraph as pg
from desktop import monitor_serial


class DashboardApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Dashboard - Banco de Potencia")

        # Buffer de datos para el gráfico (últimos 100 puntos)
        self.max_pts = 100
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
        self._iniciar_servicios()

    def _configurar_ui(self):
        widget_central = QWidget()
        self.setCentralWidget(widget_central)
        layout_principal = QVBoxLayout(widget_central)

        # --- A. PANEL DE CONTROL (Envío de datos) ---
        panel_control = QHBoxLayout()

        panel_control.addWidget(
            QLabel("Masa (kg):", styleSheet="color: white; font-weight: bold;")
        )
        self.input_masa = QDoubleSpinBox()
        self.input_masa.setRange(0.1, 500.0)
        self.input_masa.setValue(20.0)
        panel_control.addWidget(self.input_masa)

        panel_control.addSpacing(20)

        panel_control.addWidget(
            QLabel("Diámetro (m):", styleSheet="color: white; font-weight: bold;")
        )
        self.input_diametro = QDoubleSpinBox()
        self.input_diametro.setRange(0.01, 5.0)
        self.input_diametro.setSingleStep(0.05)
        self.input_diametro.setValue(0.4)
        panel_control.addWidget(self.input_diametro)

        panel_control.addSpacing(20)

        btn_actualizar = QPushButton("Actualizar Parámetros ESP32")
        btn_actualizar.setStyleSheet(
            "background-color: #2980b9; color: white; padding: 5px;"
        )
        btn_actualizar.clicked.connect(self.enviar_parametros)
        panel_control.addWidget(btn_actualizar)

        panel_control.addStretch()  # Empuja todo hacia la izquierda
        layout_principal.addLayout(panel_control)

        # --- B. PANEL DE GRÁFICOS (PyQtGraph) ---
        pg.setConfigOption("background", "#1e1e1e")
        pg.setConfigOption("foreground", "#d4d4d4")
        pg.setConfigOptions(antialias=True)

        self.vista_graficos = pg.GraphicsLayoutWidget()
        layout_principal.addWidget(self.vista_graficos)

        config_graficos = [
            # ("rpm1", "Motor 1 - RPM", "#3498db", (0, 10000)),
            ("rpm2", "Motor 2 - RPM", "#9b59b6", (0, 10000)),
            # ("pot1", "Motor 1 - Potencia", "#e74c3c", (0, 50)),
            ("pot2", "Motor 2 - Potencia", "#f1c40f", (0, 50)),
        ]

        for i, (clave, titulo, color, limites_y) in enumerate(config_graficos):
            plot = self.vista_graficos.addPlot(title=titulo)
            plot.setYRange(*limites_y)
            plot.setXRange(0, self.max_pts - 1)

            plot.showGrid(x=True, y=True, alpha=0.3)

            pen = pg.mkPen(color=color, width=2)
            self.curvas[clave] = plot.plot(self.eje_x, list(self.datos[clave]), pen=pen)

            # Salto de línea para crear la grilla 2x2
            if i == 1:
                self.vista_graficos.nextRow()

        # Estilo general para la ventana oscura
        self.setStyleSheet("QMainWindow { background-color: #1e1e1e; }")

    def _iniciar_servicios(self):
        # Asegurate de que el puerto COM coincida con el de tu ESP32
        self.worker = monitor_serial.MonitorSerial(puerto="COM3", baudrate=115200)
        self.worker.datos_recibidos.connect(self.actualizar_modelos)
        self.worker.start()

    # ==========================================
    # 3. CONTROLADORES (Eventos y Lógica)
    # ==========================================
    def enviar_parametros(self):
        """Captura los datos de los SpinBox y los envía al ESP32 por serial."""
        comando = {
            "cmd": "set_params",
            "masa": self.input_masa.value(),
            "diametro": self.input_diametro.value(),
        }
        self.worker.enviar_comando(comando)
        print(f"Parámetros enviados al banco: {comando}")

    @pyqtSlot(dict)
    def actualizar_modelos(self, datos_json: dict):
        """Atrapa el JSON entrante y actualiza las colas en memoria."""
        for clave in ["rpm1", "rpm2", "pot1", "pot2"]:
            if clave in datos_json:
                self.datos[clave].append(datos_json[clave])

        self.renderizar_graficos()

    def renderizar_graficos(self):
        """Le pasa los datos actualizados al motor OpenGL de PyQtGraph."""
        for clave, curva in self.curvas.items():
            curva.setData(self.eje_x, list(self.datos[clave]))

    def closeEvent(self, event):
        """Apaga los hilos de forma segura al presionar la 'X'."""
        print("Cerrando aplicación...")
        self.worker.detener()
        event.accept()


# TODO: Reutilizar esta clase en la aplicacion DashboardApp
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
