from pathlib import Path
from PyQt6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QFileDialog,
    QMessageBox,
    QFrame,
)
import pyqtgraph as pg
from desktop.exportador_datos import ExportadorDatos
from desktop.tema import (
    TEMA_POR_DEFECTO,
    aplicar_tema_pyqtgraph,
    obtener_paleta,
)


class VistaGraficoEstatico(QWidget):
    """Pestaña para cargar un archivo CSV exportado y visualizar el gráfico completo."""

    def __init__(
        self,
        proveedor_carpeta=None,
        tema: str = TEMA_POR_DEFECTO,
        parent=None,
    ):
        super().__init__(parent)
        self._proveedor_carpeta = proveedor_carpeta
        self._tema = tema
        self._datos_actuales: dict | None = None
        self.plots = {}
        self.curvas = {}
        self._config_plots = [
            (
                "rpm1",
                "Motor 1 - RPM (Sesión Completa)",
                "rpm",
                "RPM Sensor 1",
                "Tiempo (s)",
            ),
            (
                "pot1",
                "Motor 1 - Potencia (Sesión Completa)",
                "pot",
                "Potencia Sensor 1 (W)",
                "Tiempo (s)",
            ),
        ]

        self._configurar_ui()
        self.aplicar_tema(self._tema)

    def _configurar_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        # Barra superior de acciones
        barra_acciones = QHBoxLayout()

        self.btn_cargar_csv = QPushButton("Cargar Archivo CSV")
        self.btn_cargar_csv.setObjectName("btn_primario")
        self.btn_cargar_csv.clicked.connect(self.seleccionar_y_cargar_csv)

        self.btn_restablecer_vista = QPushButton("Restablecer Vista")
        self.btn_restablecer_vista.setEnabled(False)
        self.btn_restablecer_vista.clicked.connect(self.restablecer_vista)

        self.label_archivo = QLabel("Archivo: Ninguno cargado")

        barra_acciones.addWidget(self.btn_cargar_csv)
        barra_acciones.addWidget(self.btn_restablecer_vista)
        barra_acciones.addSpacing(12)
        barra_acciones.addWidget(self.label_archivo, stretch=1)
        layout.addLayout(barra_acciones)

        # Barra de estadísticas resumidas de la sesión
        marco_stats = QFrame()
        marco_stats.setObjectName("marco_stats")
        layout_stats = QHBoxLayout(marco_stats)
        layout_stats.setContentsMargins(10, 6, 10, 6)

        self.label_duracion = QLabel("Duración: -- s")
        self.label_muestras = QLabel("Muestras: 0")
        self.label_rpm_max = QLabel("RPM Máx: --")
        self.label_pot_max = QLabel("Potencia Máx: -- W")
        self.label_pot_prom = QLabel("Potencia Prom: -- W")
        self.label_params = QLabel("Banco: --")

        for lbl in [
            self.label_duracion,
            self.label_muestras,
            self.label_rpm_max,
            self.label_pot_max,
            self.label_pot_prom,
            self.label_params,
        ]:
            layout_stats.addWidget(lbl)
        layout_stats.addStretch()
        layout.addWidget(marco_stats)

        # Lienzo PyQtGraph para el gráfico estático completo (inicio a fin)
        p = obtener_paleta(self._tema)
        pg.setConfigOption("background", p["plot_bg"])
        pg.setConfigOption("foreground", p["plot_fg"])

        self.vista_graficos = pg.GraphicsLayoutWidget()
        layout.addWidget(self.vista_graficos, stretch=1)

        for fila, (clave, titulo, color_key, label_y, label_x) in enumerate(
            self._config_plots
        ):
            plot = self.vista_graficos.addPlot(row=fila, col=0, title=titulo)
            plot.setLabel("left", label_y)
            plot.setLabel("bottom", label_x)
            plot.showGrid(x=True, y=True, alpha=0.3)
            plot.setMouseEnabled(x=True, y=True)
            pen = pg.mkPen(color=p[color_key], width=2)
            self.plots[clave] = plot
            self.curvas[clave] = plot.plot([], [], pen=pen)

        # Vincular el eje X para hacer zoom/paneo sincronizado en ambos gráficos
        self.plots["pot1"].setXLink(self.plots["rpm1"])

    def aplicar_tema(self, tema: str):
        """Actualiza los colores de etiquetas y gráficos estáticos al cambiar de tema."""
        self._tema = tema
        p = obtener_paleta(tema)
        color_archivo = p["success"] if self._datos_actuales else p["text_muted"]
        self.label_archivo.setStyleSheet(f"color: {color_archivo}; font-weight: bold;")
        self.label_rpm_max.setStyleSheet(f"color: {p['rpm']}; font-weight: bold;")
        self.label_pot_max.setStyleSheet(f"color: {p['pot']}; font-weight: bold;")
        aplicar_tema_pyqtgraph(
            self.vista_graficos, self.plots, self.curvas, self._config_plots, tema
        )

    def seleccionar_y_cargar_csv(self):
        """Abre un selector de archivos CSV partiendo de la carpeta de exportación."""
        carpeta_inicial = ""
        if callable(self._proveedor_carpeta):
            carpeta_inicial = self._proveedor_carpeta() or ""

        ruta, _ = QFileDialog.getOpenFileName(
            self,
            "Seleccionar archivo CSV de sesión",
            carpeta_inicial,
            "Archivos CSV (*.csv);;Todos los archivos (*)",
        )
        if ruta:
            self.cargar_archivo(ruta)

    def cargar_archivo(self, ruta: str):
        """Carga el CSV seleccionado, renderiza toda la serie y actualiza métricas."""
        try:
            datos = ExportadorDatos.cargar_csv(ruta)
        except Exception as exc:
            QMessageBox.warning(
                self,
                "Error al cargar CSV",
                f"No se pudo leer el archivo seleccionado:\n{exc}",
            )
            return

        self._datos_actuales = datos
        tiempos = datos["tiempo_seg"]
        rpms = datos["rpm1"]
        pots = datos["pot1"]

        self.curvas["rpm1"].setData(tiempos, rpms)
        self.curvas["pot1"].setData(tiempos, pots)
        self.btn_restablecer_vista.setEnabled(True)
        self.restablecer_vista()

        ruta_path = Path(datos["ruta"])
        self.label_archivo.setText(f"Archivo: {ruta_path.name}")
        self.label_archivo.setToolTip(str(ruta_path))
        p = obtener_paleta(self._tema)
        self.label_archivo.setStyleSheet(f"color: {p['success']}; font-weight: bold;")

        duracion = tiempos[-1] - tiempos[0] if len(tiempos) > 1 else tiempos[-1]
        rpm_max = max(rpms)
        pot_max = max(pots)
        pot_prom = sum(pots) / len(pots)

        self.label_duracion.setText(f"Duración: {duracion:.2f} s")
        self.label_muestras.setText(f"Muestras: {len(tiempos)}")
        self.label_rpm_max.setText(f"RPM Máx: {rpm_max:.1f}")
        self.label_pot_max.setText(f"Potencia Máx: {pot_max:.2f} W")
        self.label_pot_prom.setText(f"Potencia Prom: {pot_prom:.2f} W")

        if datos["masa_kg"] is not None and datos["diametro_cm"] is not None:
            self.label_params.setText(
                f"Banco: {datos['masa_kg']:.2f} kg / {datos['diametro_cm']:.2f} cm"
            )
        else:
            self.label_params.setText("Banco: --")

    def restablecer_vista(self):
        """Ajusta ambos gráficos para mostrar la sesión completa de principio a fin."""
        for plot in self.plots.values():
            plot.enableAutoRange(enable=True)
            plot.autoRange()
