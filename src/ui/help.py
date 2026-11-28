"""
Help dialog for the 3D Filament Manager (PySide6).

Provides usage instructions in a scrollable bulleted list. The logo is
resized with Wand (ImageMagick) - no PIL/Pillow.
"""
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QVBoxLayout, QWidget,
)
from wand.image import Image as WandImage

from .lang import tr


def show_help_dialog(parent, dark_mode=False):
    """
    Display the Help dialog box with application usage instructions.

    Args:
        parent: The parent widget that will own this dialog.
        dark_mode: If True, the app dark theme is already applied
                   (kept for API compatibility).
    """
    dialog = QDialog(parent)
    dialog.setWindowTitle(tr('help_dialog_title'))
    dialog.setModal(True)
    dialog.setMinimumSize(600, 400)

    container = QHBoxLayout(dialog)

    # Logo (resized with Wand, no PIL)
    try:
        logo_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(
                os.path.abspath(__file__)))),
            'assets', 'logo.png')
        if os.path.exists(logo_path):
            with WandImage(filename=logo_path) as img:
                img.resize(80, 80)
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
    content_layout = QVBoxLayout()
    container.addLayout(content_layout, 1)

    title_label = QLabel(tr('help_title'), dialog)
    title_font = title_label.font()
    title_font.setPointSize(14)
    title_font.setBold(True)
    title_label.setFont(title_font)
    content_layout.addWidget(title_label)

    help_items = [
        tr('help_main_list'),
        tr('help_sort'),
        tr('help_search'),
        tr('help_select'),
        tr('help_add'),
        tr('help_edit'),
        tr('help_import_export'),
    ]

    # Scrollable list of help items
    scroll = QScrollArea(dialog)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    scroll_content = QWidget()
    scroll_layout = QVBoxLayout(scroll_content)
    scroll_layout.setAlignment(Qt.AlignTop)

    for item_text in help_items:
        row = QHBoxLayout()
        bullet = QLabel("●", scroll_content)
        bullet.setStyleSheet("color: #4285F4;")
        bullet.setFixedWidth(15)
        bullet.setAlignment(Qt.AlignTop)
        row.addWidget(bullet)
        label = QLabel(item_text, scroll_content)
        label.setWordWrap(True)
        row.addWidget(label, 1)
        scroll_layout.addLayout(row)

    scroll.setWidget(scroll_content)
    content_layout.addWidget(scroll, 1)

    # Close button (bottom right, red with white text)
    close_row = QHBoxLayout()
    close_row.addStretch(1)
    close_btn = QPushButton(tr('close'), dialog, clicked=dialog.accept)
    close_btn.setObjectName('redButton')
    close_row.addWidget(close_btn)
    content_layout.addLayout(close_row)

    dialog.resize(600, 500)
    dialog.exec()
