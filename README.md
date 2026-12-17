# Power Bench Dashboard (`app-pyqt`)

A desktop dynamometer / power bench (**Banco de Potencia**) application built with **PyQt6** and **PyQtGraph**, paired with **MicroPython** firmware for the **ESP32**. The ESP32 measures motor shaft speed from a Hall effect sensor, computes rotational inertial power, and streams JSON telemetry over USB serial to the desktop GUI for real-time visualization, hardware health monitoring, and CSV session analysis.

---

## Key Features

- **Serial Port & Baudrate Configuration:** Automatic serial port discovery with descriptions, live **Refrescar** port rescanning, standard baudrate presets (`9600`–`921600`, default `115200`), and explicit **Iniciar Lectura** / **Detener Lectura** controls.
- **Initialization-Only Bench Parameters:** Configure flywheel mass (`kg`) and diameter (`cm`) before starting a run (with a **Limpiar** button to reset inputs). Parameters are validated, automatically sent to the ESP32 on session start, and locked during active reading to guarantee consistent power calculations.
- **Real-Time Speed & Power Plots:** Smooth ~30 FPS PyQtGraph charts displaying live Motor 1 **RPM** and **Power (W)** alongside real-time numeric readouts.
- **Real-Time CSV Export:** Toggleable live recording (**Exportar Datos: ON/OFF**) to a user-selected destination folder (remembered across launches via `QSettings`), flushing every sample to timestamped `session_YYYYMMDD_HHMMSS.csv` files.
- **Static Graph Viewer Tab:** Dedicated **Gráfico Estático** tab to open any exported CSV file, inspect the complete run from start to finish with X-linked synchronized zoom/pan, **Restablecer Vista**, and summary statistics (duration, sample count, peak RPM, peak & average power, and bench parameters).
- **Hardware Health-Check Panel:** Dedicated **Estado del Hardware** panel showing serial connection state, 2.5-second heartbeat timeout detection, live packet rate (`Hz`) and sampling interval (`dt_ms`), Hall sensor pulses per cycle, motor PWM duty & potentiometer ADC values, ESP32 free RAM & uptime, and framing/serial error counters.
- **Light & Dark Theme Switch:** Defaults to **Light** theme with an instant top-right toggle button that switches all panels, tabs, status indicators, and PyQtGraph canvases between Light and Dark themes.

---

## System Architecture

```mermaid
flowchart LR
    subgraph ESP32["ESP32 (MicroPython - esp32/main.py)"]
        Hall["Hall Sensor (GPIO 18)\nIRQ_FALLING + 50us debounce"] --> Calc["1s Hardware Timer\nRPM & Inertial Power"]
        Pot["Potentiometer (GPIO 39)\nADC 11dB"] --> PWM["Motor PWM (GPIO 0, 1 kHz)\nIN1=GPIO 2, IN2=GPIO 4"]
        Calc --> TX["JSON Lines over USB Serial\n(115200 baud)"]
        RX["Non-blocking stdin\nset_params command"] --> Calc
    end

    subgraph Desktop["Desktop GUI (PyQt6 + PyQtGraph - app/)"]
        Serial["SerialMonitor\n(QSerialPort)"]
        App["DashboardApp\n(QTabWidget + Theme Switch)"]
        Live["Tiempo Real Tab\n(Connection, Params, Health, Live Plots)"]
        CSV["DataExporter\n(CSV Writer/Reader)"]
        Static["Gráfico Estático Tab\n(Full-Run CSV Viewer)"]

        Serial <--> App
        App --> Live
        App --> CSV
        CSV --> Static
    end

    TX --> Serial
    Serial --> RX
```

---

## Hardware Setup & Physics Model

### ESP32 Pinout ([esp32/main.py](esp32/main.py))

