# AGENTS.md

Guidance for AI coding agents working on the **Power Bench (`app-pyqt`)** repository.

---

## Purpose & Project Overview

This repository contains two tightly coordinated parts of an inertial dynamometer / power bench ("Banco de Potencia"):

1. **Desktop GUI (`app/`)** — A Python desktop application built with **PyQt6** and **PyQtGraph** that connects to an ESP32 over USB serial (`QSerialPort`), sends initial mechanical bench parameters, plots live motor speed (RPM) and inertial power (W), monitors hardware health telemetry, exports sessions to CSV, and renders complete static graphs from saved CSV files.
2. **ESP32 Firmware (`esp32/main.py`)** — A **MicroPython** script running on an ESP32 that drives motor PWM from a potentiometer ADC input, counts falling-edge Hall sensor pulses via GPIO IRQ, computes rotational speed and inertial power every 1 second, and streams line-delimited JSON telemetry over USB serial.

### Language Convention
- **Codebase & Data Contracts (English):** All filenames, classes, methods, variables, Qt signals, CSS object names, comments, docstrings, console logs, serial JSON keys, and CSV column names MUST be in **English**.
- **End-User UI Text (Spanish):** Window titles, tab labels, form labels, buttons, placeholders, tooltips, dialog messages, status badges, chart titles/axes, and the `QDoubleValidator` decimal locale (`QLocale.Language.Spanish`) MUST remain in **Spanish**.

---

## Tech Stack & Environment

- **Python version:** `>= 3.14` (see [.python-version](.python-version) and [pyproject.toml](pyproject.toml)).
- **Dependencies:** `pyqt6>=6.11.0`, `pyqtgraph>=0.14.0`, `pyserial>=3.5` (managed via `uv` and locked in [uv.lock](uv.lock)).
- **Package manager:** Prefer `uv` over `pip`:
  ```bash
  uv sync
  uv run python app/main.py
  ```
- **Platform note:** The local `.venv` may be a Windows virtual environment (`.venv/Scripts/python.exe`) when accessed from WSL. Do not assume Linux PyQt6 wheels exist inside `.venv`.

---

## Repository & Module Map

| File | Primary Class / Exports | Responsibility |
| --- | --- | --- |
| [app/main.py](app/main.py) | Entry script | Instantiates `QApplication` and launches `DashboardApp.showMaximized()`. |
| [app/desktop/app.py](app/desktop/app.py) | `DashboardApp` | Main `QMainWindow` with `QTabWidget` (**Tiempo Real**, **Gráfico Estático**), top-right theme toggle, session start/stop orchestration, serial/export/health wiring. |
| [app/desktop/serial_monitor.py](app/desktop/serial_monitor.py) | `SerialMonitor` | Non-blocking `QSerialPort` wrapper; parses line-delimited JSON and emits `data_received(dict)`, `invalid_line(str)`, `error_occurred(str)`, `state_changed(bool, str)`. |
| [app/desktop/connection_panel.py](app/desktop/connection_panel.py) | `ConnectionPanel`, `STANDARD_BAUDRATES` | Serial port discovery + refresh, baudrate selector (`115200` default), Start/Stop reading buttons, real-time CSV export toggle, and destination folder button. |
| [app/desktop/parameters_form.py](app/desktop/parameters_form.py) | `ParametersForm` | Init-only flywheel mass (kg) and diameter (cm) form (`20` / `40` defaults, Spanish `QDoubleValidator`, Clear button); locked during active reading. |
| [app/desktop/hardware_status_panel.py](app/desktop/hardware_status_panel.py) | `HardwareStatusPanel` | Live health diagnostics: connection badge, 2.5s heartbeat timeout (`QTimer`), rolling 5s Hz rate, Hall sensor pulse count, PWM/ADC telemetry, ESP32 free RAM & uptime, frame/serial error counters. |
| [app/desktop/live_charts_view.py](app/desktop/live_charts_view.py) | `LiveChartsView` | Decoupled ~30 FPS (`33 ms` `QTimer`) PyQtGraph plots for `rpm1` and `power1` backed by fixed-size `deque` ring buffers (`max_pts=100`). |
| [app/desktop/data_exporter.py](app/desktop/data_exporter.py) | `DataExporter`, `CSV_COLUMNS` | Persists export folder via `QSettings("PowerBench", "AppPyQt")`, writes `session_YYYYMMDD_HHMMSS.csv` with per-row flush, deletes 0-sample files, and loads CSV files via `load_csv()`. |
| [app/desktop/static_chart_view.py](app/desktop/static_chart_view.py) | `StaticChartView` | Second tab for opening exported CSVs, displaying full start-to-finish X-linked RPM & Power plots, zoom/pan reset, and summary statistics. |
| [app/desktop/theme.py](app/desktop/theme.py) | `LIGHT_THEME`, `DARK_THEME`, `DEFAULT_THEME`, `get_palette`, `get_app_stylesheet`, `apply_pyqtgraph_theme` | Centralized Light (`"light"`, default) and Dark (`"dark"`) palettes, unified QSS, and live PyQtGraph re-theming. |
| [esp32/main.py](esp32/main.py) | MicroPython firmware | Runs on ESP32 only. Reads Hall sensor IRQ + potentiometer ADC, drives motor PWM, calculates RPM & inertial power, and prints JSON lines. |
| [esp32/pyboard.py](esp32/pyboard.py) | `Pyboard` CLI | Upstream MicroPython utility for uploading/running scripts over serial. Do not modify unnecessarily. |

