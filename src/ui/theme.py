"""
Theme configuration for the 3D Filament Manager application.

This module provides functions to apply light and dark visual themes to the
PySide6-based user interface using Qt Style Sheets (QSS). The theming is
applied consistently across all widgets to ensure a cohesive look and feel.
"""

DARK_STYLESHEET = """
QWidget {
    background-color: #2b2b2b;
    color: #ffffff;
    selection-background-color: #1e88e5;
    selection-color: #ffffff;
}
QMainWindow::separator {
    background: #1e88e5;
    width: 4px;
}
QMenuBar {
    background-color: #2b2b2b;
    color: #ffffff;
}
QMenuBar::item:selected {
    background-color: #3b3b3b;
}
QMenu {
    background-color: #2b2b2b;
    color: #ffffff;
    border: 1px solid #3b3b3b;
}
QMenu::item:selected {
    background-color: #1e88e5;
}
QMenu::item:disabled {
    color: #777777;
}
QPushButton {
    background-color: #3b3b3b;
    color: #ffffff;
    border: 1px solid #555555;
    border-radius: 3px;
    padding: 5px 12px;
}
QPushButton:hover {
    background-color: #4b4b4b;
}
QPushButton:pressed {
    background-color: #1e88e5;
}
QPushButton:disabled {
    color: #777777;
    background-color: #333333;
}
QPushButton#redButton {
    background-color: #c62828;
    color: #ffffff;
    font-weight: bold;
}
QPushButton#redButton:hover {
    background-color: #e53935;
}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit, QTextEdit, QTextBrowser {
    background-color: #3b3b3b;
    color: #ffffff;
    border: 1px solid #555555;
    border-radius: 2px;
    padding: 3px;
}
QComboBox QAbstractItemView {
    background-color: #3b3b3b;
    color: #ffffff;
    selection-background-color: #1e88e5;
}
QTableWidget {
    background-color: #3b3b3b;
    alternate-background-color: #353535;
    color: #ffffff;
    gridline-color: #4b4b4b;
    border: none;
}
QTableWidget::item:selected {
    background-color: #1e88e5;
    color: #ffffff;
}
QHeaderView::section {
    background-color: #3b3b3b;
    color: #ffffff;
    padding: 4px;
    border: none;
    border-right: 1px solid #4b4b4b;
    border-bottom: 1px solid #4b4b4b;
}
QTabWidget::pane {
    border: 1px solid #3b3b3b;
}
QTabBar::tab {
    background-color: #2b2b2b;
    color: #ffffff;
    padding: 6px 14px;
    border: 1px solid #3b3b3b;
}
QTabBar::tab:selected {
    background-color: #1e88e5;
}
QTabBar::tab:hover:!selected {
    background-color: #3b3b3b;
}
QGroupBox {
    border: 1px solid #555555;
    border-radius: 4px;
    margin-top: 8px;
    padding-top: 10px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 8px;
    color: #ffffff;
}
QStatusBar {
    background-color: #2b2b2b;
    color: #ffffff;
}
QScrollBar:vertical {
    background: #2b2b2b;
    width: 12px;
}
QScrollBar::handle:vertical {
    background: #4b4b4b;
    min-height: 20px;
    border-radius: 6px;
}
QScrollBar:horizontal {
    background: #2b2b2b;
    height: 12px;
}
QScrollBar::handle:horizontal {
    background: #4b4b4b;
    min-width: 20px;
    border-radius: 6px;
}
QScrollBar::add-line, QScrollBar::sub-line {
    height: 0px;
    width: 0px;
}
QToolTip {
    background-color: #3b3b3b;
    color: #ffffff;
    border: 1px solid #555555;
}
QProgressDialog, QMessageBox, QDialog {
    background-color: #2b2b2b;
}
"""

LIGHT_STYLESHEET = """
QPushButton#redButton {
    background-color: #c62828;
    color: #ffffff;
    font-weight: bold;
}
QPushButton#redButton:hover {
    background-color: #e53935;
}
QTableWidget::item:selected {
    background-color: #0078d7;
    color: #ffffff;
}
QHeaderView::section {
    background-color: #f0f0f0;
    padding: 4px;
    border: none;
    border-right: 1px solid #d0d0d0;
    border-bottom: 1px solid #d0d0d0;
}
"""


def apply_dark_theme(app) -> None:
    """
    Apply the dark theme to the application.

    Args:
        app: The QApplication (or any widget) to apply the stylesheet to.
    """
    app.setStyleSheet(DARK_STYLESHEET)


def apply_light_theme(app) -> None:
    """
    Apply the light theme to the application.

    Args:
        app: The QApplication (or any widget) to apply the stylesheet to.
    """
    app.setStyleSheet(LIGHT_STYLESHEET)


def get_theme() -> dict:
    """
    Get the current theme color settings.

    Returns:
        dict: A dictionary containing the theme color palettes.
    """
    return {
        'dark_mode': {
            'bg': '#2b2b2b',
            'fg': '#ffffff',
            'accent': '#1e88e5',
            'entry_bg': '#3b3b3b',
            'button_bg': '#3b3b3b',
            'button_fg': '#ffffff',
            'button_active_bg': '#1e88e5',
            'button_active_fg': '#ffffff',
            'tree_bg': '#3b3b3b',
            'tree_fg': '#ffffff',
            'tree_selected_bg': '#1e88e5',
            'tree_selected_fg': '#ffffff',
        },
        'light_mode': {
            'bg': '#f0f0f0',
            'fg': '#000000',
            'accent': '#0078d7',
            'entry_bg': '#ffffff',
            'button_bg': '#f0f0f0',
            'button_fg': '#000000',
            'button_active_bg': '#e5f3ff',
            'button_active_fg': '#000000',
            'tree_bg': '#ffffff',
            'tree_fg': '#000000',
            'tree_selected_bg': '#0078d7',
            'tree_selected_fg': '#ffffff',
        },
    }
