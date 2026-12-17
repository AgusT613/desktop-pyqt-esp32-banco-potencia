from PyQt6.QtWidgets import (
    QGroupBox,
    QFormLayout,
    QLineEdit,
    QPushButton,
    QLabel,
)
from PyQt6.QtGui import QDoubleValidator
from PyQt6.QtCore import QLocale
from desktop.theme import DEFAULT_THEME, get_palette


class ParametersForm(QGroupBox):
    """Initialization-only flywheel parameter form, locked during active reading."""

    def __init__(
        self,
        title: str = "Parámetros del Banco de Potencia",
        theme: str = DEFAULT_THEME,
        parent=None,
    ):
        super().__init__(title, parent)
        self.parameters = {"mass_kg": 20.0, "diameter_cm": 40.0}
        self._theme = theme
        self._enabled = True
        self._active_command: dict | None = None

        self._setup_ui()
        self.apply_theme(self._theme)

    def _setup_ui(self):
        # Default values match the ESP32 firmware defaults (20 kg, 40 cm)
        self.flywheel_mass_input = QLineEdit("20")
        self.flywheel_mass_input.setPlaceholderText("Ej: 20,0")

        self.flywheel_diameter_input = QLineEdit("40")
        self.flywheel_diameter_input.setPlaceholderText("Ej: 40,0")

        self.btn_clear = QPushButton("Limpiar")
        self.btn_clear.clicked.connect(self.clear_form)

        self.label_status = QLabel(
            "Se enviarán automáticamente al iniciar la lectura."
        )

        self._setup_validators()
        self._setup_layout()

    def _setup_validators(self):
        mass_validator = QDoubleValidator(0.0, 10000.0, 4)
        mass_validator.setLocale(QLocale(QLocale.Language.Spanish))
        self.flywheel_mass_input.setValidator(mass_validator)

        diameter_validator = QDoubleValidator(0.0, 1000.0, 4)
        diameter_validator.setLocale(QLocale(QLocale.Language.Spanish))
        self.flywheel_diameter_input.setValidator(diameter_validator)

    def _setup_layout(self):
        form_layout = QFormLayout()
        form_layout.addRow("Peso volante (kg):", self.flywheel_mass_input)
        form_layout.addRow("Diámetro volante (cm):", self.flywheel_diameter_input)
        form_layout.addRow(self.btn_clear)
        form_layout.addRow(self.label_status)
        self.setLayout(form_layout)

    def apply_theme(self, theme: str):
        """Reapply semantic colors when switching between light and dark themes."""
        self._theme = theme
        self.set_inputs_enabled(self._enabled, self._active_command)

    def get_flywheel_mass_kg(self) -> float:
        return self.parameters["mass_kg"]

    def get_flywheel_diameter_cm(self) -> float:
        return self.parameters["diameter_cm"]

    def build_params_command(self) -> dict | None:
        """Validate inputs and return the initial JSON set_params command for the ESP32."""
        if not (
            self.flywheel_mass_input.hasAcceptableInput()
            and self.flywheel_diameter_input.hasAcceptableInput()
        ):
            return None

        mass_locale = self.flywheel_mass_input.validator().locale()
        diameter_locale = self.flywheel_diameter_input.validator().locale()

        mass_val, mass_ok = mass_locale.toDouble(self.flywheel_mass_input.text())
        diameter_val, diameter_ok = diameter_locale.toDouble(
            self.flywheel_diameter_input.text()
        )

        if not mass_ok or not diameter_ok or mass_val <= 0 or diameter_val <= 0:
            return None

        self.parameters["mass_kg"] = mass_val
        self.parameters["diameter_cm"] = diameter_val

        return {
            "cmd": "set_params",
            "mass": mass_val,
            "diameter": diameter_val / 100.0,  # Convert cm to meters for ESP32
        }

    def set_inputs_enabled(
        self, enabled: bool, active_command: dict | None = None
    ):
        """Lock form inputs while reading is active and unlock them when stopped."""
        self._enabled = enabled
        self._active_command = active_command
        p = get_palette(self._theme)

        self.flywheel_mass_input.setEnabled(enabled)
        self.flywheel_diameter_input.setEnabled(enabled)
        self.btn_clear.setEnabled(enabled)

        if not enabled and active_command:
            diameter_cm = active_command["diameter"] * 100.0
            self.label_status.setText(
                f"Bloqueado durante lectura ({active_command['mass']:.2f} kg, {diameter_cm:.2f} cm)"
            )
            self.label_status.setStyleSheet(f"color: {p['info']}; font-weight: bold;")
        else:
            self.label_status.setText(
                "Se enviarán automáticamente al iniciar la lectura."
            )
            self.label_status.setStyleSheet(
                f"color: {p['text_muted']}; font-weight: normal;"
            )

    def clear_form(self):
        """Clear both input fields and reset stored parameter values."""
        self.flywheel_mass_input.clear()
        self.flywheel_diameter_input.clear()
        self.parameters = {"mass_kg": 0.0, "diameter_cm": 0.0}