---

## Serial JSON & CSV Data Contracts

### Serial JSON Protocol (`115200` baud, `\n`-delimited)

Coordinated between [esp32/main.py](esp32/main.py) and [app/desktop/serial_monitor.py](app/desktop/serial_monitor.py).

- **Outbound Command (`PC -> ESP32`)** — sent automatically when `DashboardApp.start_reading()` opens the serial port:
  ```json
  {"cmd": "set_params", "mass": 20.0, "diameter": 0.4}
  ```
  - `mass`: Flywheel mass in **kilograms (`kg`)**.
  - `diameter`: Flywheel diameter in **meters (`m`)** (`ParametersForm.build_params_command()` converts user input from `cm` to `m`).

- **Inbound Telemetry (`ESP32 -> PC`)** — emitted once per `SAMPLE_INTERVAL_MS` (`1000 ms`):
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
  - Required core keys: `rpm1`, `power1`.
  - Optional health telemetry keys: `pulses1`, `dt_ms`, `adc_pot`, `pwm_duty`, `mem_free`, `uptime_ms`.

### Exported CSV Schema (`session_YYYYMMDD_HHMMSS.csv`)

Managed by [app/desktop/data_exporter.py](app/desktop/data_exporter.py):

```csv
timestamp_iso,elapsed_s,rpm1,power1,mass_kg,diameter_cm
2026-12-17T19:00:01.125,1.002,120.000,15.420,20.0000,40.0000
```

Required columns for `DataExporter.load_csv()`: `elapsed_s`, `rpm1`, `power1` (`timestamp_iso`, `mass_kg`, `diameter_cm` are optional metadata).

---

## Critical Architectural Rules & Invariants

