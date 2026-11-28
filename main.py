import sys
import os
import logging

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon

from src.app import FilamentManagerApp
from src.ui.lang import tr, _load_lang
from src.utils.error_logger import ErrorLogger


def main():
    """Application entry point: create the QApplication and run the app."""
    # Load language first
    _load_lang()

    # Setup error logging first
    ErrorLogger.setup_logging()

    # Create the Qt application
    app = QApplication(sys.argv)
    app.setApplicationName(tr('title'))
    app.setOrganizationName('Tuxxle')

    # Set application icon
    try:
        icon_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            'src', 'assets', 'logo.png')
        if os.path.exists(icon_path):
            app.setWindowIcon(QIcon(icon_path))
    except Exception as e:
        logging.warning(f"Could not load application icon: {e}")

    # Instantiate and run the application
    manager = FilamentManagerApp(app)
    manager.run()


if __name__ == "__main__":
    main()
