import sys
import select
import json
import time
import math
import machine
from machine import Pin, Timer

# ==========================================
# 1. CONFIGURACIÓN DE HARDWARE (PINES)
# ==========================================
# p0 = Pin(0, Pin.OUT)  # Pin de la placa para pruebas
# GPIO 18 y 19 con resistencias Pull-Up internas
pin_sensor1 = Pin(18, Pin.IN, Pin.PULL_UP)
pin_sensor2 = Pin(19, Pin.IN, Pin.PULL_UP)

# ==========================================
# 2. VARIABLES GLOBALES Y ESTADOS
# ==========================================
# Contadores de pulsos controlados por interrupciones
pulsos_motor1 = 0
pulsos_motor2 = 0

# Parámetros mecánicos mutables (valores por defecto)
masa_kg = 20.0
diametro_m = 0.4

# Constantes de tiempo y motor
PULSOS_REV = 1
INTERVALO_MS = 1000  # Tiempo de muestreo (t) en milisegundos
TIEMPO_SEG = INTERVALO_MS / 1000.0  # t en segundos

# Estado anterior (Vo) para el cálculo del delta de energía
rpm1_anterior = 0.0
rpm2_anterior = 0.0

# Banderas del Super-Loop
flag_calcular = False


# ==========================================
# 3. INTERRUPCIONES (IRQs) Y TIMERS
# ==========================================
def contar_pulso1(pin):
    global pulsos_motor1
    pulsos_motor1 += 1


def contar_pulso2(pin):
    global pulsos_motor2
    pulsos_motor2 += 1


# Configuramos la detección en el flanco de bajada (cuando pasa el imán)
pin_sensor1.irq(trigger=Pin.IRQ_FALLING, handler=contar_pulso1)
pin_sensor2.irq(trigger=Pin.IRQ_FALLING, handler=contar_pulso2)


def marcar_para_calculo(timer):
    """Callback del Timer: Solo levanta la bandera, no bloquea nada."""
    global flag_calcular
    flag_calcular = True


# ==========================================
# 4. LÓGICA MATEMÁTICA
# ==========================================
def calcular_potencia(v_final, v_inicial):
    """
    Aplica la fórmula de potencia inercial rotacional.
    Devuelve un valor negativo si v_final < v_inicial (frenado/pérdida).
    """
    numerador = (
        masa_kg * (diametro_m**2) * (math.pi**2) * ((v_final**2) - (v_inicial**2))
    )
    denominador = 14400 * TIEMPO_SEG
    return numerador / denominador


# ==========================================
# 5. BUCLE PRINCIPAL (SUPER-LOOP)
# ==========================================
# Configuramos el poller para leer el puerto USB de forma asíncrona
poller = select.poll()
poller.register(sys.stdin, select.POLLIN)

# Arrancamos el temporizador por hardware (1 segundo)
timer_calculo = Timer(0)
timer_calculo.init(
    period=INTERVALO_MS, mode=Timer.PERIODIC, callback=marcar_para_calculo
)

try:
    while True:
        print("Bucle ESP32 Micropython")
        # --- A. ESCUCHAR COMANDOS DESDE LA PC ---
        eventos = poller.poll(0)
        if eventos:
            # Leemos la línea que entró por el cable USB
            linea = sys.stdin.readline().strip()
            try:
                comando = json.loads(linea)
                if comando.get("cmd") == "set_params":
                    # Actualizamos masa y diámetro con los nuevos datos
                    masa_kg = float(comando.get("masa", masa_kg))
                    diametro_m = float(comando.get("diametro", diametro_m))
            except ValueError:
                # Si llega basura en el serial o caracteres raros, lo ignoramos
                pass

        # --- B. EJECUTAR CÁLCULOS (1 vez por segundo) ---
        if flag_calcular:
            # 1. Congelar IRQs momentáneamente para leer contadores sin corrupción
            estado_irq = machine.disable_irq()
            p1 = pulsos_motor1
            p2 = pulsos_motor2
            pulsos_motor1 = 0
            pulsos_motor2 = 0
            machine.enable_irq(estado_irq)

            # 2. Calcular Velocidad Final (Vf) en RPM
            rpm1_actual = (p1 / PULSOS_REV) * (60.0 / TIEMPO_SEG)
            rpm2_actual = (p2 / PULSOS_REV) * (60.0 / TIEMPO_SEG)

            # 3. Calcular Potencia
            potencia1 = calcular_potencia(rpm1_actual, rpm1_anterior)
            potencia2 = calcular_potencia(rpm2_actual, rpm2_anterior)

            # 4. Actualizar estado (Vf se convierte en el Vo del próximo ciclo)
            rpm1_anterior = rpm1_actual
            rpm2_anterior = rpm2_actual

            # 5. Construir y enviar la trama JSON a la PC
            datos = {
                "rpm1": rpm1_actual,
                "pot1": potencia1,
                "rpm2": rpm2_actual,
                "pot2": potencia2,
            }
            print(json.dumps(datos))

            # 6. Bajar la bandera
            flag_calcular = False

        # Pequeño respiro para evitar sobrecalentamiento del CPU del ESP32
        time.sleep(0.01)

except KeyboardInterrupt:
    # Capturamos el Ctrl+C en caso de que necesites frenar el script para depurar
    timer_calculo.deinit()
