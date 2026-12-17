from collections import deque
import time
from PyQt6.QtWidgets import QGroupBox, QFormLayout, QLabel
from PyQt6.QtCore import QTimer
from desktop.tema import TEMA_POR_DEFECTO, obtener_paleta


class PanelEstadoHardware(QGroupBox):
    """Panel de diagnóstico y estado de salud del enlace serial y telemetría ESP32."""

    TIMEOUT_DATOS_SEG = 2.5
    VENTANA_HZ_SEG = 5.0

    def __init__(
        self,
        title: str = "Estado del Hardware",
        tema: str = TEMA_POR_DEFECTO,
        parent=None,
    ):
        super().__init__(title, parent)
        self._tema = tema
        self._conectado = False
        self._conectado_desde_monotonic: float | None = None
        self._ultimo_paquete_monotonic: float | None = None
        self._tiempos_paquetes: deque[float] = deque(maxlen=200)
        self._paquetes_ok = 0
        self._errores_trama = 0
        self._errores_serial = 0
        self._ultimo_error = ""
        self._badge_texto = "● Desconectado"
        self._badge_rol = "text_muted"
        self._sensores_rol = "text_muted"
        self._esp32_rol = "text"

        self._configurar_ui()
        self.aplicar_tema(self._tema)

        # Temporizador para detectar timeout de heartbeat y actualizar frecuencia (Hz)
        self._timer_salud = QTimer(self)
        self._timer_salud.setInterval(500)
        self._timer_salud.timeout.connect(self._verificar_salud)
        self._timer_salud.start()

    def _configurar_ui(self):
        self.label_salud = QLabel("● Desconectado")
        self.label_frecuencia = QLabel("0.0 Hz (0 paquetes)")
        self.label_sensores = QLabel("Sin señal")
        self.label_pwm_pot = QLabel("--")
        self.label_esp32 = QLabel("RAM: -- | Uptime: --")
        self.label_errores = QLabel("0 tramas | 0 serial")

        layout = QFormLayout()
        layout.addRow("Salud:", self.label_salud)
        layout.addRow("Muestreo:", self.label_frecuencia)
        layout.addRow("Sensor Hall:", self.label_sensores)
        layout.addRow("PWM / Pot:", self.label_pwm_pot)
        layout.addRow("ESP32:", self.label_esp32)
        layout.addRow("Errores:", self.label_errores)
        self.setLayout(layout)

    def aplicar_tema(self, tema: str):
        """Reaplica colores semánticos del panel al cambiar de tema."""
        self._tema = tema
        self._set_badge(self._badge_texto, self._badge_rol)
        self._aplicar_estilo_sensores()
        self._aplicar_estilo_esp32()
        self._actualizar_label_errores()

    def reiniciar_metricas(self):
        """Reinicia contadores e indicadores al comenzar una nueva sesión."""
        self._ultimo_paquete_monotonic = None
        self._tiempos_paquetes.clear()
        self._paquetes_ok = 0
        self._errores_trama = 0
        self._errores_serial = 0
        self._ultimo_error = ""

        self.label_frecuencia.setText("0.0 Hz (0 paquetes)")
        self.label_sensores.setText("Esperando datos...")
        self._sensores_rol = "text_muted"
        self._aplicar_estilo_sensores()
        self.label_pwm_pot.setText("--")
        self.label_esp32.setText("RAM: -- | Uptime: --")
        self._esp32_rol = "text"
        self._aplicar_estilo_esp32()
        self._actualizar_label_errores()
        self._verificar_salud()

    def actualizar_conexion(self, conectado: bool, mensaje: str):
        """Actualiza el estado de conexión del enlace serial."""
        self._conectado = conectado
        if conectado:
            self._conectado_desde_monotonic = time.monotonic()
            self._ultimo_paquete_monotonic = None
            self._set_badge("● Conectado (esperando datos...)", "info")
        else:
            self._conectado_desde_monotonic = None
            self._tiempos_paquetes.clear()
            if mensaje and mensaje != "Desconectado":
                self._set_badge("● Error de conexión", "danger")
                self.label_salud.setToolTip(mensaje)
            else:
                self._set_badge("● Desconectado", "text_muted")
                self.label_salud.setToolTip("")
            self.label_frecuencia.setText(f"0.0 Hz ({self._paquetes_ok} paquetes)")

    def registrar_paquete(self, datos_json: dict):
        """Procesa una trama JSON válida y actualiza indicadores de salud y telemetría."""
        ahora = time.monotonic()
        self._ultimo_paquete_monotonic = ahora
        self._tiempos_paquetes.append(ahora)
        self._paquetes_ok += 1

        self._set_badge("● Saludable (Recibiendo OK)", "success")
        self.label_salud.setToolTip("")

        # Frecuencia efectiva e intervalo reportado por ESP32
        hz = self._calcular_hz(ahora)
        dt_ms = datos_json.get("dt_ms")
        if dt_ms is not None:
            try:
                self.label_frecuencia.setText(
                    f"{hz:.1f} Hz ({self._paquetes_ok} pkts | dt {float(dt_ms):.0f} ms)"
                )
            except (TypeError, ValueError):
                self.label_frecuencia.setText(f"{hz:.1f} Hz ({self._paquetes_ok} pkts)")
        else:
            self.label_frecuencia.setText(f"{hz:.1f} Hz ({self._paquetes_ok} pkts)")

        # Estado del sensor Hall (Motor 1)
        tiene_rpm = "rpm1" in datos_json and "pot1" in datos_json
        pulsos1 = datos_json.get("pulsos1")
        if tiene_rpm:
            if pulsos1 is not None:
                self.label_sensores.setText(f"Motor 1 OK ({int(pulsos1)} pulsos/ciclo)")
            else:
                self.label_sensores.setText("Motor 1 OK")
            self._sensores_rol = "success"
        else:
            self.label_sensores.setText("Trama sin rpm1/pot1")
            self._sensores_rol = "warning"
        self._aplicar_estilo_sensores()

        # PWM y potenciómetro (telemetría extendida)
        pwm_duty = datos_json.get("pwm_duty")
        adc_pot = datos_json.get("adc_pot")
        if pwm_duty is not None or adc_pot is not None:
            partes = []
            if pwm_duty is not None:
                try:
                    pct = (int(pwm_duty) / 65535.0) * 100.0
                    partes.append(f"PWM {pct:.0f}%")
                except (TypeError, ValueError):
                    pass
            if adc_pot is not None:
                try:
                    partes.append(f"ADC {int(adc_pot)}")
                except (TypeError, ValueError):
                    pass
            self.label_pwm_pot.setText(" | ".join(partes) if partes else "--")

        # Salud interna del ESP32 (RAM libre y Uptime)
        mem_free = datos_json.get("mem_free")
        uptime_ms = datos_json.get("uptime_ms")
        if mem_free is not None or uptime_ms is not None:
            ram_txt = "--"
            ram_rol = "text"
            if mem_free is not None:
                try:
                    ram_kb = int(mem_free) / 1024.0
                    ram_txt = f"{ram_kb:.1f} KB"
                    if ram_kb < 10.0:
                        ram_rol = "danger"
                    elif ram_kb < 20.0:
                        ram_rol = "warning"
                    else:
                        ram_rol = "success"
                except (TypeError, ValueError):
                    pass

            uptime_txt = "--"
            if uptime_ms is not None:
                try:
                    total_seg = max(0, int(uptime_ms) // 1000)
                    horas, rem = divmod(total_seg, 3600)
                    minutos, seg = divmod(rem, 60)
                    uptime_txt = f"{horas:02d}:{minutos:02d}:{seg:02d}"
                except (TypeError, ValueError):
                    pass

            self.label_esp32.setText(f"RAM: {ram_txt} | Uptime: {uptime_txt}")
            self._esp32_rol = ram_rol
            self._aplicar_estilo_esp32()

    def registrar_linea_invalida(self, linea: str):
        """Contabiliza líneas corruptas o no-JSON recibidas por el puerto serial."""
        self._errores_trama += 1
        self._ultimo_error = f"Trama inválida: {linea[:80]}"
        self._actualizar_label_errores()

    def registrar_error_serial(self, mensaje: str):
        """Contabiliza errores reportados por QSerialPort."""
        self._errores_serial += 1
        self._ultimo_error = mensaje
        self._actualizar_label_errores()
        if not self._conectado:
            self._set_badge("● Error serial", "danger")
            self.label_salud.setToolTip(mensaje)

    def _verificar_salud(self):
        """Detecta pérdida de flujo de datos (heartbeat timeout) mientras está conectado."""
        if not self._conectado:
            return

        ahora = time.monotonic()
        referencia = (
            self._ultimo_paquete_monotonic
            if self._ultimo_paquete_monotonic is not None
            else self._conectado_desde_monotonic
        )
        if referencia is None:
            return

        sin_datos_seg = ahora - referencia
        if sin_datos_seg > self.TIMEOUT_DATOS_SEG:
            self._set_badge(f"● Sin datos ({sin_datos_seg:.1f}s)", "warning")
            hz = self._calcular_hz(ahora)
            self.label_frecuencia.setText(f"{hz:.1f} Hz ({self._paquetes_ok} pkts)")

    def _calcular_hz(self, ahora: float) -> float:
        while (
            self._tiempos_paquetes
            and (ahora - self._tiempos_paquetes[0]) > self.VENTANA_HZ_SEG
        ):
            self._tiempos_paquetes.popleft()

        cantidad = len(self._tiempos_paquetes)
        if cantidad < 2:
            return float(cantidad) / self.VENTANA_HZ_SEG if cantidad == 1 else 0.0
        span = self._tiempos_paquetes[-1] - self._tiempos_paquetes[0]
        return (cantidad - 1) / span if span > 0 else 0.0

    def _aplicar_estilo_sensores(self):
        p = obtener_paleta(self._tema)
        peso = "bold" if self._sensores_rol in ("success", "warning") else "normal"
        self.label_sensores.setStyleSheet(
            f"color: {p[self._sensores_rol]}; font-weight: {peso};"
        )

    def _aplicar_estilo_esp32(self):
        p = obtener_paleta(self._tema)
        self.label_esp32.setStyleSheet(f"color: {p[self._esp32_rol]};")

    def _actualizar_label_errores(self):
        p = obtener_paleta(self._tema)
        self.label_errores.setText(
            f"{self._errores_trama} tramas | {self._errores_serial} serial"
        )
        self.label_errores.setToolTip(self._ultimo_error)
        if self._errores_serial > 0:
            self.label_errores.setStyleSheet(
                f"color: {p['danger']}; font-weight: bold;"
            )
        elif self._errores_trama > 0:
            self.label_errores.setStyleSheet(
                f"color: {p['warning']}; font-weight: bold;"
            )
        else:
            self.label_errores.setStyleSheet(
                f"color: {p['text']}; font-weight: normal;"
            )

    def _set_badge(self, texto: str, rol_color: str):
        self._badge_texto = texto
        self._badge_rol = rol_color
        p = obtener_paleta(self._tema)
        self.label_salud.setText(texto)
        self.label_salud.setStyleSheet(f"color: {p[rol_color]}; font-weight: bold;")
