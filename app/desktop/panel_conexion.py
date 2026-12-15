from PyQt6.QtWidgets import (
    QGroupBox,
    QFormLayout,
    QHBoxLayout,
    QComboBox,
    QPushButton,
    QLabel,
)
from PyQt6.QtCore import pyqtSignal
from desktop.monitor_serial import MonitorSerial


BAUDRATES_ESTANDAR = [
    9600,
    19200,
    38400,
    57600,
    115200,
    230400,
    460800,
    921600,
]


class PanelConexionSerial(QGroupBox):
    conexion_solicitada = pyqtSignal(str, int)

    def __init__(self, title: str = "Conexión Serial", parent=None):
        super().__init__(title, parent)
        self._configurar_ui()
        self.refrescar_puertos()

    def _configurar_ui(self):
        self.combo_puerto = QComboBox()
        self.combo_puerto.setMinimumWidth(200)

        self.btn_refrescar = QPushButton("Refrescar")
        self.btn_refrescar.clicked.connect(self.refrescar_puertos)

        self.combo_baudrate = QComboBox()
        for baud in BAUDRATES_ESTANDAR:
            self.combo_baudrate.addItem(str(baud), baud)
        indice_default = self.combo_baudrate.findData(115200)
        if indice_default >= 0:
            self.combo_baudrate.setCurrentIndex(indice_default)

        self.btn_aplicar = QPushButton("Aplicar Conexión")
        self.btn_aplicar.setObjectName("btn_primario")
        self.btn_aplicar.clicked.connect(self._solicitar_conexion)

        self.label_estado = QLabel("Estado: Desconectado")
        self.label_estado.setStyleSheet("color: #aaaaaa; font-weight: normal;")

        self._configurar_layout()
        self._aplicar_estilos()

    def _configurar_layout(self):
        layout = QFormLayout()

        fila_puerto = QHBoxLayout()
        fila_puerto.addWidget(self.combo_puerto, stretch=1)
        fila_puerto.addWidget(self.btn_refrescar)

        layout.addRow("Puerto:", fila_puerto)
        layout.addRow("Baudrate:", self.combo_baudrate)
        layout.addRow(self.btn_aplicar)
        layout.addRow(self.label_estado)

        self.setLayout(layout)

    def _aplicar_estilos(self):
        self.setStyleSheet("""
            QGroupBox {
                color: #ffffff;
                font-weight: bold;
                border: 1px solid #444444;
                border-radius: 6px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
            QLabel {
                color: #d4d4d4;
            }
            QComboBox {
                background-color: #2d2d2d;
                color: #ffffff;
                border: 1px solid #555555;
                border-radius: 4px;
                padding: 4px;
            }
            QComboBox QAbstractItemView {
                background-color: #2d2d2d;
                color: #ffffff;
                selection-background-color: #2980b9;
            }
            QPushButton {
                background-color: #3a3a3a;
                color: #ffffff;
                border: 1px solid #555555;
                border-radius: 4px;
                padding: 6px 10px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #4a4a4a;
            }
            QPushButton:disabled {
                background-color: #252525;
                color: #777777;
            }
            QPushButton#btn_primario {
                background-color: #2980b9;
                border: none;
            }
            QPushButton#btn_primario:hover {
                background-color: #3498db;
            }
            QPushButton#btn_primario:disabled {
                background-color: #2c3e50;
                color: #7f8c8d;
            }
        """)

    def refrescar_puertos(self):
        """Recarga los puertos seriales disponibles preservando la selección actual si existe."""
        puerto_previo = self.obtener_puerto()
        self.combo_puerto.clear()

        puertos = MonitorSerial.obtener_info_puertos()
        if not puertos:
            self.combo_puerto.addItem("Sin puertos disponibles", "")
            self.btn_aplicar.setEnabled(False)
            return

        for nombre, descripcion in puertos:
            etiqueta = f"{nombre} - {descripcion}" if descripcion else nombre
            self.combo_puerto.addItem(etiqueta, nombre)

        if puerto_previo:
            idx = self.combo_puerto.findData(puerto_previo)
            if idx >= 0:
                self.combo_puerto.setCurrentIndex(idx)

        self.btn_aplicar.setEnabled(True)

    def obtener_puerto(self) -> str:
        """Devuelve el nombre del puerto serial seleccionado (ej: COM3 o /dev/ttyUSB0)."""
        dato = self.combo_puerto.currentData()
        return dato if isinstance(dato, str) else ""

    def obtener_baudrate(self) -> int:
        """Devuelve el baudrate seleccionado."""
        dato = self.combo_baudrate.currentData()
        return int(dato) if dato is not None else 115200

    def set_configuracion_habilitada(self, habilitada: bool):
        """Habilita o bloquea los selectores de puerto y baudrate."""
        self.combo_puerto.setEnabled(habilitada)
        self.btn_refrescar.setEnabled(habilitada)
        self.combo_baudrate.setEnabled(habilitada)

    def actualizar_estado(self, conectado: bool, mensaje: str):
        """Actualiza la etiqueta visual del estado de conexión."""
        self.label_estado.setText(f"Estado: {mensaje}")
        color = "#2ecc71" if conectado else "#e67e22"
        if mensaje == "Desconectado":
            color = "#aaaaaa"
        self.label_estado.setStyleSheet(f"color: {color}; font-weight: bold;")

    def _solicitar_conexion(self):
        puerto = self.obtener_puerto()
        baudrate = self.obtener_baudrate()
        if puerto:
            self.conexion_solicitada.emit(puerto, baudrate)