| ESP32 Pin | Peripheral / Mode | Configuration | Function |
| --- | --- | --- | --- |
| **GPIO 0** | `PWM` (`1000 Hz`) | Output (`duty_u16`, `0–65535`) | Motor speed PWM control |
| **GPIO 2** | `Pin.OUT` | Driven `HIGH` (`1`) | Motor driver direction `IN1` |
| **GPIO 4** | `Pin.OUT` | Driven `LOW` (`0`) | Motor driver direction `IN2` |
| **GPIO 18** | `Pin.IN` | `IRQ_FALLING` (`50 µs` debounce) | Hall effect speed sensor (Motor 1) |
| **GPIO 39** | `ADC` | `ATTN_11DB` (`read_u16`, `0–65535`) | Speed control potentiometer input |

> **Note on GPIO 0:** Because GPIO 0 is also tied to the ESP32 USB-UART auto-boot strap on many dev boards, the desktop `SerialMonitor` explicitly releases `DTR=False` and `RTS=False` immediately upon opening the serial port.

### Rotational Inertial Power Calculation

Every `1000 ms` (`SAMPLE_INTERVAL_MS`), the ESP32 snapshots the Hall sensor pulse count with interrupts briefly disabled, computes shaft speed in RPM (`PULSES_PER_REV = 1`), and estimates rotational inertial power for a solid cylindrical flywheel:

$$J = \frac{1}{8} m D^2, \qquad \omega = \frac{2\pi \cdot \text{RPM}}{60}$$

$$P = \frac{\frac{1}{2} J (\omega_f^2 - \omega_0^2)}{\Delta t} = \frac{m \cdot D^2 \cdot \pi^2 \cdot (V_f^2 - V_0^2)}{14400 \cdot \Delta t}$$

Where:
- $m$: Flywheel mass (`kg`, default `20.0`)
- $D$: Flywheel diameter (`m`, default `0.4`, entered as `cm` in the GUI)
- $V_f, V_0$: Current and previous speed (`RPM`)
- $\Delta t$: Actual elapsed interval (`s`)
- $P$: Inertial power (`W`; negative values indicate deceleration/braking losses)

---

## Requirements & Installation

