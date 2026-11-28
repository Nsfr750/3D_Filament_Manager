"""
Filament image management.

Handles storing, converting and lazily loading filament images. Images are
kept in the application data directory and referenced from the filament's
``<image>`` metadata field. Conversion and resizing are done with Wand
(ImageMagick); Qt's QPixmap is used for display.

Lazy loading: images are only decoded when a filament is actually displayed
and are kept in a small LRU cache so frequently viewed spools stay fast.
"""
import os
import logging
import shutil
from collections import OrderedDict
from typing import Optional

from ..config import APP_DATA_DIR

logger = logging.getLogger(__name__)

IMAGE_DIR = os.path.join(APP_DATA_DIR, "images")
MAX_IMAGE_SIZE = 320  # px, longest side for stored/displayed images
SUPPORTED_EXTENSIONS = {'.png', '.gif', '.jpg', '.jpeg', '.bmp', '.webp', '.tif', '.tiff'}
# Formats QPixmap can read directly (no conversion needed without Wand)
_QT_NATIVE = {'.png', '.gif', '.jpg', '.jpeg', '.bmp'}

try:
    from wand.image import Image as WandImage
    HAS_WAND = True
except ImportError:  # pragma: no cover - depends on system ImageMagick
    WandImage = None
    HAS_WAND = False
    logger.debug("Wand not available - image conversion limited to PNG/GIF copy")


def ensure_image_dir() -> None:
    """Create the image directory if it does not exist."""
    os.makedirs(IMAGE_DIR, exist_ok=True)


def _filament_base_name(filament_filename: str) -> str:
    """Return a filesystem-safe base name for a filament's image file."""
    base = filament_filename
    for suffix in ('.xml.fdm_material', '.fdm_material', '.xml'):
        if base.lower().endswith(suffix):
            base = base[:-len(suffix)]
            break
    return "".join(c if c.isalnum() or c in '_-.' else '_' for c in base)


def get_image_path(image_name: str) -> Optional[str]:
    """
    Return the absolute path of a stored image, or None if it doesn't exist.

    Args:
        image_name: File name stored in the filament's ``image`` field.
    """
    if not image_name:
        return None
    path = os.path.join(IMAGE_DIR, image_name)
    return path if os.path.exists(path) else None


def set_filament_image(filament_filename: str, source_path: str) -> Optional[str]:
    """
    Store an image for a filament, converting to PNG when needed.

    Args:
        filament_filename: Filename of the filament the image belongs to.
        source_path: Path of the image chosen (or dropped) by the user.

    Returns:
        The stored image file name to save in the filament's ``image``
        field, or None if the image could not be processed.
    """
    ensure_image_dir()
    ext = os.path.splitext(source_path)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        logger.warning(f"Unsupported image format: {ext}")
        return None

    dest_name = _filament_base_name(filament_filename) + ".png"
    dest_path = os.path.join(IMAGE_DIR, dest_name)

    try:
        if ext in _QT_NATIVE and not HAS_WAND:
            # Natively-readable formats can be used as-is without a converter
            shutil.copyfile(source_path, dest_path)
        elif HAS_WAND:
            with WandImage(filename=source_path) as img:
                # Normalize orientation and shrink oversized images
                img.auto_orient()
                if max(img.width, img.height) > MAX_IMAGE_SIZE:
                    img.transform(resize=f"{MAX_IMAGE_SIZE}x{MAX_IMAGE_SIZE}>")
                img.format = 'png'
                img.save(filename=dest_path)
        else:
            # No converter and non-native format: cannot process
            logger.warning(f"Cannot convert {ext} image without Wand/ImageMagick")
            return None
        return dest_name
    except Exception as e:
        logger.error(f"Failed to store image for {filament_filename}: {e}")
        return None


def remove_filament_image(image_name: str) -> bool:
    """
    Delete a stored filament image.

    Args:
        image_name: File name stored in the filament's ``image`` field.

    Returns:
        True if the file was removed, False otherwise.
    """
    path = get_image_path(image_name)
    if path:
        try:
            os.remove(path)
            return True
        except OSError as e:
            logger.error(f"Failed to remove image {image_name}: {e}")
    return False


class ImageCache:
    """
    Small LRU cache of QPixmap objects for lazy image loading.

    Images are decoded only when requested by the UI and the most recently
    used ``size`` images are kept alive.
    """

    def __init__(self, size: int = 30):
        self.size = size
        self._cache: "OrderedDict[str, object]" = OrderedDict()

    def get(self, image_name: str):
        """
        Return a QPixmap for a stored image, loading it lazily.

        Args:
            image_name: File name stored in the filament's ``image`` field.

        Returns:
            A QPixmap, or None when unavailable.
        """
        from PySide6.QtGui import QPixmap
        from PySide6.QtCore import Qt

        if image_name in self._cache:
            self._cache.move_to_end(image_name)
            return self._cache[image_name]

        path = get_image_path(image_name)
        if not path:
            return None

        pixmap = QPixmap(path)
        if pixmap.isNull():
            logger.error(f"Failed to load image {image_name}")
            return None
        if max(pixmap.width(), pixmap.height()) > MAX_IMAGE_SIZE:
            pixmap = pixmap.scaled(
                MAX_IMAGE_SIZE, MAX_IMAGE_SIZE,
                Qt.KeepAspectRatio, Qt.SmoothTransformation)

        if len(self._cache) >= self.size:
            self._cache.popitem(last=False)
        self._cache[image_name] = pixmap
        return pixmap

    def invalidate(self, image_name: str) -> None:
        """Drop a cached image (e.g. after it was replaced)."""
        self._cache.pop(image_name, None)
