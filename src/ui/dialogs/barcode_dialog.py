"""
Barcode Dialog (PySide6)

This module provides a dialog for barcode generation and scanning.

Decoding uses pyzbar with raw grayscale pixels produced by Wand
(ImageMagick) - no PIL/Pillow involved. Generating uses python-barcode's
SVGWriter rasterized with Wand, again avoiding PIL.
"""
import logging
from typing import Callable, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QScrollArea, QVBoxLayout,
)

logger = logging.getLogger(__name__)


def _svg_to_png(svg_bytes: bytes, resolution: int = 300) -> bytes:
    """Rasterize SVG bytes to PNG bytes using Wand (ImageMagick)."""
    from wand.image import Image as WandImage
    with WandImage(blob=svg_bytes, format='svg',
                   resolution=resolution) as img:
        img.format = 'png'
        return img.make_blob()


class BarcodeDialog(QDialog):
    """
    A dialog for barcode-related operations.

    This dialog provides functionality for:
    - Generating barcodes for filaments
    - Scanning barcodes to identify filaments
    - Managing barcode-filament associations
    """

    def __init__(self, parent, on_scan_callback: Optional[Callable] = None):
        """
        Initialize the BarcodeDialog.

        Args:
            parent: The parent widget
            on_scan_callback: Optional callback function when a barcode is scanned
        """
        super().__init__(parent)
        self.parent = parent
        self.on_scan_callback = on_scan_callback
        self._last_barcode_svg: Optional[bytes] = None

        self.setWindowTitle("Barcode Utility")
        self.setModal(True)
        self.resize(500, 340)

        self._create_widgets()
        self.exec()

    def _create_widgets(self) -> None:
        """Create and arrange the dialog widgets."""
        layout = QVBoxLayout(self)

        # Barcode input
        input_row = QHBoxLayout()
        input_row.addWidget(QLabel("Enter barcode text:"))
        self.barcode_entry = QLineEdit(self)
        self.barcode_entry.returnPressed.connect(self._on_generate)
        input_row.addWidget(self.barcode_entry, 1)
        layout.addLayout(input_row)

        # Buttons
        btn_row = QHBoxLayout()
        self.scan_btn = QPushButton("Scan Barcode", self, clicked=self._on_scan)
        btn_row.addWidget(self.scan_btn)
        btn_row.addWidget(QPushButton(
            "Generate Barcode", self, clicked=self._on_generate))
        self.save_btn = QPushButton(
            "Save Barcode", self, clicked=self._save_barcode)
        self.save_btn.setEnabled(False)
        btn_row.addWidget(self.save_btn)
        btn_row.addStretch(1)
        layout.addLayout(btn_row)

        # Barcode display area (scrollable)
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        self.barcode_label = QLabel(scroll)
        self.barcode_label.setAlignment(Qt.AlignCenter)
        scroll.setWidget(self.barcode_label)
        layout.addWidget(scroll, 1)

        # Status bar
        self.status_label = QLabel("Ready", self)
        layout.addWidget(self.status_label)

    # ------------------------------------------------------------------
    # Scanning (Wand -> raw grayscale bytes -> pyzbar)
    # ------------------------------------------------------------------
    def _on_scan(self) -> None:
        """Handle barcode scan event."""
        try:
            file_path, _filter = QFileDialog.getOpenFileName(
                self, "Select Barcode Image", '',
                "Image files (*.png *.jpg *.jpeg *.bmp *.tiff);;"
                "All files (*.*)")
            if not file_path:
                return  # User cancelled

            self.show_status("Scanning barcode...", "blue")

            # Import pyzbar only when needed
            from pyzbar.pyzbar import decode
            from wand.image import Image as WandImage

            # Convert to 8-bit grayscale raw bytes with Wand (no PIL)
            with WandImage(filename=file_path) as img:
                img.colorspace = 'gray'
                img.depth = 8
                width, height = img.width, img.height
                pixels = img.export_pixels(channel_map='I', storage='char')

            decoded_objects = decode((pixels, width, height))
            if not decoded_objects:
                self.show_error("No barcode found in the selected image")
                return

            # Get the first barcode found
            barcode_data = decoded_objects[0].data.decode('utf-8')
            barcode_type = decoded_objects[0].type

            # Update the entry field with the scanned barcode
            self.barcode_entry.setText(barcode_data)

            # Display the scanned image (Qt reads it natively)
            self._display_image(QPixmap(file_path))

            # Call the callback if provided
            if self.on_scan_callback:
                self.on_scan_callback(barcode_data)

            self.show_success(f"Scanned {barcode_type} barcode: {barcode_data}")

        except ImportError:
            self.show_error(
                "pyzbar or Wand not installed. "
                "Install with: pip install pyzbar Wand")
        except Exception as e:
            self.show_error(f"Error scanning barcode: {str(e)}")

    # ------------------------------------------------------------------
    # Generating (python-barcode SVGWriter -> Wand rasterize)
    # ------------------------------------------------------------------
    def _on_generate(self) -> None:
        """Handle generate barcode event."""
        barcode_text = self.barcode_entry.text().strip()
        if not barcode_text:
            self.show_error("Please enter text to generate barcode")
            return

        try:
            self.show_status("Generating barcode...", "blue")

            import barcode
            from barcode.writer import SVGWriter

            barcode_class = barcode.get_barcode_class("code128")
            barcode_instance = barcode_class(
                barcode_text, writer=SVGWriter())

            # Render the barcode to SVG in memory
            import io
            buffer = io.BytesIO()
            barcode_instance.write(buffer, options={
                'write_text': True,
                'module_width': 0.2,
                'module_height': 15,
                'font_size': 10,
                'text_distance': 5,
            })
            self._last_barcode_svg = buffer.getvalue()

            # Rasterize the SVG with Wand and display it
            pixmap = QPixmap()
            pixmap.loadFromData(_svg_to_png(self._last_barcode_svg))
            self._display_image(pixmap)
            self.save_btn.setEnabled(True)
            self.show_success("Barcode generated successfully!")

        except ImportError:
            self.show_error(
                "python-barcode not installed. "
                "Install with: pip install python-barcode")
        except Exception as e:
            self.show_error(f"Error generating barcode: {str(e)}")

    def _display_image(self, pixmap: QPixmap) -> None:
        """Display an image pixmap scaled to a reasonable size."""
        if pixmap.isNull():
            self.show_error("Could not load image")
            return
        max_size = (400, 200)
        if pixmap.width() > max_size[0] or pixmap.height() > max_size[1]:
            pixmap = pixmap.scaled(
                max_size[0], max_size[1],
                Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.barcode_label.setPixmap(pixmap)

    # ------------------------------------------------------------------
    # Saving
    # ------------------------------------------------------------------
    def _save_barcode(self) -> None:
        """Save the generated barcode to a file."""
        if not self._last_barcode_svg:
            self.show_error("No barcode to save")
            return

        try:
            save_path, selected = QFileDialog.getSaveFileName(
                self, "Save Barcode", "barcode.svg",
                "SVG files (*.svg);;PNG files (*.png);;All files (*.*)")
            if not save_path:
                return

            if save_path.lower().endswith('.png'):
                # Rasterize the SVG to PNG with Wand
                with open(save_path, 'wb') as f:
                    f.write(_svg_to_png(self._last_barcode_svg))
            else:
                with open(save_path, 'wb') as f:
                    f.write(self._last_barcode_svg)

            self.show_success(f"Barcode saved to {save_path}")

        except Exception as e:
            self.show_error(f"Error saving barcode: {str(e)}")
            logger.exception("Failed to save barcode")

    # ------------------------------------------------------------------
    # Status helpers
    # ------------------------------------------------------------------
    def show_status(self, message: str, color: str = "") -> None:
        """Display a status message with an optional color."""
        self.status_label.setText(message)
        self.status_label.setStyleSheet(
            f"color: {color};" if color else "")

    def show_error(self, message: str) -> None:
        """Display an error message."""
        self.show_status(message, "red")

    def show_success(self, message: str) -> None:
        """Display a success message."""
        self.show_status(message, "green")