- **Python:** `3.14` or newer (see [.python-version](.python-version))
- **Recommended tool:** [`uv`](https://docs.astral.sh/uv/)
- **MicroPython** flashed on the target ESP32 microcontroller

### Option 1: Using `uv` (Recommended)

```bash
uv sync
```

### Option 2: Using `pip` and `venv`

```bash
python -m venv .venv
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# Linux / macOS
source .venv/bin/activate

pip install -e .
```

Core dependencies declared in [pyproject.toml](pyproject.toml):
- `pyqt6 >= 6.11.0`
- `pyqtgraph >= 0.14.0`
- `pyserial >= 3.5`

---

## Deploying the ESP32 Firmware

Make sure MicroPython is already flashed on your ESP32, then upload [esp32/main.py](esp32/main.py) to the board as `main.py` so it runs automatically on boot.

### Using `mpremote`

```bash
mpremote connect COM3 cp esp32/main.py :main.py
mpremote connect COM3 reset
```

### Using the bundled `pyboard.py`

```bash
uv run python esp32/pyboard.py --device COM3 -f cp esp32/main.py :main.py
```

*(Replace `COM3` with your ESP32 serial port, e.g. `/dev/ttyUSB0` on Linux or `/dev/cu.usbserial-*` on macOS. Close any serial tool before launching the desktop GUI.)*

---

## Running & Using the Desktop Application

Launch the application from the repository root:

```bash
uv run python app/main.py
```

*(Or with an activated virtual environment: `python app/main.py`.)*

### Quick Workflow

1. **Select Serial Port & Baudrate (`Conexión y Control Serial`):**
   - Pick your ESP32 port from **Puerto** (click **Refrescar** if you plug it in after launch) and verify **Baudrate** is set to `115200`.
2. **Set Flywheel Parameters (`Parámetros del Banco de Potencia`):**
   - Enter **Peso volante (kg)** and **Diámetro volante (cm)** (defaults: `20` kg and `40` cm; use comma `,` for decimals, e.g., `20,5`). Click **Limpiar** to clear both fields.
   - Parameters are automatically sent to the ESP32 when you start reading and remain locked during the session.
3. **Optional — Enable Real-Time CSV Export:**
   - Click **Carpeta...** to pick where CSV sessions will be saved (remembered automatically across restarts).
   - Toggle **Exportar Datos: ON** before or during a reading session.
4. **Start & Monitor (`Tiempo Real` tab):**
   - Click **Iniciar Lectura** to connect, initialize bench parameters on the ESP32, and stream live **RPM** and **Power (W)** curves.
   - Watch **Estado del Hardware** for link health (`● Saludable (Recibiendo OK)`), effective sample rate (`Hz`), Hall pulses, PWM/ADC readout, ESP32 free RAM, uptime, and error counts.
   - Click **Detener Lectura** when finished. If export was active, a confirmation dialog reports the saved `session_YYYYMMDD_HHMMSS.csv` filename and sample count.
5. **Inspect Full Runs (`Gráfico Estático` tab):**
   - Switch to **Gráfico Estático**, click **Cargar Archivo CSV**, and open any saved `session_*.csv`.
   - Zoom or pan either plot (both X axes stay synchronized), review summary statistics, or click **Restablecer Vista** to see the entire run from start to finish.
6. **Switch Theme:**
   - The app opens in **Light** theme by default. Click the top-right **Tema: Claro (Cambiar a Oscuro)** button at any time to toggle between Light and Dark modes.

---

## Serial & CSV Data Formats

### Serial JSON Protocol (`115200` baud, one JSON object per line)

- **PC → ESP32 (`set_params`):**
  ```json
  {"cmd": "set_params", "mass": 20.0, "diameter": 0.4}
  ```
- **ESP32 → PC (Telemetry):**
  ```json
  {
    "rpm1": 120.0,
    "power1": 15.42,
    "pulses1": 2,
    "dt_ms": 1000.2,
    "adc_pot": 32768,
    "pwm_duty": 32768,
    "mem_free": 112384,
    "uptime_ms": 45120
  }
  ```

### Exported CSV Format (`session_YYYYMMDD_HHMMSS.csv`)

```csv
timestamp_iso,elapsed_s,rpm1,power1,mass_kg,diameter_cm
2026-12-17T19:00:01.125,1.002,120.000,15.420,20.0000,40.0000
```

---

## Project Structure

```text
app-pyqt/
├── app/
│   ├── main.py                         # Desktop application entry point
│   └── desktop/
│       ├── app.py                      # Main window, tabs, theme & session orchestration
│       ├── connection_panel.py         # Serial port/baudrate, Start/Stop & export controls
│       ├── parameters_form.py          # Init-only flywheel mass & diameter form
│       ├── hardware_status_panel.py    # Link health, Hz, ESP32 telemetry & error counters
│       ├── live_charts_view.py         # Real-time 30 FPS PyQtGraph RPM & power plots
│       ├── data_exporter.py            # CSV session writer/reader & folder persistence
│       ├── static_chart_view.py        # Static full-run CSV viewer tab
│       ├── serial_monitor.py           # Asynchronous QSerialPort JSON-line worker
│       └── theme.py                    # Light (default) & Dark palettes + PyQtGraph styling
├── esp32/
│   ├── main.py                         # MicroPython firmware for ESP32
│   └── pyboard.py                      # MicroPython serial upload/control utility
├── AGENTS.md                           # Engineering guide for AI coding agents
├── pyproject.toml                      # Project metadata and Python dependencies
├── uv.lock                             # Locked dependency graph for uv
└── .python-version                     # Required Python version (3.14)
```

---

## Troubleshooting

- **Cannot open serial port / Access denied:** Only one program can open a COM/TTY port at a time. Close Thonny, `mpremote`, Arduino Serial Monitor, or any other terminal holding the port. On Linux, ensure your user belongs to the `dialout` group.
- **Status shows `● Sin datos (...)` while connected:** Verify the baudrate is `115200`, confirm the latest [esp32/main.py](esp32/main.py) is uploaded to the board, and press the ESP32 `EN`/`RST` button if needed.
- **Invalid frames (`tramas` error counter increments):** Usually caused by a baudrate mismatch or boot log text printed by the ESP32 before `main.py` starts.
- **Decimal values rejected in `Parámetros del Banco de Potencia`:** The UI validator uses Spanish number formatting—enter decimals with a comma (e.g., `20,5` instead of `20.5`).
