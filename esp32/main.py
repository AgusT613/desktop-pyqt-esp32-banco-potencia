import sys
import select
import json
import time
import math
import machine
from machine import Pin, Timer, PWM, ADC
import micropython

# Reserva de memoria de emergencia para excepciones en IRQs de MicroPython
micropython.alloc_emergency_exception_buf(100)

# ==========================================
# 1. CONFIGURACIÓN DE HARDWARE (PINES)
# ==========================================
# Configuracion PWM
frecuencia = 1000  # Hz
duty_cicle = 0  # duty_cycle
motor_pwm = PWM(Pin(0), frecuencia)
motor_pwm.duty_u16(duty_cicle)
pin_in1 = Pin(2, Pin.OUT)
pin_in2 = Pin(4, Pin.OUT)
# Dirección de giro del motor
pin_in1.value(1)
pin_in2.value(0)
# Sensor Efecto Hall
pin_sensor1 = Pin(18, Pin.IN)
# ADC Potenciometro
potenciometro_adc = ADC(Pin(39))
potenciometro_adc.atten(ADC.ATTN_11DB)

# ==========================================
# 2. VARIABLES GLOBALES Y ESTADOS
# ==========================================
# Contadores de pulsos controlados por interrupciones
pulsos_motor1 = 0
# Tiempos de último pulso para filtrado/antirrebote (microsegundos)
ultimo_pulso1_us = 0
MIN_INTERVALO_US = 50  # Ignora pulsos a <50us (antirrebote ultrarrápido)
# Parámetros mecánicos mutables (valores por defecto)
masa_kg = 20.0
diametro_m = 0.4
# Constantes de tiempo y motor
PULSOS_REV = 1
INTERVALO_MS = 1000  # Tiempo de muestreo (t) en milisegundos
TIEMPO_SEG = INTERVALO_MS / 1000.0  # t en segundos
# Estado anterior (Vo) para el cálculo del delta de energía
rpm1_anterior = 0.0
# Banderas del Super-Loop
flag_calcular = False
# Pre-búsqueda de funciones de tiempo para máxima velocidad en IRQs
ticks_us = time.ticks_us
ticks_diff = time.ticks_diff
# Estado de tiempo del último cálculo (microsegundos)
ultimo_calculo_us = ticks_us()


# ==========================================
# 3. INTERRUPCIONES (IRQs) Y TIMERS
# ==========================================
def contar_pulso1(pin):
    global pulsos_motor1, ultimo_pulso1_us
    ahora = ticks_us()
    if ticks_diff(ahora, ultimo_pulso1_us) > MIN_INTERVALO_US:
        pulsos_motor1 += 1
        ultimo_pulso1_us = ahora


# Configuramos la detección en el flanco de bajada (cuando pasa el imán o ranura)
pin_sensor1.irq(trigger=Pin.IRQ_FALLING, handler=contar_pulso1)


def marcar_para_calculo(timer):
    """Callback del Timer: Solo levanta la bandera, no bloquea nada."""
    global flag_calcular
    flag_calcular = True


# ==========================================
# 4. LÓGICA MATEMÁTICA
# ==========================================
def calcular_potencia(v_final, v_inicial, dt_seg):
    """
    Aplica la fórmula de potencia inercial rotacional:
    P = (1/2 * J * (w_f^2 - w_0^2)) / dt
    donde J = 1/8 * m * D^2, w = (2 * pi * RPM) / 60
    Resulta en: P = [ m * D^2 * pi^2 * (Vf^2 - Vo^2) ] / [ 14400 * dt ]
    Devuelve un valor negativo si v_final < v_inicial (frenado/pérdida).
    """
    if dt_seg <= 0:
        return 0.0
    numerador = (
        masa_kg * (diametro_m**2) * (math.pi**2) * ((v_final**2) - (v_inicial**2))
    )
    denominador = 14400.0 * dt_seg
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
        # --- A. ESCUCHAR COMANDOS DESDE LA PC ---
        eventos = poller.poll(0)
        if eventos:
            # Leemos la línea que entró por el cable USB
            linea = sys.stdin.readline().strip()
            try:
                comando = json.loads(linea)
                if comando.get("cmd") == "set_params":
                    # Actualizamos masa, diámetro y pulsos por revolución
                    masa_kg = float(comando.get("masa", masa_kg))
                    diametro_m = float(comando.get("diametro", diametro_m))
                    # PULSOS_REV = max(1, int(comando.get("pulsos_rev", PULSOS_REV)))
            except ValueError:
                # Si llega basura en el serial o caracteres raros, lo ignoramos
                pass

        duty_cicle = potenciometro_adc.read_u16()  # rango de 0-65535
        motor_pwm.duty_u16(duty_cicle)

        # --- B. EJECUTAR CÁLCULOS ---
        if flag_calcular:
            ahora_calculo_us = ticks_us()
            dt_seg = ticks_diff(ahora_calculo_us, ultimo_calculo_us) / 1000000.0
            ultimo_calculo_us = ahora_calculo_us

            # Evitar división por cero si dt es anormalmente pequeño
            if dt_seg < 0.001:
                dt_seg = TIEMPO_SEG

            # 1. Congelar IRQs momentáneamente para leer contadores sin corrupción
            estado_irq = machine.disable_irq()
            p1 = pulsos_motor1
            pulsos_motor1 = 0
            machine.enable_irq(estado_irq)

            # 2. Calcular Velocidad Final (Vf) en RPM: (pulsos / pulsos_rev) * (60 / dt_seg)
            rpm1_actual = (p1 / PULSOS_REV) * (60.0 / dt_seg)

            # 3. Calcular Potencia inercial (W)
            potencia1 = calcular_potencia(rpm1_actual, rpm1_anterior, dt_seg)

            # 4. Actualizar estado (Vf se convierte en el Vo del próximo ciclo)
            rpm1_anterior = rpm1_actual

            # 5. Construir y enviar la trama JSON a la PC
            datos = {
                "rpm1": rpm1_actual,
                "pot1": potencia1,
                # "adc_potenciometro": duty_cicle,
                # "pwm_motor": motor_pwm.duty_u16(),
            }
            print(json.dumps(datos))

            # 6. Bajar la bandera
            flag_calcular = False

        # Pequeño respiro para el CPU del ESP32
        time.sleep_ms(5)

except KeyboardInterrupt:
    # Capturamos el Ctrl+C en caso de que necesites frenar el script para depurar
    timer_calculo.deinit()
