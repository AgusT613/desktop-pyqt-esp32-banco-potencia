import pyqtgraph as pg


LIGHT_THEME = "light"
DARK_THEME = "dark"
DEFAULT_THEME = LIGHT_THEME

PALETTES = {
    LIGHT_THEME: {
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
        "power": "#c0392b",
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
    DARK_THEME: {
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
        "power": "#e74c3c",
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


def normalize_theme(theme: str) -> str:
    """Normalize and validate a theme name against supported palettes."""
    key = (theme or "").strip().lower()
    if key not in PALETTES:
        raise ValueError(f"Unsupported theme: '{theme}'. Use 'light' or 'dark'.")
    return key


def get_palette(theme: str = DEFAULT_THEME) -> dict[str, str]:
    """Return the color palette dictionary for the requested theme."""
    return PALETTES[normalize_theme(theme)]


def get_app_stylesheet(theme: str = DEFAULT_THEME) -> str:
    """Build the unified Qt stylesheet for the entire desktop application."""
    p = get_palette(theme)
    return f"""
        QMainWindow, QDialog, QMessageBox {{
            background-color: {p['bg_window']};
            color: {p['text']};
        }}
        QWidget {{
            color: {p['text']};
        }}
        QWidget#tab_page {{
            background-color: {p['bg_window']};
        }}
        QWidget#theme_container {{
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
        QFrame#stats_frame {{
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
        QPushButton#btn_primary {{
            background-color: {p['accent']};
            color: #ffffff;
            border: none;
        }}
        QPushButton#btn_primary:hover {{
            background-color: {p['accent_hover']};
        }}
        QPushButton#btn_start {{
            background-color: {p['start_bg']};
            color: #ffffff;
            border: none;
        }}
        QPushButton#btn_start:hover {{
            background-color: {p['start_hover']};
        }}
        QPushButton#btn_start:disabled {{
            background-color: {p['start_disabled_bg']};
            color: {p['start_disabled_fg']};
        }}
        QPushButton#btn_stop {{
            background-color: {p['stop_bg']};
            color: #ffffff;
            border: none;
        }}
        QPushButton#btn_stop:hover {{
            background-color: {p['stop_hover']};
        }}
        QPushButton#btn_stop:disabled {{
            background-color: {p['stop_disabled_bg']};
            color: {p['stop_disabled_fg']};
        }}
        QPushButton#btn_export:checked {{
            background-color: {p['export_on_bg']};
            color: #ffffff;
            border: 1px solid {p['export_on_border']};
        }}
        QPushButton#btn_export:checked:hover {{
            background-color: {p['export_on_hover']};
        }}
        QPushButton#btn_theme {{
            padding: 4px 12px;
        }}
    """


def apply_pyqtgraph_theme(
    graphics_widget: pg.GraphicsLayoutWidget,
    plots: dict,
    curves: dict,
    plot_configs: list[tuple[str, str, str, str, str]],
    theme: str = DEFAULT_THEME,
):
    """Update background, axes, labels, and curve colors of live PyQtGraph widgets.

    plot_configs: list of tuples (key, title, palette_color_key, y_label, x_label).
    """
    p = get_palette(theme)
    pg.setConfigOption("background", p["plot_bg"])
    pg.setConfigOption("foreground", p["plot_fg"])
    graphics_widget.setBackground(p["plot_bg"])

    axis_pen = pg.mkPen(color=p["plot_axis"])
    text_pen = pg.mkPen(color=p["plot_fg"])

    for key, title, color_key, y_label, x_label in plot_configs:
        plot = plots.get(key)
        if plot is not None:
            plot.setTitle(title, color=p["plot_fg"])
            plot.setLabel("left", y_label, color=p["plot_fg"])
            plot.setLabel("bottom", x_label, color=p["plot_fg"])
            for side in ("left", "bottom"):
                axis = plot.getAxis(side)
                axis.setPen(axis_pen)
                axis.setTextPen(text_pen)

        curve = curves.get(key)
        if curve is not None:
            curve.setPen(pg.mkPen(color=p[color_key], width=2))
