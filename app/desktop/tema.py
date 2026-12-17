import pyqtgraph as pg


TEMA_CLARO = "light"
TEMA_OSCURO = "dark"
TEMA_POR_DEFECTO = TEMA_CLARO

PALETAS = {
    TEMA_CLARO: {
        "bg_window": "#f4f6f8",
        "bg_surface": "#ffffff",
        "bg_input": "#ffffff",
        "bg_input_disabled": "#ebeff3",
        "bg_button": "#e9edf2",
        "bg_button_hover": "#dce3ea",
        "bg_button_disabled": "#f0f2f5",
        "bg_tab": "#e4e8ee",
        "bg_tab_hover": "#d5dce6",
        "border": "#cfd6df",
        "border_input": "#bcc5d1",
        "border_disabled": "#dde2e8",
        "text": "#1f2933",
        "text_title": "#111827",
        "text_muted": "#616e7c",
        "text_disabled": "#9aa5b1",
        "accent": "#2980b9",
        "accent_hover": "#3498db",
        "success": "#1e8449",
        "warning": "#b9770e",
        "danger": "#c0392b",
        "info": "#1f6fa8",
        "rpm": "#1f6fa8",
        "pot": "#c0392b",
        "plot_bg": "#ffffff",
        "plot_fg": "#1f2933",
        "plot_axis": "#7b8794",
        "start_bg": "#27ae60",
        "start_hover": "#2ecc71",
        "start_disabled_bg": "#a9dfbf",
        "start_disabled_fg": "#f4fbf7",
        "stop_bg": "#c0392b",
        "stop_hover": "#e74c3c",
        "stop_disabled_bg": "#e6b0aa",
        "stop_disabled_fg": "#fdf2f1",
        "export_on_bg": "#d35400",
        "export_on_hover": "#e67e22",
        "export_on_border": "#ba4a00",
    },
    TEMA_OSCURO: {
        "bg_window": "#1e1e1e",
        "bg_surface": "#252525",
        "bg_input": "#2d2d2d",
        "bg_input_disabled": "#222222",
        "bg_button": "#3a3a3a",
        "bg_button_hover": "#4a4a4a",
        "bg_button_disabled": "#252525",
        "bg_tab": "#2d2d2d",
        "bg_tab_hover": "#3a3a3a",
        "border": "#444444",
        "border_input": "#555555",
        "border_disabled": "#3a3a3a",
        "text": "#d4d4d4",
        "text_title": "#ffffff",
        "text_muted": "#aaaaaa",
        "text_disabled": "#777777",
        "accent": "#2980b9",
        "accent_hover": "#3498db",
        "success": "#2ecc71",
        "warning": "#f39c12",
        "danger": "#e74c3c",
        "info": "#3498db",
        "rpm": "#3498db",
        "pot": "#e74c3c",
        "plot_bg": "#1e1e1e",
        "plot_fg": "#d4d4d4",
        "plot_axis": "#888888",
        "start_bg": "#27ae60",
        "start_hover": "#2ecc71",
        "start_disabled_bg": "#1e462f",
        "start_disabled_fg": "#7f8c8d",
        "stop_bg": "#c0392b",
        "stop_hover": "#e74c3c",
        "stop_disabled_bg": "#4a2320",
        "stop_disabled_fg": "#7f8c8d",
        "export_on_bg": "#d35400",
        "export_on_hover": "#e67e22",
        "export_on_border": "#e67e22",
    },
}


def normalizar_tema(tema: str) -> str:
    """Normaliza el nombre del tema y valida contra los temas soportados."""
    clave = (tema or "").strip().lower()
    if clave not in PALETAS:
        raise ValueError(f"Tema no soportado: '{tema}'. Use 'light' o 'dark'.")
    return clave


def obtener_paleta(tema: str = TEMA_POR_DEFECTO) -> dict[str, str]:
    """Devuelve el diccionario de colores del tema solicitado."""
    return PALETAS[normalizar_tema(tema)]


