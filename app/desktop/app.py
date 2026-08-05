from PyQt6.QtWidgets import QMainWindow, QWidget, QVBoxLayout
from desktop.form_parametros import FormParametrosBancoPotencia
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

        # Formulario modularizado para la configuración del banco
        self.form_parametros = FormParametrosBancoPotencia(
            "Parámetros del Banco de Potencia", parent=self
        )
        self.form_parametros.parametros_enviados.connect(self.enviar_parametros)
        layout_principal.addWidget(self.form_parametros)

        # Vista de gráficos modularizada
        self.vista_graficos = VistaGraficosBanco(parent=self)
        layout_principal.addWidget(self.vista_graficos)

        # Estilo general de la ventana principal
        self.setStyleSheet("QMainWindow { background-color: #1e1e1e; }")

    def _iniciar_servicios(self):
        """Inicializa la conexión serial y sus conexiones de señales."""
        self.worker = monitor_serial.MonitorSerial(
            puerto="COM3", baudrate=115200, parent=self
        )
        self.worker.datos_recibidos.connect(self.vista_graficos.actualizar_datos)
        self.worker.start()

    def enviar_parametros(self, comando: dict):
        """Transmite el comando de parámetros configurado en la UI hacia el ESP32."""
        self.worker.enviar_comando(comando)
        print(f"Parámetros enviados al banco: {comando}")

    def closeEvent(self, event):
        """Apaga los servicios de forma segura al cerrar la app."""
        print("Cerrando aplicación...")
        self.worker.detener()
        event.accept()
