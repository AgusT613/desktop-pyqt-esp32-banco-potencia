# Archivo que se envia a la placa de desarrollo esp32

import json
import time
from machine import Pin
import esp32

led = Pin(2, Pin.OUT)

while True:
    # Leer tus sensores (simulado) y enviarlos a la PC
    datos = {"temp": esp32.raw_temperature(), "estado_led": led.value()}
    print(json.dumps(datos))

    # Pequeña pausa para no saturar el puerto COM
    time.sleep(0.1)