def obtener_stylesheet_app(tema: str = TEMA_POR_DEFECTO) -> str:
    """Construye el QSS unificado de toda la aplicación para el tema activo."""
    p = obtener_paleta(tema)
    return f"""
        QMainWindow, QDialog, QMessageBox {{
            background-color: {p['bg_window']};
            color: {p['text']};
        }}
        QWidget {{
            color: {p['text']};
        }}
        QWidget#tab_pagina {{
            background-color: {p['bg_window']};
        }}
        QWidget#contenedor_tema {{
            background-color: transparent;
        }}
        QTabWidget::pane {{
            border: 1px solid {p['border']};
            background-color: {p['bg_window']};
        }}
        QTabBar::tab {{
            background-color: {p['bg_tab']};
            color: {p['text']};
            padding: 8px 18px;
            margin-right: 2px;
            border-top-left-radius: 4px;
            border-top-right-radius: 4px;
            font-weight: bold;
        }}
        QTabBar::tab:selected {{
            background-color: {p['accent']};
            color: #ffffff;
        }}
        QTabBar::tab:hover:!selected {{
            background-color: {p['bg_tab_hover']};
        }}
        QGroupBox {{
            background-color: {p['bg_surface']};
            color: {p['text_title']};
            font-weight: bold;
            border: 1px solid {p['border']};
            border-radius: 6px;
            margin-top: 10px;
            padding-top: 10px;
        }}
        QGroupBox::title {{
            subcontrol-origin: margin;
            left: 10px;
            padding: 0 5px;
        }}
        QLabel {{
            color: {p['text']};
            background-color: transparent;
        }}
        QFrame#marco_stats {{
            background-color: {p['bg_surface']};
            border: 1px solid {p['border']};
            border-radius: 6px;
        }}
        QLineEdit {{
            background-color: {p['bg_input']};
            color: {p['text_title']};
            border: 1px solid {p['border_input']};
            border-radius: 4px;
            padding: 4px;
        }}
        QLineEdit:disabled {{
            background-color: {p['bg_input_disabled']};
            color: {p['text_disabled']};
            border-color: {p['border_disabled']};
        }}
        QComboBox {{
            background-color: {p['bg_input']};
            color: {p['text_title']};
            border: 1px solid {p['border_input']};
            border-radius: 4px;
            padding: 4px;
        }}
        QComboBox:disabled {{
            background-color: {p['bg_input_disabled']};
            color: {p['text_disabled']};
            border-color: {p['border_disabled']};
        }}
        QComboBox QAbstractItemView {{
            background-color: {p['bg_input']};
            color: {p['text_title']};
            selection-background-color: {p['accent']};
            selection-color: #ffffff;
        }}
        QPushButton {{
            background-color: {p['bg_button']};
            color: {p['text_title']};
            border: 1px solid {p['border_input']};
            border-radius: 4px;
            padding: 6px 10px;
            font-weight: bold;
        }}
        QPushButton:hover {{
            background-color: {p['bg_button_hover']};
        }}
        QPushButton:disabled {{
            background-color: {p['bg_button_disabled']};
            color: {p['text_disabled']};
            border-color: {p['border_disabled']};
        }}
        QPushButton#btn_primario {{
            background-color: {p['accent']};
            color: #ffffff;
            border: none;
        }}
        QPushButton#btn_primario:hover {{
            background-color: {p['accent_hover']};
        }}
        QPushButton#btn_iniciar {{
            background-color: {p['start_bg']};
            color: #ffffff;
            border: none;
        }}
        QPushButton#btn_iniciar:hover {{
            background-color: {p['start_hover']};
        }}
        QPushButton#btn_iniciar:disabled {{
            background-color: {p['start_disabled_bg']};
            color: {p['start_disabled_fg']};
        }}
        QPushButton#btn_detener {{
            background-color: {p['stop_bg']};
            color: #ffffff;
            border: none;
        }}
        QPushButton#btn_detener:hover {{
            background-color: {p['stop_hover']};
        }}
        QPushButton#btn_detener:disabled {{
            background-color: {p['stop_disabled_bg']};
            color: {p['stop_disabled_fg']};
        }}
        QPushButton#btn_exportar:checked {{
            background-color: {p['export_on_bg']};
            color: #ffffff;
            border: 1px solid {p['export_on_border']};
        }}
        QPushButton#btn_exportar:checked:hover {{
            background-color: {p['export_on_hover']};
        }}
        QPushButton#btn_tema {{
            padding: 4px 12px;
        }}
    """


def aplicar_tema_pyqtgraph(
    widget_graficos: pg.GraphicsLayoutWidget,
    plots: dict,
    curvas: dict,
    config_plots: list[tuple[str, str, str, str, str]],
    tema: str = TEMA_POR_DEFECTO,
):
    """Actualiza en vivo fondo, ejes, etiquetas y colores de curvas de PyQtGraph.

    config_plots: lista de tuplas (clave, titulo, clave_color_paleta, label_y, label_x)
    """
    p = obtener_paleta(tema)
    pg.setConfigOption("background", p["plot_bg"])
    pg.setConfigOption("foreground", p["plot_fg"])
    widget_graficos.setBackground(p["plot_bg"])

    pen_eje = pg.mkPen(color=p["plot_axis"])
    pen_texto = pg.mkPen(color=p["plot_fg"])

    for clave, titulo, color_key, label_y, label_x in config_plots:
        plot = plots.get(clave)
        if plot is not None:
            plot.setTitle(titulo, color=p["plot_fg"])
            plot.setLabel("left", label_y, color=p["plot_fg"])
            plot.setLabel("bottom", label_x, color=p["plot_fg"])
            for lado in ("left", "bottom"):
                eje = plot.getAxis(lado)
                eje.setPen(pen_eje)
                eje.setTextPen(pen_texto)

        curva = curvas.get(clave)
        if curva is not None:
            curva.setPen(pg.mkPen(color=p[color_key], width=2))
