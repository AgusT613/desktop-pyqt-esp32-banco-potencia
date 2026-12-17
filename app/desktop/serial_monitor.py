"""
Asynchronous QSerialPort monitor for line-delimited JSON communication.

Expected JSON schema (coordinated with esp32/main.py):
- Outbound command (PC -> ESP32):
  {"cmd": "set_params", "mass": <float kg>, "diameter": <float m>}
- Inbound telemetry (ESP32 -> PC):
  {
    "rpm1": <float>,         # Required: motor 1 speed in RPM
    "power1": <float>,       # Required: estimated inertial power in Watts
    "pulses1": <int>,        # Optional: Hall sensor pulses in the last interval
    "dt_ms": <float>,        # Optional: actual sampling interval in ms
    "adc_pot": <int>,        # Optional: raw potentiometer ADC reading (0-65535)
    "pwm_duty": <int>,       # Optional: current motor PWM duty cycle (0-65535)
    "mem_free": <int>,       # Optional: ESP32 free RAM in bytes
    "uptime_ms": <int>       # Optional: ESP32 uptime in ms
  }
"""

import json
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot
from PyQt6.QtSerialPort import QSerialPort, QSerialPortInfo


class SerialMonitor(QObject):
    data_received = pyqtSignal(dict)
    invalid_line = pyqtSignal(str)
    error_occurred = pyqtSignal(str)
    state_changed = pyqtSignal(bool, str)

    def __init__(self, port: str = "COM3", baudrate: int = 115200, parent=None):
        super().__init__(parent)
        self.port_name = port
        self.baudrate = baudrate
        self._buffer = ""
        self._opening = False

        self.serial = QSerialPort(self)
        if self.port_name:
            self.serial.setPortName(self.port_name)
        self.serial.setBaudRate(self.baudrate)

        self.serial.readyRead.connect(self._on_ready_read)
        self.serial.errorOccurred.connect(self._on_error_occurred)

    def configure(self, port: str, baudrate: int):
        """Update serial port and baudrate, closing any currently open connection first."""
        if self.serial.isOpen():
            self.stop()

        self.port_name = port.strip()
        self.baudrate = int(baudrate)
        self._buffer = ""

        self.serial.setPortName(self.port_name)
        self.serial.setBaudRate(self.baudrate)

    def is_connected(self) -> bool:
        """Return True if the serial port is currently open."""
        return self.serial.isOpen()

    def start(self):
        """Open the serial connection using the configured settings."""
        self.connect_port()

    def connect_port(self) -> bool:
        """Open the serial port with the configured port name and baudrate."""
        if not self.port_name:
            error_msg = "No se seleccionó ningún puerto serial."
            print("Serial connection failed: no port selected.")
            self.error_occurred.emit(error_msg)
            self.state_changed.emit(False, error_msg)
            return False

        if not self.serial.isOpen():
            self._buffer = ""
            self._opening = True
            opened = self.serial.open(QSerialPort.OpenModeFlag.ReadWrite)
            self._opening = False

            if opened:
                # Release DTR and RTS so the USB-UART bridge does not hold GPIO 0 low
                # TODO: Evaluate moving motor_pwm off GPIO 0 to avoid strap-pin interaction
                self.serial.setDataTerminalReady(False)
                self.serial.setRequestToSend(False)
                status_msg = f"Conectado a {self.port_name} ({self.baudrate} baudios)"
                print(f"Connected to {self.port_name} at {self.baudrate} baud.")
                self.state_changed.emit(True, status_msg)
                return True

            error_msg = (
                f"Error abriendo puerto {self.port_name}: {self.serial.errorString()}"
            )
            print(f"Failed to open {self.port_name}: {self.serial.errorString()}")
            self.error_occurred.emit(error_msg)
            self.state_changed.emit(False, error_msg)
            return False

        return True

    @pyqtSlot()
    def _on_ready_read(self):
        """Buffer incoming serial data non-blockingly and emit parsed JSON objects."""
        chunk = self.serial.readAll().data().decode("utf-8", errors="ignore")
        self._buffer += chunk

        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            line = line.strip()
            if not line:
                continue

            try:
                payload = json.loads(line)
                if isinstance(payload, dict):
                    self.data_received.emit(payload)
                else:
                    self.invalid_line.emit(line)
            except json.JSONDecodeError:
                self.invalid_line.emit(line)
                continue

    @pyqtSlot(QSerialPort.SerialPortError)
    def _on_error_occurred(self, error: QSerialPort.SerialPortError):
        """Handle asynchronous errors reported by QSerialPort."""
        if error == QSerialPort.SerialPortError.NoError or self._opening:
            return

        error_msg = f"Error serial ({self.port_name}): {self.serial.errorString()}"
        print(f"QSerialPort error [{error}]: {self.serial.errorString()}")
        if error == QSerialPort.SerialPortError.ResourceError and self.serial.isOpen():
            self.serial.close()
            self._buffer = ""
            self.state_changed.emit(False, error_msg)
        self.error_occurred.emit(error_msg)

    def send_command(self, command: dict):
        """Serialize and write a JSON command line to the ESP32."""
        if self.serial.isOpen():
            try:
                payload = json.dumps(command) + "\n"
                self.serial.write(payload.encode("utf-8"))
            except Exception as exc:
                print(f"Error sending serial command: {exc}")

    def stop(self):
        """Close the serial port if currently open."""
        if self.serial.isOpen():
            self.serial.close()
            self._buffer = ""
            print("Serial port closed.")
            self.state_changed.emit(False, "Desconectado")

    @staticmethod
    def get_available_ports() -> list[str]:
        """Return a list of all available serial port names."""
        return [port.portName() for port in QSerialPortInfo.availablePorts()]

    @staticmethod
    def get_port_info() -> list[tuple[str, str]]:
        """Return (port_name, description) pairs for all available serial ports."""
        return [
            (port.portName(), port.description())
            for port in QSerialPortInfo.availablePorts()
        ]
