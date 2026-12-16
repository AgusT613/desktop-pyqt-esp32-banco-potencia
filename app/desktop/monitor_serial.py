"""
Monitor serial asíncrono basado en QSerialPort para comunicación JSON por líneas.

Esquema JSON esperado (coordinado con esp32/main.py):
- Salida hacia ESP32 (PC -> ESP32):
  {"cmd": "set_params", "masa": <float kg>, "diametro": <float m>}
- Entrada desde ESP32 (ESP32 -> PC):
  {
    "rpm1": <float>,         # Requerido: velocidad en RPM
    "pot1": <float>,         # Requerido: potencia inercial en W
    "pulsos1": <int>,        # Opcional: pulsos del sensor Hall en el intervalo
    "dt_ms": <float>,        # Opcional: intervalo real de muestreo (ms)
    "adc_pot": <int>,        # Opcional: lectura ADC del potenciómetro (0-65535)
    "pwm_duty": <int>,       # Opcional: duty PWM del motor (0-65535)
    "mem_free": <int>,       # Opcional: RAM libre del ESP32 (bytes)
    "uptime_ms": <int>       # Opcional: tiempo encendido del ESP32 (ms)
  }
"""

import json
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot
from PyQt6.QtSerialPort import QSerialPort, QSerialPortInfo


class MonitorSerial(QObject):
    datos_recibidos = pyqtSignal(dict)
    linea_invalida = pyqtSignal(str)
    error_ocurrido = pyqtSignal(str)
    estado_cambiado = pyqtSignal(bool, str)

    def __init__(self, puerto: str = "COM3", baudrate: int = 115200, parent=None):
        super().__init__(parent)
        self.puerto_nombre = puerto
        self.baudrate = baudrate
        self._buffer = ""
        self._abriendo = False

        self.serial = QSerialPort(self)
        if self.puerto_nombre:
            self.serial.setPortName(self.puerto_nombre)
        self.serial.setBaudRate(self.baudrate)

        # Conectar señales de QSerialPort
        self.serial.readyRead.connect(self._on_ready_read)
        self.serial.errorOccurred.connect(self._on_error_occurred)

    def configurar(self, puerto: str, baudrate: int):
        """Actualiza puerto y baudrate cerrando primero cualquier conexión abierta."""
        if self.serial.isOpen():
            self.detener()

        self.puerto_nombre = puerto.strip()
        self.baudrate = int(baudrate)
        self._buffer = ""

        self.serial.setPortName(self.puerto_nombre)
        self.serial.setBaudRate(self.baudrate)

    def esta_conectado(self) -> bool:
        """Indica si el puerto serial se encuentra actualmente abierto."""
        return self.serial.isOpen()

    def start(self):
        """Método de inicio compatible con el flujo anterior."""
        self.conectar()

    def conectar(self) -> bool:
        """Abre la conexión serial con el puerto y baudrate configurados."""
        if not self.puerto_nombre:
            error_msg = "No se seleccionó ningún puerto serial."
            print(error_msg)
            self.error_ocurrido.emit(error_msg)
            self.estado_cambiado.emit(False, error_msg)
            return False

        if not self.serial.isOpen():
            self._buffer = ""
            self._abriendo = True
            abierto = self.serial.open(QSerialPort.OpenModeFlag.ReadWrite)
            self._abriendo = False

            if abierto:
                # Liberar DTR y RTS para evitar que el chip USB-UART mantenga forzado a GND el pin GPIO 0
                # TODO: Ver si cambiando a otro GPIO distinto del GPIO 0 se soluciona
                self.serial.setDataTerminalReady(False)
                self.serial.setRequestToSend(False)
                msg = f"Conectado a {self.puerto_nombre} ({self.baudrate} baudios)"
                print(msg)
                self.estado_cambiado.emit(True, msg)
                return True
            else:
                error_msg = f"Error abriendo puerto {self.puerto_nombre}: {self.serial.errorString()}"
                print(error_msg)
                self.error_ocurrido.emit(error_msg)
                self.estado_cambiado.emit(False, error_msg)
                return False
        return True

    @pyqtSlot()
    def _on_ready_read(self):
        """Escucha eventos de recepción de datos y acumula en buffer sin bloquear."""
        datos = self.serial.readAll().data().decode("utf-8", errors="ignore")
        self._buffer += datos

        while "\n" in self._buffer:
            linea, self._buffer = self._buffer.split("\n", 1)
            linea = linea.strip()
            if not linea:
                continue

            try:
                datos_json = json.loads(linea)
                if isinstance(datos_json, dict):
                    self.datos_recibidos.emit(datos_json)
                else:
                    self.linea_invalida.emit(linea)
            except json.JSONDecodeError:
                self.linea_invalida.emit(linea)
                continue

    @pyqtSlot(QSerialPort.SerialPortError)
    def _on_error_occurred(self, error: QSerialPort.SerialPortError):
        """Maneja errores reportados por QSerialPort."""
        if error == QSerialPort.SerialPortError.NoError or self._abriendo:
            return

        error_msg = f"Error serial ({self.puerto_nombre}): {self.serial.errorString()}"
        print(f"QSerialPort error [{error}]: {self.serial.errorString()}")
        if error == QSerialPort.SerialPortError.ResourceError and self.serial.isOpen():
            self.serial.close()
            self._buffer = ""
            self.estado_cambiado.emit(False, error_msg)
        self.error_ocurrido.emit(error_msg)

    def enviar_comando(self, comando_dict: dict):
        """Escribe datos formateados como JSON hacia el ESP32."""
        if self.serial.isOpen():
            try:
                payload = json.dumps(comando_dict) + "\n"
                self.serial.write(payload.encode("utf-8"))
            except Exception as e:
                print(f"Error enviando datos: {e}")

    def detener(self):
        """Cierra la conexión serial."""
        if self.serial.isOpen():
            self.serial.close()
            self._buffer = ""
            print("Puerto serial cerrado.")
            self.estado_cambiado.emit(False, "Desconectado")

    @staticmethod
    def obtener_puertos_disponibles() -> list[str]:
        """Devuelve una lista con los nombres de todos los puertos seriales disponibles."""
        return [port.portName() for port in QSerialPortInfo.availablePorts()]

    @staticmethod
    def obtener_info_puertos() -> list[tuple[str, str]]:
        """Devuelve pares (nombre_puerto, descripcion) de los puertos disponibles."""
        return [
            (port.portName(), port.description())
            for port in QSerialPortInfo.availablePorts()
        ]
