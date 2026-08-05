## Purpose

This file is a guidance for AI coding agents working on this project. The AI agent should be able to read this file and understand the project structure, the technologies and dependencies that are used, and how to run the code locally.

## About The Project

This project is a desktop GUI application designed to visualize speed and power data measured from two motor sensors connected to an ESP32 microcontroller via serial communication (acting as a dynamometer/power bench, or "banco de potencia"). The ESP32 runs MicroPython firmware that outputs JSON messages, which the GUI reads and visualizes using PyQt6 and pyqtgraph.

In the physical world, 2 sensors are connected to the ESP32 in PWM mode. Both sensors come from motors and are used to measure the speed of the motors. The ESP32 firmware reads the PWM signals from the sensors, calculates the speed and power with a formula, and sends the data as JSON messages over the serial connection to the GUI application.

## Architecture

- The GUI application is implemented in Python using PyQt6 for the user interface and pyqtgraph for plotting graphs.
- The ESP32 device runs MicroPython firmware.
- The serial communication uses PyQt6.QtSerialPort (QSerialPort) to read JSON messages asynchronously from the ESP32 device.

## Getting Started

- Requires Python and a virtual environment. See [python-version](.python-version) for the required Python version and [pyproject.toml](pyproject.toml) for dependencies.
- Recommended: use `uv` instead of `pip` for installing dependencies and managing the virtual environment

## Runtime

- Desktop GUI entry: [app/main.py](app/main.py)
- UI and app logic: [app/desktop/app.py](app/desktop/app.py)
- Serial worker (reads JSON lines from device): [app/desktop/monitor_serial.py](app/desktop/monitor_serial.py)
- Device firmware (MicroPython): [esp32/main.py](esp32/main.py) — runs on the ESP32, not locally.

Key facts for an agent:
- The GUI instantiates `MonitorSerial` which uses `QSerialPort` (default `COM3`, 115200) to listen for `readyRead` signals and process incoming lines non-blockingly.
- The ESP32 firmware writes JSON objects (one per line) to stdout/serial; the GUI expects those JSON messages and updates graphs.
- Changing serial protocol requires coordinating both `esp32/main.py` and `monitor_serial.py`.

## Conventions & Tips

- Prefer minimal, link-first guidance: link to existing docs instead of copying them.
- When changing device-facing code, document expected JSON schema in `esp32/main.py` and `monitor_serial.py`.
- Use the `.venv` for dependency resolution; `pyproject.toml` lists dependencies.

## Troubleshooting for Agents

- If serial connection fails, check the port in `app/desktop/app.py` where `MonitorSerial` is instantiated.
- The ESP32 code is MicroPython; do not attempt to execute `esp32/main.py` on the host Python interpreter.
- There are no automated tests in the repo; run the GUI locally to verify integration with the device.

## Files to Inspect First

- [pyproject.toml](pyproject.toml)
- [app/main.py](app/main.py)
- [app/desktop/app.py](app/desktop/app.py)
- [app/desktop/monitor_serial.py](app/desktop/monitor_serial.py)
- [esp32/main.py](esp32/main.py)
