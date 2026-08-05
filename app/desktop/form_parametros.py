from PyQt6.QtWidgets import (
    QGroupBox,
    QFormLayout,
    QLineEdit,
    QPushButton,
    QMessageBox,
)
from PyQt6.QtGui import QDoubleValidator
from PyQt6.QtCore import pyqtSignal, QLocale


class FormParametrosBancoPotencia(QGroupBox):
    parametros_enviados = pyqtSignal(dict)

    def __init__(self, title: str = "Parámetros del Banco de Potencia", parent=None):
        super().__init__(title, parent)
        self.parametros = {"peso": 0.0, "diametro": 0.0}

        self._configurar_ui()

    def _configurar_ui(self):
        # Widgets principales del formulario
        self.peso_volante_kg = QLineEdit()
        self.peso_volante_kg.setPlaceholderText("Ej: 20.0")

        self.diametro_volante_cm = QLineEdit()
        self.diametro_volante_cm.setPlaceholderText("Ej: 40.0")

        self.setear_params = QPushButton("Actualizar Parámetros ESP32")
        self.setear_params.setStyleSheet(
            "background-color: #2980b9; color: white; padding: 6px; font-weight: bold;"
        )

        # Comportamientos
        self.peso_volante_kg.textChanged.connect(self.validar_formulario)
        self.diametro_volante_cm.textChanged.connect(self.validar_formulario)
        self.setear_params.clicked.connect(self.enviar_formulario)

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

        self.setear_params.setEnabled(False)

    def _configurar_layout(self):
        parametros_layout = QFormLayout()
        parametros_layout.addRow("Peso volante (kg):", self.peso_volante_kg)
        parametros_layout.addRow("Diámetro volante (cm):", self.diametro_volante_cm)
        parametros_layout.addRow(self.setear_params)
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
        """)

    def obtener_peso_volante_kg(self) -> float:
        return self.parametros["peso"]

    def obtener_diametro_volante_cm(self) -> float:
        return self.parametros["diametro"]

    def validar_formulario(self):
        peso_valido = self.peso_volante_kg.hasAcceptableInput()
        diametro_valido = self.diametro_volante_cm.hasAcceptableInput()
        formulario_valido = peso_valido and diametro_valido
        self.setear_params.setEnabled(formulario_valido)

    def enviar_formulario(self):
        peso = self.peso_volante_kg.text()
        diametro = self.diametro_volante_cm.text()

        locale_peso = self.peso_volante_kg.validator().locale()
        locale_diametro = self.diametro_volante_cm.validator().locale()

        valor_peso, ok_peso = locale_peso.toDouble(peso)
        valor_diametro, ok_diametro = locale_diametro.toDouble(diametro)

        if not ok_peso:
            QMessageBox.warning(
                self, "Error", "El valor de peso ingresado no es válido."
            )
            return

        if not ok_diametro:
            QMessageBox.warning(
                self, "Error", "El valor del diámetro ingresado no es válido."
            )
            return

        self.parametros["peso"] = valor_peso
        self.parametros["diametro"] = valor_diametro

        comando = {
            "cmd": "set_params",
            "masa": valor_peso,
            "diametro": valor_diametro / 100.0,  # Convertir cm a metros para el ESP32
        }
        self.parametros_enviados.emit(comando)

        QMessageBox.information(
            self, "Éxito", f"Parámetros enviados al ESP32: {valor_peso} kg y {valor_diametro} cm"
        )
