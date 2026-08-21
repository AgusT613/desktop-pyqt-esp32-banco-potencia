import json
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot
from PyQt6.QtSerialPort import QSerialPort, QSerialPortInfo


class MonitorSerial(QObject):
    datos_recibidos = pyqtSignal(dict)
    error_ocurrido = pyqtSignal(str)

    def __init__(self, puerto: str = "COM3", baudrate: int = 115200, parent=None):
        super().__init__(parent)
        self.puerto_nombre = puerto
        self.baudrate = baudrate
        self._buffer = ""

        self.serial = QSerialPort(self)
        self.serial.setPortName(self.puerto_nombre)
        self.serial.setBaudRate(self.baudrate)

        # Conectar señales de QSerialPort
        self.serial.readyRead.connect(self._on_ready_read)
        self.serial.errorOccurred.connect(self._on_error_occurred)

    def start(self):
        """Método de inicio compatible con el flujo anterior."""
        self.conectar()

    def conectar(self) -> bool:
        """Abre la conexión serial."""
        if not self.serial.isOpen():
            if self.serial.open(QSerialPort.OpenModeFlag.ReadWrite):
                # Liberar DTR y RTS para evitar que el chip USB-UART mantenga forzado a GND el pin GPIO 0
                # TODO: Ver si cambiando a otro GPIO distinto del GPIO 0 se soluciona
                self.serial.setDataTerminalReady(False)
                self.serial.setRequestToSend(False)
                print(
                    f"Conectado exitosamente a {self.puerto_nombre} mediante QSerialPort"
                )
                return True
            else:
                error_msg = f"Error abriendo puerto {self.puerto_nombre}: {self.serial.errorString()}"
                print(error_msg)
                self.error_ocurrido.emit(error_msg)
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
                self.datos_recibidos.emit(datos_json)
            except json.JSONDecodeError:
                continue

    @pyqtSlot(QSerialPort.SerialPortError)
    def _on_error_occurred(self, error: QSerialPort.SerialPortError):
        """Maneja errores reportados por QSerialPort."""
        if error != QSerialPort.SerialPortError.NoError:
            print(f"QSerialPort error [{error}]: {self.serial.errorString()}")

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
            print("Puerto serial cerrado.")

    @staticmethod
    def obtener_puertos_disponibles() -> list[str]:
        """Devuelve una lista con los nombres de todos los puertos seriales disponibles."""
        return [port.portName() for port in QSerialPortInfo.availablePorts()]
