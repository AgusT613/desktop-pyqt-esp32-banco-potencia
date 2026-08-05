import time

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
        """Hilo de lectura: escucha al ESP32 sin bloquear la interfaz."""
        try:
            self.conexion = serial.Serial(self.puerto, self.baudrate, timeout=1)
            print(f"Conectado exitosamente a {self.puerto}")
        except serial.SerialException as e:
            print(f"Error abriendo puerto: {e}")
            return

        while self.corriendo:
            if self.conexion.in_waiting <= 0:
                time.sleep(0.005)
                continue

            ultimo_dato = None

            while self.corriendo and self.conexion.in_waiting > 0:
                try:
                    linea = (
                        self.conexion.readline()
                        .decode("utf-8", errors="ignore")
                        .strip()
                    )
                    if not linea:
                        continue

                    ultimo_dato = json.loads(linea)
                except json.JSONDecodeError, UnicodeDecodeError:
                    continue

            if ultimo_dato is not None:
                self.datos_recibidos.emit(ultimo_dato)

    def enviar_comando(self, comando_dict: dict):
        """Escribe datos hacia el ESP32."""
        if self.conexion and self.conexion.is_open:
            try:
                payload = json.dumps(comando_dict) + "\n"
                self.conexion.write(payload.encode("utf-8"))
                self.conexion.flush()
            except serial.SerialException as e:
                print(f"Error enviando datos: {e}")

    def detener(self):
        self.corriendo = False
        if self.conexion and self.conexion.is_open:
            self.conexion.close()
        self.wait()
