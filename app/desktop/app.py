from datetime import datetime
import time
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
        self._exportacion_habilitada = False
        self._inicio_sesion_monotonic: float | None = None
        self._registros_sesion: list[dict] = []

        self._configurar_ui()
        self._iniciar_servicios()

    def _configurar_ui(self):
        widget_central = QWidget()
        self.setCentralWidget(widget_central)
        layout_principal = QVBoxLayout(widget_central)

        # Fila superior de configuración (conexión serial + parámetros del banco)
        layout_superior = QHBoxLayout()

        self.panel_conexion = PanelConexionSerial(
            "Conexión y Control Serial", parent=self
        )
        self.panel_conexion.iniciar_lectura_solicitada.connect(self.iniciar_lectura)
        self.panel_conexion.detener_lectura_solicitada.connect(self.detener_lectura)
        self.panel_conexion.exportacion_cambiada.connect(self._on_exportacion_cambiada)
        layout_superior.addWidget(self.panel_conexion)

        # Formulario modularizado para la configuración inicial del banco
        self.form_parametros = FormParametrosBancoPotencia(
            "Parámetros del Banco de Potencia", parent=self
        )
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
        self.worker.datos_recibidos.connect(self._procesar_datos_recibidos)
        self.worker.estado_cambiado.connect(self._on_estado_serial_cambiado)
        self.worker.error_ocurrido.connect(self._mostrar_error_serial)

    def iniciar_lectura(self, puerto: str, baudrate: int):
        """Valida parámetros iniciales, abre el serial y envía la configuración al ESP32."""
        comando_params = self.form_parametros.obtener_comando_parametros()
        if comando_params is None:
            QMessageBox.warning(
                self,
                "Parámetros inválidos",
                "Ingrese valores numéricos positivos para el peso y diámetro del volante antes de iniciar la lectura.",
            )
            return

        self.worker.configurar(puerto, baudrate)
        if self.worker.conectar():
            self.worker.enviar_comando(comando_params)
            print(f"Parámetros iniciales enviados al banco: {comando_params}")
            self.form_parametros.set_habilitado(False, comando_params)

            self._inicio_sesion_monotonic = time.monotonic()
            self._registros_sesion.clear()
            self.vista_graficos.reiniciar_datos()
            self.vista_graficos.iniciar_render()
            self._actualizar_indicador_exportacion()

    def detener_lectura(self):
        """Detiene la lectura del puerto serial y desbloquea los parámetros."""
        self.worker.detener()
        self.vista_graficos.detener_render()
        self.form_parametros.set_habilitado(True)
        self._actualizar_indicador_exportacion()

    def _on_estado_serial_cambiado(self, conectado: bool, mensaje: str):
        self.panel_conexion.actualizar_estado(conectado, mensaje)
        if not conectado:
            self.vista_graficos.detener_render()
            self.form_parametros.set_habilitado(True)
        self._actualizar_indicador_exportacion()

    def _on_exportacion_cambiada(self, habilitada: bool):
        self._exportacion_habilitada = habilitada
        if habilitada and self.worker.esta_conectado() and self._inicio_sesion_monotonic is None:
            self._inicio_sesion_monotonic = time.monotonic()
        self._actualizar_indicador_exportacion()

    def _procesar_datos_recibidos(self, datos_json: dict):
        """Actualiza los gráficos en vivo y registra muestras si la exportación está activa."""
        self.vista_graficos.actualizar_datos(datos_json)

        if self._exportacion_habilitada and self.worker.esta_conectado():
            if self._inicio_sesion_monotonic is None:
                self._inicio_sesion_monotonic = time.monotonic()
            tiempo_seg = time.monotonic() - self._inicio_sesion_monotonic
            registro = {
                "timestamp_iso": datetime.now().isoformat(timespec="milliseconds"),
                "tiempo_seg": round(tiempo_seg, 3),
                "rpm1": float(datos_json.get("rpm1", 0.0)),
                "pot1": float(datos_json.get("pot1", 0.0)),
            }
            self._registros_sesion.append(registro)
            self._actualizar_indicador_exportacion()

    def _actualizar_indicador_exportacion(self):
        self.panel_conexion.actualizar_estado_exportacion(
            habilitada=self._exportacion_habilitada,
            muestras=len(self._registros_sesion),
            grabando=self._exportacion_habilitada and self.worker.esta_conectado(),
        )

    def _mostrar_error_serial(self, mensaje: str):
        QMessageBox.warning(self, "Error de Conexión Serial", mensaje)

    def closeEvent(self, event):
        """Apaga los servicios de forma segura al cerrar la app."""
        print("Cerrando aplicación...")
        self.detener_lectura()
        event.accept()
