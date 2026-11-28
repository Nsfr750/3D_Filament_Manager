"""
About dialog for the 3D Filament Manager (PySide6).

Displays application information including version, author, and a brief
description. The logo is resized with Wand (ImageMagick) - no PIL/Pillow.
"""
import os
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
)
from wand.image import Image as WandImage

from src.version import __version__ as APP_VERSION
from .lang import tr


def resource_path(relative_path):
    """Get absolute path to resource, works for dev and for PyInstaller."""
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(
            os.path.join(os.path.dirname(__file__), '..', '..'))
    return os.path.join(base_path, relative_path)


def show_about_dialog(parent, dark_mode=False):
    """
    Display the About dialog box with application information.

    Args:
        parent: The parent widget that will own this dialog.
        dark_mode: If True, the app dark theme is already applied
                   (kept for API compatibility).
    """
    dialog = QDialog(parent)
    dialog.setWindowTitle(tr('about_dialog_title'))
    dialog.setModal(True)
    dialog.setMinimumSize(500, 300)

    container = QHBoxLayout(dialog)

    # Logo (resized with Wand, no PIL)
    try:
        logo_path = resource_path(os.path.join('src', 'assets', 'logo.png'))
        if os.path.exists(logo_path):
            with WandImage(filename=logo_path) as img:
                img.resize(100, 100)
                img.format = 'png'
                pixmap = QPixmap()
                pixmap.loadFromData(img.make_blob())
            if not pixmap.isNull():
                logo_label = QLabel(dialog)
                logo_label.setPixmap(pixmap)
                logo_label.setAlignment(Qt.AlignTop)
                container.addWidget(logo_label)
    except Exception as e:
        print(f"Error loading logo: {e}")

    # Text content
    text_layout = QVBoxLayout()
    container.addLayout(text_layout, 1)

    title_label = QLabel(tr('app_title'), dialog)
    title_font = title_label.font()
    title_font.setPointSize(12)
    title_font.setBold(True)
    title_label.setFont(title_font)
    text_layout.addWidget(title_label)

    text_layout.addWidget(QLabel(f"{tr('version')}: {APP_VERSION}", dialog))
    text_layout.addWidget(QLabel(f"{tr('created_by')}: Nsfr750", dialog))

    description_label = QLabel(tr('about_description'), dialog)
    description_label.setWordWrap(True)
    text_layout.addWidget(description_label)
    text_layout.addStretch(1)

    # Close button (bottom right, red with white text)
    close_row = QHBoxLayout()
    close_row.addStretch(1)
    close_btn = QPushButton(tr('close'), dialog, clicked=dialog.accept)
    close_btn.setObjectName('redButton')
    close_row.addWidget(close_btn)
    text_layout.addLayout(close_row)

    dialog.resize(500, 300)
    dialog.exec()