1. **Coordinate Protocol Changes Across Both Sides:** Any change to serial JSON keys or command formats MUST be updated and documented in both [esp32/main.py](esp32/main.py) and [app/desktop/serial_monitor.py](app/desktop/serial_monitor.py).
2. **Never Open Modal Dialogs Before Closing Serial & CSV:** In `DashboardApp.stop_reading()`, always set `self._reading_active = False`, close the CSV (`_close_export_file()`), and close `QSerialPort` (`serial_worker.stop()`) **before** calling `QMessageBox.information(...)`. Opening a modal dialog while the port is still open keeps Qt's event loop processing `readyRead` and can spawn duplicate CSV files or stale rows.
3. **Never Auto-Create CSV Files Inside `_process_incoming_data()`:** CSV files must only be opened explicitly in `start_reading()` or `_on_export_toggled(True)`.
4. **DTR/RTS & ESP32 GPIO 0 Interaction:** `SerialMonitor.connect_port()` explicitly sets `setDataTerminalReady(False)` and `setRequestToSend(False)` after `open()` because `esp32/main.py` currently uses `Pin(0)` for `motor_pwm` and USB-UART chips use DTR/RTS to pull GPIO 0 / EN during auto-boot. Do not remove those calls unless `motor_pwm` is moved off GPIO 0 in hardware and firmware.
5. **Initialization-Only Bench Parameters:** `ParametersForm` is configured before starting a session, validated and transmitted automatically in `DashboardApp.start_reading()`, and locked (`set_inputs_enabled(False)`) until reading stops.
6. **Centralized Light/Dark Theming:**
   - Default theme is `DEFAULT_THEME = "light"` in [app/desktop/theme.py](app/desktop/theme.py).
   - Never hardcode light/dark hex colors directly in widgets. Put palette tokens in `PALETTES`, put widget QSS in `get_app_stylesheet()`, and implement `apply_theme(theme: str)` on any new widget.
   - Always re-theme existing `pg.GraphicsLayoutWidget` canvases via `apply_pyqtgraph_theme()` (`pg.setConfigOption()` alone does not update already-constructed plots).
   - Keep `setObjectName("tab_page")` on tab container widgets so Windows native Qt styles apply the theme background cleanly.
7. **MicroPython Execution & IRQ Safety:**
   - **Never execute** [esp32/main.py](esp32/main.py) on the host Python interpreter (`machine`, `micropython` modules only exist on the microcontroller). Use `python3 -m py_compile esp32/main.py` for syntax checks only.
   - Keep IRQ handlers (`count_pulse1`, `flag_for_calculation`) strictly allocation-free (no string formatting, dict/list creation, or printing inside IRQs).
8. **Spanish Numeric Locale on Inputs:** `ParametersForm` uses `QLocale(QLocale.Language.Spanish)` on `QDoubleValidator` (comma decimal separator, e.g. `20,5`). Parse values through `validator().locale().toDouble(...)`, never raw `float(text)`.

---

## Development, Verification & Git Conventions

- **Syntax check all modules (desktop + firmware):**
  ```bash
  python3 -m py_compile app/main.py app/desktop/*.py esp32/main.py
  ```
- **Run the desktop GUI locally:**
  ```bash
  uv run python app/main.py
  ```
- **Testing policy:** There is currently no automated unit-test suite in the repository. Verify changes with `py_compile` and let the user manually test GUI/hardware integration before committing.
- **Commit style:** Use concise Conventional Commits (e.g., `feat(app): ...`, `fix(app): ...`, `refactor: ...`, `docs: ...`).
- **Ignored paths:** Never commit `.venv/` or `private/` (see [.gitignore](.gitignore)).

---

## Troubleshooting for Agents

- **Serial port fails to open:** Ports are exclusive per OS process. Ensure no other tool (`mpremote`, Arduino Serial Monitor, Thonny, another app instance) holds the port open.
- **Connected but `● Sin datos` timeout triggers:** Verify baudrate matches `115200`, confirm `esp32/main.py` is uploaded and running on the board, and check that `esp32/main.py` emits the English JSON keys (`rpm1`, `power1`).
- **Parameter form rejects decimals:** Because the UI locale is Spanish, decimals use `,` (e.g., `20,5`), not `.`.
- **Duplicate `QSerialPort` error dialogs on failed open:** Keep the `self._opening` guard in `SerialMonitor._on_error_occurred()` so `open()` failures emit `error_occurred` only once.

---

## Files to Inspect First

1. [pyproject.toml](pyproject.toml)
2. [app/main.py](app/main.py)
3. [app/desktop/app.py](app/desktop/app.py)
4. [app/desktop/serial_monitor.py](app/desktop/serial_monitor.py)
5. [app/desktop/theme.py](app/desktop/theme.py)
6. [esp32/main.py](esp32/main.py)
