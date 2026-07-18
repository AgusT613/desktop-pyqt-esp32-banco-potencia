import serial
import json
from PyQt6.QtCore import QThread, pyqtSignal


class MonitorSerial(QThread):
    """
    QThread especializado. En lugar de modificar variables globales,
    emite una 'Señal' estructurada cada vez que parsea un JSON válido.
    """

    # Definimos la señal que transportará un diccionario (los datos del ESP32)
    datos_recibidos = pyqtSignal(dict)

    def __init__(self, puerto: str, baudrate: int):
        super().__init__()
        self.puerto = puerto
        self.baudrate = baudrate
        self.corriendo = True
        self.conexion = None

    def run(self):
        """Este método se ejecuta en un núcleo/hilo separado al invocar .start()"""
        try:
            self.conexion = serial.Serial(self.puerto, self.baudrate, timeout=1)
            print(f"Conectado exitosamente a {self.puerto}")
        except serial.SerialException as e:
            print(f"Error abriendo puerto: {e}")
            return

        while self.corriendo:
            if self.conexion.in_waiting > 0:
                try:
                    linea = self.conexion.readline().decode("utf-8").strip()
                    datos_json = json.loads(linea)

                    # Emitimos el evento a través del bus de Qt.
                    # Esto es "Thread-Safe" automáticamente.
                    self.datos_recibidos.emit(datos_json)

                except json.JSONDecodeError, UnicodeDecodeError:
                    pass

    def detener(self):
        self.corriendo = False
        if self.conexion and self.conexion.is_open:
            self.conexion.close()
        self.wait()  # Esperamos a que el hilo termine de forma limpia
