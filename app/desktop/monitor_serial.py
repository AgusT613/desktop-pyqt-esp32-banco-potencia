from PyQt6.QtCore import pyqtSignal, QThread
import json
import serial


class MonitorSerial(QThread):
    datos_recibidos = pyqtSignal(dict)

    def __init__(self, puerto: str, baudrate: int):
        super().__init__()
        self.puerto = puerto
        self.baudrate = baudrate
        self.corriendo = True
        self.conexion = None

    def run(self):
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
                    self.datos_recibidos.emit(datos_json)
                except json.JSONDecodeError, UnicodeDecodeError:
                    pass

    def detener(self):
        self.corriendo = False
        if self.conexion and self.conexion.is_open:
            self.conexion.close()
        self.wait()
