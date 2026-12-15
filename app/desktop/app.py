from PyQt6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QMessageBox,
)
from desktop.form_parametros import FormParametrosBancoPotencia
from desktop.panel_conexion import PanelConexionSerial
from desktop.vista_graficos import VistaGraficosBanco
from desktop import monitor_serial


class DashboardApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Dashboard - Banco de Potencia")

        self._configurar_ui()
        self._iniciar_servicios()

    def _configurar_ui(self):
        widget_central = QWidget()
        self.setCentralWidget(widget_central)
        layout_principal = QVBoxLayout(widget_central)

        # Fila superior de configuración (conexión serial + parámetros del banco)
        layout_superior = QHBoxLayout()

        self.panel_conexion = PanelConexionSerial("Conexión Serial", parent=self)
        self.panel_conexion.conexion_solicitada.connect(self.aplicar_conexion)
        layout_superior.addWidget(self.panel_conexion)

        # Formulario modularizado para la configuración del banco
        self.form_parametros = FormParametrosBancoPotencia(
            "Parámetros del Banco de Potencia", parent=self
        )
        self.form_parametros.parametros_enviados.connect(self.enviar_parametros)
        layout_superior.addWidget(self.form_parametros)

        layout_principal.addLayout(layout_superior)

        # Vista de gráficos modularizada
        self.vista_graficos = VistaGraficosBanco(parent=self)
        layout_principal.addWidget(self.vista_graficos)

        # Estilo general de la ventana principal
        self.setStyleSheet("QMainWindow { background-color: #1e1e1e; }")

    def _iniciar_servicios(self):
        """Inicializa el monitor serial y sus conexiones de señales."""
        self.worker = monitor_serial.MonitorSerial(
            puerto=self.panel_conexion.obtener_puerto(),
            baudrate=self.panel_conexion.obtener_baudrate(),
            parent=self,
        )
        self.worker.datos_recibidos.connect(self.vista_graficos.actualizar_datos)
        self.worker.estado_cambiado.connect(self.panel_conexion.actualizar_estado)
        self.worker.error_ocurrido.connect(self._mostrar_error_serial)

    def aplicar_conexion(self, puerto: str, baudrate: int):
        """Configura y conecta el puerto serial con los valores elegidos por el usuario."""
        self.worker.configurar(puerto, baudrate)
        self.worker.conectar()

    def _mostrar_error_serial(self, mensaje: str):
        QMessageBox.warning(self, "Error de Conexión Serial", mensaje)

    def enviar_parametros(self, comando: dict):
        """Transmite el comando de parámetros configurado en la UI hacia el ESP32."""
        if not self.worker.esta_conectado():
            QMessageBox.warning(
                self,
                "Sin conexión",
                "Conecte primero el dispositivo serial antes de enviar parámetros.",
            )
            return
        self.worker.enviar_comando(comando)
        print(f"Parámetros enviados al banco: {comando}")
        QMessageBox.information(
            self,
            "Éxito",
            f"Parámetros enviados al ESP32: {comando['masa']} kg y {comando['diametro'] * 100.0:.2f} cm",
        )

    def closeEvent(self, event):
        """Apaga los servicios de forma segura al cerrar la app."""
        print("Cerrando aplicación...")
        self.worker.detener()
        event.accept()
