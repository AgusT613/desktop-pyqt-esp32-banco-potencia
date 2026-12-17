from collections import deque
import time
from PyQt6.QtWidgets import QGroupBox, QFormLayout, QLabel
from PyQt6.QtCore import QTimer
from desktop.theme import DEFAULT_THEME, get_palette


class HardwareStatusPanel(QGroupBox):
    """Hardware health-check panel for serial link diagnostics and ESP32 telemetry."""

    DATA_TIMEOUT_S = 2.5
    HZ_WINDOW_S = 5.0

    def __init__(
        self,
        title: str = "Estado del Hardware",
        theme: str = DEFAULT_THEME,
        parent=None,
    ):
        super().__init__(title, parent)
        self._theme = theme
        self._connected = False
        self._connected_since_monotonic: float | None = None
        self._last_packet_monotonic: float | None = None
        self._packet_timestamps: deque[float] = deque(maxlen=200)
        self._valid_packets = 0
        self._frame_errors = 0
        self._serial_errors = 0
        self._last_error = ""
        self._badge_text = "● Desconectado"
        self._badge_role = "text_muted"
        self._sensors_role = "text_muted"
        self._esp32_role = "text"

        self._setup_ui()
        self.apply_theme(self._theme)

        # Periodic health timer to detect heartbeat timeouts and refresh Hz
        self._health_timer = QTimer(self)
        self._health_timer.setInterval(500)
        self._health_timer.timeout.connect(self._check_health)
        self._health_timer.start()

    def _setup_ui(self):
        self.label_health = QLabel("● Desconectado")
        self.label_rate = QLabel("0.0 Hz (0 paquetes)")
        self.label_sensors = QLabel("Sin señal")
        self.label_pwm_pot = QLabel("--")
        self.label_esp32 = QLabel("RAM: -- | Uptime: --")
        self.label_errors = QLabel("0 tramas | 0 serial")

        layout = QFormLayout()
        layout.addRow("Salud:", self.label_health)
        layout.addRow("Muestreo:", self.label_rate)
        layout.addRow("Sensor Hall:", self.label_sensors)
        layout.addRow("PWM / Pot:", self.label_pwm_pot)
        layout.addRow("ESP32:", self.label_esp32)
        layout.addRow("Errores:", self.label_errors)
        self.setLayout(layout)

    def apply_theme(self, theme: str):
        """Reapply semantic colors when switching between light and dark themes."""
        self._theme = theme
        self._set_badge(self._badge_text, self._badge_role)
        self._apply_sensors_style()
        self._apply_esp32_style()
        self._update_errors_label()

    def reset_metrics(self):
        """Reset counters and indicators at the start of a new reading session."""
        self._last_packet_monotonic = None
        self._packet_timestamps.clear()
        self._valid_packets = 0
        self._frame_errors = 0
        self._serial_errors = 0
        self._last_error = ""

        self.label_rate.setText("0.0 Hz (0 paquetes)")
        self.label_sensors.setText("Esperando datos...")
        self._sensors_role = "text_muted"
        self._apply_sensors_style()
        self.label_pwm_pot.setText("--")
        self.label_esp32.setText("RAM: -- | Uptime: --")
        self._esp32_role = "text"
        self._apply_esp32_style()
        self._update_errors_label()
        self._check_health()

    def update_connection(self, connected: bool, message: str):
        """Update serial link status badge and timers."""
        self._connected = connected
        if connected:
            self._connected_since_monotonic = time.monotonic()
            self._last_packet_monotonic = None
            self._set_badge("● Conectado (esperando datos...)", "info")
        else:
            self._connected_since_monotonic = None
            self._packet_timestamps.clear()
            if message and message != "Desconectado":
                self._set_badge("● Error de conexión", "danger")
                self.label_health.setToolTip(message)
            else:
                self._set_badge("● Desconectado", "text_muted")
                self.label_health.setToolTip("")
            self.label_rate.setText(f"0.0 Hz ({self._valid_packets} paquetes)")

    def record_packet(self, payload: dict):
        """Process a valid JSON telemetry frame and refresh all health indicators."""
        now = time.monotonic()
        self._last_packet_monotonic = now
        self._packet_timestamps.append(now)
        self._valid_packets += 1

        self._set_badge("● Saludable (Recibiendo OK)", "success")
        self.label_health.setToolTip("")

        # Effective packet rate and ESP32-reported sampling interval
        hz = self._compute_hz(now)
        dt_ms = payload.get("dt_ms")
        if dt_ms is not None:
            try:
                self.label_rate.setText(
                    f"{hz:.1f} Hz ({self._valid_packets} pkts | dt {float(dt_ms):.0f} ms)"
                )
            except (TypeError, ValueError):
                self.label_rate.setText(f"{hz:.1f} Hz ({self._valid_packets} pkts)")
        else:
            self.label_rate.setText(f"{hz:.1f} Hz ({self._valid_packets} pkts)")

        # Hall effect sensor status (Motor 1)
        has_core_fields = "rpm1" in payload and "power1" in payload
        pulses1 = payload.get("pulses1")
        if has_core_fields:
            if pulses1 is not None:
                self.label_sensors.setText(f"Motor 1 OK ({int(pulses1)} pulsos/ciclo)")
            else:
                self.label_sensors.setText("Motor 1 OK")
            self._sensors_role = "success"
        else:
            self.label_sensors.setText("Trama sin rpm1/power1")
            self._sensors_role = "warning"
        self._apply_sensors_style()

        # Motor PWM and potentiometer ADC telemetry
        pwm_duty = payload.get("pwm_duty")
        adc_pot = payload.get("adc_pot")
        if pwm_duty is not None or adc_pot is not None:
            parts = []
            if pwm_duty is not None:
                try:
                    duty_pct = (int(pwm_duty) / 65535.0) * 100.0
                    parts.append(f"PWM {duty_pct:.0f}%")
                except (TypeError, ValueError):
                    pass
            if adc_pot is not None:
                try:
                    parts.append(f"ADC {int(adc_pot)}")
                except (TypeError, ValueError):
                    pass
            self.label_pwm_pot.setText(" | ".join(parts) if parts else "--")

        # ESP32 internal health (free RAM and uptime)
        mem_free = payload.get("mem_free")
        uptime_ms = payload.get("uptime_ms")
        if mem_free is not None or uptime_ms is not None:
            ram_text = "--"
            ram_role = "text"
            if mem_free is not None:
                try:
                    ram_kb = int(mem_free) / 1024.0
                    ram_text = f"{ram_kb:.1f} KB"
                    if ram_kb < 10.0:
                        ram_role = "danger"
                    elif ram_kb < 20.0:
                        ram_role = "warning"
                    else:
                        ram_role = "success"
                except (TypeError, ValueError):
                    pass

            uptime_text = "--"
            if uptime_ms is not None:
                try:
                    total_seconds = max(0, int(uptime_ms) // 1000)
                    hours, rem = divmod(total_seconds, 3600)
                    minutes, seconds = divmod(rem, 60)
                    uptime_text = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
                except (TypeError, ValueError):
                    pass

            self.label_esp32.setText(f"RAM: {ram_text} | Uptime: {uptime_text}")
            self._esp32_role = ram_role
            self._apply_esp32_style()

    def record_invalid_line(self, line: str):
        """Count malformed or non-JSON lines received from the serial port."""
        self._frame_errors += 1
        self._last_error = f"Trama inválida: {line[:80]}"
        self._update_errors_label()

    def record_serial_error(self, message: str):
        """Count errors reported by QSerialPort."""
        self._serial_errors += 1
        self._last_error = message
        self._update_errors_label()
        if not self._connected:
            self._set_badge("● Error serial", "danger")
            self.label_health.setToolTip(message)

    def _check_health(self):
        """Detect data-stream heartbeat timeout while connected."""
        if not self._connected:
            return

        now = time.monotonic()
        reference = (
            self._last_packet_monotonic
            if self._last_packet_monotonic is not None
            else self._connected_since_monotonic
        )
        if reference is None:
            return

        elapsed_without_data = now - reference
        if elapsed_without_data > self.DATA_TIMEOUT_S:
            self._set_badge(f"● Sin datos ({elapsed_without_data:.1f}s)", "warning")
            hz = self._compute_hz(now)
            self.label_rate.setText(f"{hz:.1f} Hz ({self._valid_packets} pkts)")

    def _compute_hz(self, now: float) -> float:
        while (
            self._packet_timestamps
            and (now - self._packet_timestamps[0]) > self.HZ_WINDOW_S
        ):
            self._packet_timestamps.popleft()

        count = len(self._packet_timestamps)
        if count < 2:
            return float(count) / self.HZ_WINDOW_S if count == 1 else 0.0
        span = self._packet_timestamps[-1] - self._packet_timestamps[0]
        return (count - 1) / span if span > 0 else 0.0

    def _apply_sensors_style(self):
        p = get_palette(self._theme)
        weight = "bold" if self._sensors_role in ("success", "warning") else "normal"
        self.label_sensors.setStyleSheet(
            f"color: {p[self._sensors_role]}; font-weight: {weight};"
        )

    def _apply_esp32_style(self):
        p = get_palette(self._theme)
        self.label_esp32.setStyleSheet(f"color: {p[self._esp32_role]};")

    def _update_errors_label(self):
        p = get_palette(self._theme)
        self.label_errors.setText(
            f"{self._frame_errors} tramas | {self._serial_errors} serial"
        )
        self.label_errors.setToolTip(self._last_error)
        if self._serial_errors > 0:
            self.label_errors.setStyleSheet(
                f"color: {p['danger']}; font-weight: bold;"
            )
        elif self._frame_errors > 0:
            self.label_errors.setStyleSheet(
                f"color: {p['warning']}; font-weight: bold;"
            )
        else:
            self.label_errors.setStyleSheet(
                f"color: {p['text']}; font-weight: normal;"
            )

    def _set_badge(self, text: str, color_role: str):
        self._badge_text = text
        self._badge_role = color_role
        p = get_palette(self._theme)
        self.label_health.setText(text)
        self.label_health.setStyleSheet(f"color: {p[color_role]}; font-weight: bold;")
