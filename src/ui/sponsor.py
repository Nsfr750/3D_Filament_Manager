"""
Sponsor/donation dialog for the 3D Filament Manager (PySide6).

Shows ways to support the project: GitHub Sponsors, PayPal and Monero
(with QR code). The QR code matrix comes from the qrcode package and is
rasterized with Wand (ImageMagick) - no PIL/Pillow involved.
"""
import logging

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QPixmap
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout,
)

# Try to import qrcode + wand for QR code generation
try:
    import qrcode
    from wand.color import Color
    from wand.drawing import Drawing
    from wand.image import Image
    HAS_QRCODE = True
except ImportError:
    qrcode = None
    HAS_QRCODE = False
    logging.debug("qrcode/wand not available - QR code will be disabled")

logger = logging.getLogger(__name__)

MONERO_ADDRESS = (
    "47Jc6MC47WJVFhiQFYwHyBNQP5BEsjUPG6tc8R37FwcTY8K5Y3LvFzveSXoGiaDQSxDrn"
    "CUBJ5WBj6Fgmsfix8VPD4w3gXF")


def _link_label(parent, url: str) -> QLabel:
    """Create a clickable link label that opens URLs in the web browser."""
    label = QLabel(f'<a href="{url}">{url}</a>', parent)
    label.setOpenExternalLinks(True)
    label.setTextInteractionFlags(Qt.TextBrowserInteraction)
    return label


class SponsorDialog(QDialog):
    """Dialog showing donation/sponsorship options."""

    def __init__(self, parent=None, language_manager=None, dark_mode=False):
        """
        Initialize the sponsor dialog.

        Args:
            parent: Parent widget.
            language_manager: Optional language manager providing ``tr()``.
            dark_mode: Kept for API compatibility (theme is global).
        """
        super().__init__(parent)
        self.parent = parent
        self.language_manager = language_manager
        self.dark_mode = dark_mode
        self.tr = (language_manager.tr if language_manager
                   else lambda key, default: default)

        self.setWindowTitle(self.tr("sponsor.window_title", "Support Development"))
        self.setModal(True)
        self.setMinimumSize(500, 400)

        layout = QVBoxLayout(self)

        title = QLabel(
            self.tr("sponsor.title", "Support 3D Filament Manager"), self)
        title_font = title.font()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        message = QLabel(
            self.tr(
                "sponsor.message",
                "If you find this application useful, please consider "
                "supporting its development.\n\nYour support helps cover "
                "hosting costs and encourages further development."),
            self)
        message.setWordWrap(True)
        message.setAlignment(Qt.AlignCenter)
        layout.addWidget(message)

        # GitHub Sponsors
        layout.addWidget(QLabel(
            self.tr("sponsor.links.github_sponsors", "GitHub Sponsors:"),
            self, alignment=Qt.AlignCenter))
        layout.addWidget(_link_label(
            self, "https://github.com/sponsors/Nsfr750"))

        # PayPal
        layout.addWidget(QLabel(
            self.tr("sponsor.links.paypal", "PayPal:"),
            self, alignment=Qt.AlignCenter))
        layout.addWidget(_link_label(self, "https://paypal.me/3dmega"))

        # Monero
        layout.addWidget(QLabel(
            self.tr("sponsor.monero.label", "Monero:"),
            self, alignment=Qt.AlignCenter))

        monero_label = QLabel("XMR XMR XMR XMR XMR XMR XMR XMR XMR XMR "
                              "XMR XMR XMR XMR XMR XMR XMR XMR", self)
        monero_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(monero_label)

        # QR code (qrcode matrix rasterized with Wand - no PIL)
        if HAS_QRCODE:
            try:
                qr = qrcode.QRCode(
                    error_correction=qrcode.constants.ERROR_CORRECT_L,
                    box_size=1,
                    border=4)
                qr.add_data(f'monero:{MONERO_ADDRESS}')
                qr.make(fit=True)

                matrix = qr.get_matrix()
                modules = len(matrix)
                scale = 6
                with Image(width=modules * scale, height=modules * scale,
                           background=Color('white')) as qr_img:
                    with Drawing() as draw:
                        draw.fill_color = Color('black')
                        for y, row in enumerate(matrix):
                            for x, cell in enumerate(row):
                                if cell:
                                    draw.rectangle(
                                        left=x * scale, top=y * scale,
                                        right=(x + 1) * scale,
                                        bottom=(y + 1) * scale)
                        draw(qr_img)
                    qr_img.format = 'png'
                    blob = qr_img.make_blob()

                qr_pixmap = QPixmap()
                qr_pixmap.loadFromData(blob)
                qr_label = QLabel(self)
                qr_label.setPixmap(qr_pixmap)
                qr_label.setAlignment(Qt.AlignCenter)
                layout.addWidget(qr_label)

                layout.addWidget(QPushButton(
                    self.tr("sponsor.copy_address", "Copy Address"), self,
                    clicked=lambda _c=False: self.copy_to_clipboard(
                        MONERO_ADDRESS)))
            except Exception as e:
                logging.error(f"Error generating QR code: {e}")
                logging.exception("QR code generation error")

        layout.addStretch(1)

        # Close button (bottom right, red with white text)
        close_row = QHBoxLayout()
        close_row.addStretch(1)
        close_btn = QPushButton(
            self.tr("sponsor.close", "Close"), self, clicked=self.accept)
        close_btn.setObjectName('redButton')
        close_row.addWidget(close_btn)
        layout.addLayout(close_row)

        self.exec()

    def copy_to_clipboard(self, text: str) -> None:
        """Copy text to clipboard and show confirmation."""
        QGuiApplication.clipboard().setText(text)
        QMessageBox.information(
            self,
            self.tr("sponsor.copied", "Copied"),
            self.tr("sponsor.address_copied", "Address copied to clipboard!"))


def show_sponsor_dialog(parent=None, language_manager=None, dark_mode=False):
    """Show the sponsor/donation dialog."""
    return SponsorDialog(parent, language_manager=language_manager,
                         dark_mode=dark_mode)
