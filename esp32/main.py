"""
MicroPython firmware for ESP32 - Power Bench (Dynamometer).

Line-delimited JSON protocol over USB serial (115200 baud):
- Inbound command (PC -> ESP32):
  {"cmd": "set_params", "mass": <float kg>, "diameter": <float m>}
- Outbound telemetry (ESP32 -> PC):
  {
    "rpm1": <float>,         # Motor 1 speed in RPM
    "power1": <float>,       # Estimated inertial power in Watts
    "pulses1": <int>,        # Hall sensor pulses counted in the last interval
    "dt_ms": <float>,        # Actual sampling interval in ms
    "adc_pot": <int>,        # Raw potentiometer ADC reading (0-65535)
    "pwm_duty": <int>,       # Current motor PWM duty cycle (0-65535)
    "mem_free": <int>,       # Free ESP32 RAM in bytes
    "uptime_ms": <int>       # Uptime since boot in ms
  }
"""

import gc
import sys
import select
import json
import time
import math
import machine
from machine import Pin, Timer, PWM, ADC
import micropython

# Reserve emergency memory buffer for exceptions inside MicroPython IRQs
micropython.alloc_emergency_exception_buf(100)

# ==========================================
# 1. HARDWARE CONFIGURATION (PINS)
# ==========================================
# Motor PWM output
pwm_frequency_hz = 1000
pwm_duty_cycle = 0
motor_pwm = PWM(Pin(0), pwm_frequency_hz)
motor_pwm.duty_u16(pwm_duty_cycle)

# H-bridge motor direction pins
pin_in1 = Pin(2, Pin.OUT)
pin_in2 = Pin(4, Pin.OUT)
pin_in1.value(1)
pin_in2.value(0)

# Hall effect speed sensor (Motor 1)
pin_sensor1 = Pin(18, Pin.IN)

# Speed-control potentiometer ADC input
potentiometer_adc = ADC(Pin(39))
potentiometer_adc.atten(ADC.ATTN_11DB)

# ==========================================
# 2. GLOBAL VARIABLES & STATE
# ==========================================
# Interrupt-driven pulse counter
motor1_pulses = 0

# Last pulse timestamp for ultra-fast debounce filtering (microseconds)
last_pulse1_us = 0
MIN_PULSE_INTERVAL_US = 50  # Ignore pulses faster than 50 us

# Mutable mechanical bench parameters (defaults)
flywheel_mass_kg = 20.0
flywheel_diameter_m = 0.4

# Timing and sensor constants
PULSES_PER_REV = 1
SAMPLE_INTERVAL_MS = 1000
SAMPLE_INTERVAL_S = SAMPLE_INTERVAL_MS / 1000.0

# Previous speed (v0) for rotational kinetic energy delta
prev_rpm1 = 0.0

# Super-loop calculation flag
calculate_flag = False

# Pre-bound time functions for minimal IRQ latency
ticks_us = time.ticks_us
ticks_diff = time.ticks_diff

# Timestamp of the previous calculation cycle (microseconds)
last_calc_us = ticks_us()


# ==========================================
# 3. INTERRUPTS (IRQs) & TIMERS
# ==========================================
def count_pulse1(pin):
    global motor1_pulses, last_pulse1_us
    now = ticks_us()
    if ticks_diff(now, last_pulse1_us) > MIN_PULSE_INTERVAL_US:
        motor1_pulses += 1
        last_pulse1_us = now


# Trigger on falling edge (when magnet/slot passes the Hall sensor)
pin_sensor1.irq(trigger=Pin.IRQ_FALLING, handler=count_pulse1)


def flag_for_calculation(timer):
    """Hardware timer callback: only sets a flag, never blocks or allocates."""
    global calculate_flag
    calculate_flag = True


# ==========================================
# 4. PHYSICS & POWER CALCULATION
# ==========================================
def calculate_power(final_rpm, initial_rpm, dt_s):
    """
    Compute rotational inertial power:
      P = (1/2 * J * (w_f^2 - w_0^2)) / dt
    where J = 1/8 * m * D^2 and w = (2 * pi * RPM) / 60.
    Simplified form:
      P = [ m * D^2 * pi^2 * (Vf^2 - Vo^2) ] / [ 14400 * dt ]
    Returns a negative value when decelerating (final_rpm < initial_rpm).
    """
    if dt_s <= 0:
        return 0.0
    numerator = (
        flywheel_mass_kg
        * (flywheel_diameter_m**2)
        * (math.pi**2)
        * ((final_rpm**2) - (initial_rpm**2))
    )
    denominator = 14400.0 * dt_s
    return numerator / denominator


# ==========================================
# 5. MAIN SUPER-LOOP
# ==========================================
# Configure non-blocking USB stdin poller for incoming PC commands
poller = select.poll()
poller.register(sys.stdin, select.POLLIN)

# Start periodic hardware timer (1 second)
calc_timer = Timer(0)
calc_timer.init(
    period=SAMPLE_INTERVAL_MS,
    mode=Timer.PERIODIC,
    callback=flag_for_calculation,
)

try:
    while True:
        # --- A. LISTEN FOR COMMANDS FROM PC ---
        events = poller.poll(0)
        if events:
            line = sys.stdin.readline().strip()
            try:
                command = json.loads(line)
                if command.get("cmd") == "set_params":
                    flywheel_mass_kg = float(
                        command.get("mass", flywheel_mass_kg)
                    )
                    flywheel_diameter_m = float(
                        command.get("diameter", flywheel_diameter_m)
                    )
                    # PULSES_PER_REV = max(1, int(command.get("pulses_per_rev", PULSES_PER_REV)))
            except ValueError:
                # Ignore malformed or noisy serial input
                pass

        pwm_duty_cycle = potentiometer_adc.read_u16()  # 0-65535 range
        motor_pwm.duty_u16(pwm_duty_cycle)

        # --- B. COMPUTE TELEMETRY & SEND JSON ---
        if calculate_flag:
            now_calc_us = ticks_us()
            dt_s = ticks_diff(now_calc_us, last_calc_us) / 1000000.0
            last_calc_us = now_calc_us

            # Guard against division by zero on abnormally small dt
            if dt_s < 0.001:
                dt_s = SAMPLE_INTERVAL_S

            # 1. Atomically snapshot and reset pulse counter with IRQs disabled
            irq_state = machine.disable_irq()
            pulses = motor1_pulses
            motor1_pulses = 0
            machine.enable_irq(irq_state)

            # 2. Compute current speed in RPM: (pulses / pulses_per_rev) * (60 / dt_s)
            current_rpm1 = (pulses / PULSES_PER_REV) * (60.0 / dt_s)

            # 3. Compute inertial power in Watts
            power1 = calculate_power(current_rpm1, prev_rpm1, dt_s)

            # 4. Update previous speed for next delta cycle
            prev_rpm1 = current_rpm1

            # 5. Build and transmit telemetry JSON line to PC
            telemetry = {
                "rpm1": current_rpm1,
                "power1": power1,
                "pulses1": pulses,
                "dt_ms": round(dt_s * 1000.0, 1),
                "adc_pot": pwm_duty_cycle,
                "pwm_duty": motor_pwm.duty_u16(),
                "mem_free": gc.mem_free(),
                "uptime_ms": time.ticks_ms(),
            }
            print(json.dumps(telemetry))

            # 6. Clear calculation flag
            calculate_flag = False

        # Brief yield for ESP32 CPU
        time.sleep_ms(5)

except KeyboardInterrupt:
    # Cleanly deinitialize timer when stopped via Ctrl+C during debugging
    calc_timer.deinit()
