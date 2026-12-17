from datetime import datetime
from pathlib import Path
import time
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QTabWidget,
    QPushButton,
    QFileDialog,
    QMessageBox,
)
from desktop.exportador_datos import ExportadorDatos
from desktop.form_parametros import FormParametrosBancoPotencia
from desktop.panel_conexion import PanelConexionSerial
from desktop.panel_estado_hardware import PanelEstadoHardware
from desktop.tema import (
    TEMA_CLARO,
    TEMA_OSCURO,
    TEMA_POR_DEFECTO,
    normalizar_tema,
    obtener_stylesheet_app,
)
from desktop.vista_graficos import VistaGraficosBanco
from desktop.vista_grafico_estatico import VistaGraficoEstatico
from desktop import monitor_serial


class DashboardApp(QMainWindow):
    def __init__(self, tema: str = TEMA_POR_DEFECTO):
        super().__init__()
        self.setWindowTitle("Dashboard - Banco de Potencia")
        self._tema = normalizar_tema(tema)
        self._exportacion_habilitada = False
        self._lectura_activa = False
        self._inicio_sesion_monotonic: float | None = None
        self.exportador = ExportadorDatos()

        self._configurar_ui()
        self.aplicar_tema(self._tema)
        self._iniciar_servicios()

    def _configurar_ui(self):
        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        # --- Pestaña 1: Monitoreo en Tiempo Real ---
        tab_tiempo_real = QWidget()
        tab_tiempo_real.setObjectName("tab_pagina")
        layout_principal = QVBoxLayout(tab_tiempo_real)

        # Fila superior de configuración (conexión serial + parámetros del banco)
        layout_superior = QHBoxLayout()

        self.panel_conexion = PanelConexionSerial(
            "Conexión y Control Serial", tema=self._tema, parent=self
        )
        self.panel_conexion.iniciar_lectura_solicitada.connect(self.iniciar_lectura)
        self.panel_conexion.detener_lectura_solicitada.connect(self.detener_lectura)
        self.panel_conexion.exportacion_cambiada.connect(self._on_exportacion_cambiada)
        self.panel_conexion.carpeta_exportacion_solicitada.connect(
            self.seleccionar_carpeta_exportacion
        )
        self.panel_conexion.actualizar_carpeta_exportacion(
            self.exportador.obtener_carpeta()
        )
        layout_superior.addWidget(self.panel_conexion)

        # Formulario modularizado para la configuración inicial del banco
        self.form_parametros = FormParametrosBancoPotencia(
            "Parámetros del Banco de Potencia", tema=self._tema, parent=self
        )
        layout_superior.addWidget(self.form_parametros)

        # Panel de diagnóstico y estado de salud del hardware
        self.panel_estado = PanelEstadoHardware(
            "Estado del Hardware", tema=self._tema, parent=self
        )
        layout_superior.addWidget(self.panel_estado)

        layout_principal.addLayout(layout_superior)

        # Vista de gráficos modularizada
        self.vista_graficos = VistaGraficosBanco(tema=self._tema, parent=self)
        layout_principal.addWidget(self.vista_graficos)

        self.tabs.addTab(tab_tiempo_real, "Tiempo Real")

        # --- Pestaña 2: Gráfico Estático desde CSV ---
        self.vista_estatica = VistaGraficoEstatico(
            proveedor_carpeta=self.exportador.obtener_carpeta,
            tema=self._tema,
            parent=self,
        )
        self.vista_estatica.setObjectName("tab_pagina")
        self.tabs.addTab(self.vista_estatica, "Gráfico Estático")

        # Botón de cambio de tema en la esquina superior derecha de las pestañas
        contenedor_tema = QWidget()
        contenedor_tema.setObjectName("contenedor_tema")
        layout_tema = QHBoxLayout(contenedor_tema)
        layout_tema.setContentsMargins(0, 2, 6, 2)
        self.btn_tema = QPushButton()
        self.btn_tema.setObjectName("btn_tema")
        self.btn_tema.clicked.connect(self.alternar_tema)
        layout_tema.addWidget(self.btn_tema)
        self.tabs.setCornerWidget(contenedor_tema, Qt.Corner.TopRightCorner)

    def aplicar_tema(self, tema: str):
        """Aplica el tema ('light' o 'dark') a toda la aplicación y sus gráficos."""
        self._tema = normalizar_tema(tema)
        self.setStyleSheet(obtener_stylesheet_app(self._tema))
        self.panel_conexion.aplicar_tema(self._tema)
        self.form_parametros.aplicar_tema(self._tema)
        self.panel_estado.aplicar_tema(self._tema)
        self.vista_graficos.aplicar_tema(self._tema)
        self.vista_estatica.aplicar_tema(self._tema)

        if self._tema == TEMA_CLARO:
            self.btn_tema.setText("Tema: Claro (Cambiar a Oscuro)")
        else:
            self.btn_tema.setText("Tema: Oscuro (Cambiar a Claro)")

    def alternar_tema(self):
        """Alterna entre tema claro ('light') y tema oscuro ('dark')."""
        siguiente = TEMA_OSCURO if self._tema == TEMA_CLARO else TEMA_CLARO
        self.aplicar_tema(siguiente)

    def obtener_tema(self) -> str:
        """Devuelve el tema activo ('light' o 'dark')."""
        return self._tema

    def _iniciar_servicios(self):
        """Inicializa el monitor serial y sus conexiones de señales."""
        self.worker = monitor_serial.MonitorSerial(
            puerto=self.panel_conexion.obtener_puerto(),
            baudrate=self.panel_conexion.obtener_baudrate(),
            parent=self,
        )
        self.worker.datos_recibidos.connect(self._procesar_datos_recibidos)
        self.worker.linea_invalida.connect(self.panel_estado.registrar_linea_invalida)
        self.worker.estado_cambiado.connect(self._on_estado_serial_cambiado)
        self.worker.error_ocurrido.connect(self._mostrar_error_serial)

    def seleccionar_carpeta_exportacion(self) -> bool:
        """Permite al usuario elegir la carpeta donde se guardarán los CSV."""
        carpeta = QFileDialog.getExistingDirectory(
            self,
            "Seleccionar carpeta para exportar CSV",
            self.exportador.obtener_carpeta(),
        )
        if carpeta:
            self.exportador.establecer_carpeta(carpeta)
            self.panel_conexion.actualizar_carpeta_exportacion(carpeta)
            return True
        return False

    def _iniciar_archivo_exportacion(self):
        """Abre un nuevo archivo CSV si la exportación está habilitada y hay carpeta."""
        if not self._exportacion_habilitada or self.exportador.esta_grabando():
            return
        try:
            ruta = self.exportador.iniciar_archivo(
                masa_kg=self.form_parametros.obtener_peso_volante_kg(),
                diametro_cm=self.form_parametros.obtener_diametro_volante_cm(),
            )
            print(f"Exportando sesión en: {ruta}")
        except Exception as exc:
            self._exportacion_habilitada = False
            self.panel_conexion.set_exportacion_activada(False)
            QMessageBox.warning(
                self,
                "Error de Exportación",
                f"No se pudo iniciar el archivo CSV:\n{exc}",
            )

    def _cerrar_archivo_exportacion(self) -> tuple[str | None, int]:
        """Cierra el CSV activo sin mostrar diálogos modales."""
        ruta_guardada, total_muestras = self.exportador.cerrar_archivo()
        if ruta_guardada and total_muestras > 0:
            print(f"Sesión CSV guardada ({total_muestras} muestras): {ruta_guardada}")
        return ruta_guardada, total_muestras

    def _notificar_exportacion_guardada(
        self, ruta_guardada: str | None, total_muestras: int
    ):
        """Muestra la confirmación de archivo guardado una vez detenido el flujo."""
        if ruta_guardada and total_muestras > 0:
            QMessageBox.information(
                self,
                "Exportación Finalizada",
                f"Se guardaron {total_muestras} muestras en:\n{Path(ruta_guardada).name}\n\n"
                f"Carpeta: {Path(ruta_guardada).parent}",
            )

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

        if self._exportacion_habilitada and not self.exportador.obtener_carpeta():
            if not self.seleccionar_carpeta_exportacion():
                self._exportacion_habilitada = False
                self.panel_conexion.set_exportacion_activada(False)

        self.worker.configurar(puerto, baudrate)
        self.panel_estado.reiniciar_metricas()
        if self.worker.conectar():
            self._lectura_activa = True
            self.worker.enviar_comando(comando_params)
            print(f"Parámetros iniciales enviados al banco: {comando_params}")
            self.form_parametros.set_habilitado(False, comando_params)

            self._inicio_sesion_monotonic = time.monotonic()
            self.vista_graficos.reiniciar_datos()
            self.vista_graficos.iniciar_render()
            if self._exportacion_habilitada:
                self._iniciar_archivo_exportacion()
            self._actualizar_indicador_exportacion()

    def detener_lectura(self, notificar_exportacion: bool = True):
        """Detiene el serial y cierra el CSV antes de mostrar cualquier diálogo modal."""
        self._lectura_activa = False
        ruta_guardada, total_muestras = self._cerrar_archivo_exportacion()
        self.worker.detener()
        self.vista_graficos.detener_render()
        self.form_parametros.set_habilitado(True)
        self._actualizar_indicador_exportacion()
        if notificar_exportacion:
            self._notificar_exportacion_guardada(ruta_guardada, total_muestras)

    def _on_estado_serial_cambiado(self, conectado: bool, mensaje: str):
        self.panel_conexion.actualizar_estado(conectado, mensaje)
        self.panel_estado.actualizar_conexion(conectado, mensaje)
        if not conectado:
            self._lectura_activa = False
            self.vista_graficos.detener_render()
            self.form_parametros.set_habilitado(True)
            ruta_guardada, total_muestras = self._cerrar_archivo_exportacion()
            self._actualizar_indicador_exportacion()
            self._notificar_exportacion_guardada(ruta_guardada, total_muestras)
            return
        self._actualizar_indicador_exportacion()

    def _on_exportacion_cambiada(self, habilitada: bool):
        if habilitada and not self.exportador.obtener_carpeta():
            if not self.seleccionar_carpeta_exportacion():
                self._exportacion_habilitada = False
                self.panel_conexion.set_exportacion_activada(False)
                self._actualizar_indicador_exportacion()
                return

        self._exportacion_habilitada = habilitada
        if habilitada and self._lectura_activa and self.worker.esta_conectado():
            if self._inicio_sesion_monotonic is None:
                self._inicio_sesion_monotonic = time.monotonic()
            self._iniciar_archivo_exportacion()
            self._actualizar_indicador_exportacion()
        elif not habilitada and self.exportador.esta_grabando():
            ruta_guardada, total_muestras = self._cerrar_archivo_exportacion()
            self._actualizar_indicador_exportacion()
            self._notificar_exportacion_guardada(ruta_guardada, total_muestras)
        else:
            self._actualizar_indicador_exportacion()

    def _procesar_datos_recibidos(self, datos_json: dict):
        """Actualiza los gráficos en vivo, el estado del hardware y el CSV activo."""
        if not self._lectura_activa:
            return

        self.vista_graficos.actualizar_datos(datos_json)
        self.panel_estado.registrar_paquete(datos_json)

        if (
            self._exportacion_habilitada
            and self.worker.esta_conectado()
            and self.exportador.esta_grabando()
        ):
            if self._inicio_sesion_monotonic is None:
                self._inicio_sesion_monotonic = time.monotonic()
            tiempo_seg = time.monotonic() - self._inicio_sesion_monotonic
            self.exportador.registrar_muestra(
                timestamp_iso=datetime.now().isoformat(timespec="milliseconds"),
                tiempo_seg=tiempo_seg,
                rpm1=float(datos_json.get("rpm1", 0.0)),
                pot1=float(datos_json.get("pot1", 0.0)),
            )
            self._actualizar_indicador_exportacion()

    def _actualizar_indicador_exportacion(self):
        self.panel_conexion.actualizar_estado_exportacion(
            habilitada=self._exportacion_habilitada,
            muestras=self.exportador.obtener_muestras(),
            grabando=self.exportador.esta_grabando(),
        )

    def _mostrar_error_serial(self, mensaje: str):
        self.panel_estado.registrar_error_serial(mensaje)
        QMessageBox.warning(self, "Error de Conexión Serial", mensaje)

    def closeEvent(self, event):
        """Apaga los servicios y cierra el CSV activo de forma segura al cerrar la app."""
        print("Cerrando aplicación...")
        self.detener_lectura(notificar_exportacion=False)
        event.accept()
