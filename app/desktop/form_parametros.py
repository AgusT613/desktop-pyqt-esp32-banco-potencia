from PyQt6.QtWidgets import (
    QGroupBox,
    QFormLayout,
    QLineEdit,
    QPushButton,
    QLabel,
)
from PyQt6.QtGui import QDoubleValidator
from PyQt6.QtCore import QLocale


class FormParametrosBancoPotencia(QGroupBox):
    def __init__(self, title: str = "Parámetros del Banco de Potencia", parent=None):
        super().__init__(title, parent)
        self.parametros = {"peso": 20.0, "diametro": 40.0}

        self._configurar_ui()

    def _configurar_ui(self):
        # Widgets principales del formulario (valores iniciales acordes al firmware ESP32)
        self.peso_volante_kg = QLineEdit("20")
        self.peso_volante_kg.setPlaceholderText("Ej: 20,0")

        self.diametro_volante_cm = QLineEdit("40")
        self.diametro_volante_cm.setPlaceholderText("Ej: 40,0")

        self.btn_limpiar = QPushButton("Limpiar")
        self.btn_limpiar.clicked.connect(self.limpiar_formulario)

        self.label_estado_params = QLabel(
            "Se enviarán automáticamente al iniciar la lectura."
        )
        self.label_estado_params.setStyleSheet("color: #aaaaaa; font-weight: normal;")

        # Configuración de validadores y layout
        self._configurar_validadores()
        self._configurar_layout()
        self._aplicar_estilos()

    def _configurar_validadores(self):
        validacion_peso_volante = QDoubleValidator(0.0, 10000.0, 4)
        validacion_peso_volante.setLocale(QLocale(QLocale.Language.Spanish))
        self.peso_volante_kg.setValidator(validacion_peso_volante)

        validacion_diametro_volante = QDoubleValidator(0.0, 1000.0, 4)
        validacion_diametro_volante.setLocale(QLocale(QLocale.Language.Spanish))
        self.diametro_volante_cm.setValidator(validacion_diametro_volante)

    def _configurar_layout(self):
        parametros_layout = QFormLayout()
        parametros_layout.addRow("Peso volante (kg):", self.peso_volante_kg)
        parametros_layout.addRow("Diámetro volante (cm):", self.diametro_volante_cm)
        parametros_layout.addRow(self.btn_limpiar)
        parametros_layout.addRow(self.label_estado_params)

        self.setLayout(parametros_layout)

    def _aplicar_estilos(self):
        self.setStyleSheet("""
            QGroupBox {
                color: #ffffff;
                font-weight: bold;
                border: 1px solid #444444;
                border-radius: 6px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
            QLabel {
                color: #d4d4d4;
            }
            QLineEdit {
                background-color: #2d2d2d;
                color: #ffffff;
                border: 1px solid #555555;
                border-radius: 4px;
                padding: 4px;
            }
            QLineEdit:disabled {
                background-color: #222222;
                color: #888888;
                border-color: #3a3a3a;
            }
            QPushButton {
                background-color: #3a3a3a;
                color: #ffffff;
                border: 1px solid #555555;
                border-radius: 4px;
                padding: 6px 12px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #4a4a4a;
            }
            QPushButton:disabled {
                background-color: #252525;
                color: #777777;
                border-color: #3a3a3a;
            }
        """)

    def obtener_peso_volante_kg(self) -> float:
        return self.parametros["peso"]

    def obtener_diametro_volante_cm(self) -> float:
        return self.parametros["diametro"]

    def obtener_comando_parametros(self) -> dict | None:
        """Valida los campos y construye el comando JSON inicial para el ESP32."""
        if not (
            self.peso_volante_kg.hasAcceptableInput()
            and self.diametro_volante_cm.hasAcceptableInput()
        ):
            return None

        locale_peso = self.peso_volante_kg.validator().locale()
        locale_diametro = self.diametro_volante_cm.validator().locale()

        valor_peso, ok_peso = locale_peso.toDouble(self.peso_volante_kg.text())
        valor_diametro, ok_diametro = locale_diametro.toDouble(
            self.diametro_volante_cm.text()
        )

        if not ok_peso or not ok_diametro or valor_peso <= 0 or valor_diametro <= 0:
            return None

        self.parametros["peso"] = valor_peso
        self.parametros["diametro"] = valor_diametro

        return {
            "cmd": "set_params",
            "masa": valor_peso,
            "diametro": valor_diametro / 100.0,  # Convertir cm a metros para el ESP32
        }

    def set_habilitado(self, habilitado: bool, comando_activo: dict | None = None):
        """Bloquea los parámetros durante la lectura activa y los libera al detener."""
        self.peso_volante_kg.setEnabled(habilitado)
        self.diametro_volante_cm.setEnabled(habilitado)
        self.btn_limpiar.setEnabled(habilitado)

        if not habilitado and comando_activo:
            diametro_cm = comando_activo["diametro"] * 100.0
            self.label_estado_params.setText(
                f"Bloqueado durante lectura ({comando_activo['masa']:.2f} kg, {diametro_cm:.2f} cm)"
            )
            self.label_estado_params.setStyleSheet(
                "color: #3498db; font-weight: bold;"
            )
        else:
            self.label_estado_params.setText(
                "Se enviarán automáticamente al iniciar la lectura."
            )
            self.label_estado_params.setStyleSheet(
                "color: #aaaaaa; font-weight: normal;"
            )

    def limpiar_formulario(self):
        """Limpia los campos del formulario y reinicia los valores almacenados."""
        self.peso_volante_kg.clear()
        self.diametro_volante_cm.clear()
        self.parametros = {"peso": 0.0, "diametro": 0.0}
