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
    iniciar_lectura_solicitada = pyqtSignal(str, int)
    detener_lectura_solicitada = pyqtSignal()
    exportacion_cambiada = pyqtSignal(bool)
    carpeta_exportacion_solicitada = pyqtSignal()

    def __init__(self, title: str = "Conexión y Control Serial", parent=None):
        super().__init__(title, parent)
        self._conectado = False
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

        self.btn_iniciar = QPushButton("Iniciar Lectura")
        self.btn_iniciar.setObjectName("btn_iniciar")
        self.btn_iniciar.clicked.connect(self._solicitar_inicio)

        self.btn_detener = QPushButton("Detener Lectura")
        self.btn_detener.setObjectName("btn_detener")
        self.btn_detener.setEnabled(False)
        self.btn_detener.clicked.connect(self.detener_lectura_solicitada.emit)

        self.btn_exportar = QPushButton("Exportar Datos: OFF")
        self.btn_exportar.setObjectName("btn_exportar")
        self.btn_exportar.setCheckable(True)
        self.btn_exportar.toggled.connect(self._on_exportar_toggled)

        self.btn_carpeta = QPushButton("Carpeta...")
        self.btn_carpeta.clicked.connect(self.carpeta_exportacion_solicitada.emit)

        self.label_carpeta = QLabel("Sin carpeta seleccionada")
        self.label_carpeta.setStyleSheet("color: #aaaaaa; font-weight: normal;")

        self.label_estado = QLabel("Estado: Desconectado")
        self.label_estado.setStyleSheet("color: #aaaaaa; font-weight: normal;")

        self.label_exportacion = QLabel("Captura: Inactiva")
        self.label_exportacion.setStyleSheet("color: #aaaaaa; font-weight: normal;")

        self._configurar_layout()
        self._aplicar_estilos()

    def _configurar_layout(self):
        layout = QFormLayout()

        fila_puerto = QHBoxLayout()
        fila_puerto.addWidget(self.combo_puerto, stretch=1)
        fila_puerto.addWidget(self.btn_refrescar)

        fila_lectura = QHBoxLayout()
        fila_lectura.addWidget(self.btn_iniciar)
        fila_lectura.addWidget(self.btn_detener)

        fila_exportacion = QHBoxLayout()
        fila_exportacion.addWidget(self.btn_exportar)
        fila_exportacion.addWidget(self.label_exportacion, stretch=1)

        fila_carpeta = QHBoxLayout()
        fila_carpeta.addWidget(self.btn_carpeta)
        fila_carpeta.addWidget(self.label_carpeta, stretch=1)

        layout.addRow("Puerto:", fila_puerto)
        layout.addRow("Baudrate:", self.combo_baudrate)
        layout.addRow("Lectura:", fila_lectura)
        layout.addRow("Exportación:", fila_exportacion)
        layout.addRow("Destino CSV:", fila_carpeta)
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
                border-color: #3a3a3a;
            }
            QPushButton#btn_iniciar {
                background-color: #27ae60;
                border: none;
            }
            QPushButton#btn_iniciar:hover {
                background-color: #2ecc71;
            }
            QPushButton#btn_iniciar:disabled {
                background-color: #1e462f;
                color: #7f8c8d;
            }
            QPushButton#btn_detener {
                background-color: #c0392b;
                border: none;
            }
            QPushButton#btn_detener:hover {
                background-color: #e74c3c;
            }
            QPushButton#btn_detener:disabled {
                background-color: #4a2320;
                color: #7f8c8d;
            }
            QPushButton#btn_exportar:checked {
                background-color: #d35400;
                border: 1px solid #e67e22;
            }
            QPushButton#btn_exportar:checked:hover {
                background-color: #e67e22;
            }
        """)

    def refrescar_puertos(self):
        """Recarga los puertos seriales disponibles preservando la selección actual si existe."""
        puerto_previo = self.obtener_puerto()
        self.combo_puerto.clear()

        puertos = MonitorSerial.obtener_info_puertos()
        if not puertos:
            self.combo_puerto.addItem("Sin puertos disponibles", "")
            self.btn_iniciar.setEnabled(False)
            return

        for nombre, descripcion in puertos:
            etiqueta = f"{nombre} - {descripcion}" if descripcion else nombre
            self.combo_puerto.addItem(etiqueta, nombre)

        if puerto_previo:
            idx = self.combo_puerto.findData(puerto_previo)
            if idx >= 0:
                self.combo_puerto.setCurrentIndex(idx)

        self.btn_iniciar.setEnabled(not self._conectado)

    def obtener_puerto(self) -> str:
        """Devuelve el nombre del puerto serial seleccionado (ej: COM3 o /dev/ttyUSB0)."""
        dato = self.combo_puerto.currentData()
        return dato if isinstance(dato, str) else ""

    def obtener_baudrate(self) -> int:
        """Devuelve el baudrate seleccionado."""
        dato = self.combo_baudrate.currentData()
        return int(dato) if dato is not None else 115200

    def esta_exportacion_habilitada(self) -> bool:
        """Indica si el botón de exportación en tiempo real está activado."""
        return self.btn_exportar.isChecked()

    def set_exportacion_activada(self, activada: bool):
        """Actualiza el estado del botón de exportación sin re-disparar la señal."""
        self.btn_exportar.blockSignals(True)
        self.btn_exportar.setChecked(activada)
        self.btn_exportar.setText(
            "Exportar Datos: ON" if activada else "Exportar Datos: OFF"
        )
        self.btn_exportar.blockSignals(False)

    def actualizar_carpeta_exportacion(self, carpeta: str):
        """Muestra la carpeta de exportación seleccionada con tooltip de ruta completa."""
        if carpeta:
            texto = carpeta if len(carpeta) <= 38 else f"...{carpeta[-35:]}"
            self.label_carpeta.setText(texto)
            self.label_carpeta.setToolTip(carpeta)
            self.label_carpeta.setStyleSheet("color: #d4d4d4; font-weight: normal;")
        else:
            self.label_carpeta.setText("Sin carpeta seleccionada")
            self.label_carpeta.setToolTip("")
            self.label_carpeta.setStyleSheet("color: #aaaaaa; font-weight: normal;")

    def set_configuracion_habilitada(self, habilitada: bool):
        """Habilita o bloquea los selectores de puerto y baudrate."""
        self.combo_puerto.setEnabled(habilitada)
        self.btn_refrescar.setEnabled(habilitada)
        self.combo_baudrate.setEnabled(habilitada)

    def actualizar_estado(self, conectado: bool, mensaje: str):
        """Sincroniza botones, bloqueos y etiqueta visual según el estado de conexión."""
        self._conectado = conectado
        self.set_configuracion_habilitada(not conectado)
        self.btn_iniciar.setEnabled(not conectado and bool(self.obtener_puerto()))
        self.btn_detener.setEnabled(conectado)

        self.label_estado.setText(f"Estado: {mensaje}")
        color = "#2ecc71" if conectado else "#e67e22"
        if mensaje == "Desconectado":
            color = "#aaaaaa"
        self.label_estado.setStyleSheet(f"color: {color}; font-weight: bold;")

    def actualizar_estado_exportacion(
        self, habilitada: bool, muestras: int = 0, grabando: bool = False
    ):
        """Actualiza el indicador visual de captura en tiempo real."""
        if habilitada and grabando:
            self.label_exportacion.setText(f"Grabando ({muestras} muestras)")
            self.label_exportacion.setStyleSheet(
                "color: #f39c12; font-weight: bold;"
            )
        elif habilitada:
            texto = (
                f"Habilitada ({muestras} muestras)"
                if muestras > 0
                else "Habilitada (en espera)"
            )
            self.label_exportacion.setText(texto)
            self.label_exportacion.setStyleSheet(
                "color: #3498db; font-weight: bold;"
            )
        else:
            texto = (
                f"Inactiva ({muestras} capturadas)"
                if muestras > 0
                else "Inactiva"
            )
            self.label_exportacion.setText(texto)
            self.label_exportacion.setStyleSheet(
                "color: #aaaaaa; font-weight: normal;"
            )

    def _on_exportar_toggled(self, checked: bool):
        self.btn_exportar.setText(
            "Exportar Datos: ON" if checked else "Exportar Datos: OFF"
        )
        self.exportacion_cambiada.emit(checked)

    def _solicitar_inicio(self):
        puerto = self.obtener_puerto()
        baudrate = self.obtener_baudrate()
        if puerto:
            self.iniciar_lectura_solicitada.emit(puerto, baudrate)
