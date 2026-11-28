"""
Settings dialog for the 3D Filament Manager (PySide6).

Allows users to configure theme, language, backup preferences, inventory
thresholds and directory paths.
"""
import os
from typing import Any, Callable, Dict

from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog,
    QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QRadioButton, QSpinBox, QTabWidget, QVBoxLayout, QWidget,
)

from src.ui.lang import tr


class SettingsDialog(QDialog):
    """
    A dialog for managing application settings.

    This dialog allows users to configure various application settings
    such as theme, language, and backup preferences.

    Args:
        parent: The parent window.
        settings: Current application settings.
        on_save: Callback function to call when settings are saved.
    """

    def __init__(self, parent, settings: Dict[str, Any],
                 on_save: Callable[[Dict[str, Any]], None]):
        super().__init__(parent)
        self.settings = settings.copy()
        self.on_save = on_save

        self.setWindowTitle(tr('settings'))
        self.setModal(True)
        self.resize(600, 500)

        self._create_widgets()
        self.exec()

    def _create_widgets(self) -> None:
        """Create and layout the settings dialog widgets."""
        layout = QVBoxLayout(self)

        notebook = QTabWidget(self)
        layout.addWidget(notebook, 1)

        general_tab = QWidget(notebook)
        notebook.addTab(general_tab, tr('general'))
        self._create_general_tab(general_tab)

        backup_tab = QWidget(notebook)
        notebook.addTab(backup_tab, tr('backup'))
        self._create_backup_tab(backup_tab)

        paths_tab = QWidget(notebook)
        notebook.addTab(paths_tab, tr('paths'))
        self._create_paths_tab(paths_tab)

        buttons = QDialogButtonBox(self)
        save_btn = buttons.addButton(tr('save'), QDialogButtonBox.AcceptRole)
        save_btn.clicked.connect(self._on_save)
        buttons.addButton(tr('cancel'), QDialogButtonBox.RejectRole)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _create_general_tab(self, parent: QWidget) -> None:
        """Create the General settings tab."""
        layout = QVBoxLayout(parent)

        # Theme settings
        theme_group = QGroupBox(tr('appearance'), parent)
        theme_layout = QVBoxLayout(theme_group)
        self.dark_mode_check = QCheckBox(
            tr('dark_mode'), theme_group)
        self.dark_mode_check.setChecked(self.settings.get('dark_mode', True))
        theme_layout.addWidget(self.dark_mode_check)
        layout.addWidget(theme_group)

        # Language settings
        lang_group = QGroupBox(tr('language'), parent)
        lang_layout = QVBoxLayout(lang_group)
        current_lang = self.settings.get('language', 'en')
        self._lang_buttons = {}
        for code, name in (('en', 'English'), ('it', 'Italiano')):
            rb = QRadioButton(name, lang_group)
            rb.setChecked(code == current_lang)
            lang_layout.addWidget(rb)
            self._lang_buttons[code] = rb
        layout.addWidget(lang_group)

        # Inventory settings
        inventory_group = QGroupBox(tr('inventory'), parent)
        inventory_layout = QVBoxLayout(inventory_group)
        inventory_layout.addWidget(QLabel(tr('low_stock_threshold')))
        self.low_stock_spin = QDoubleSpinBox(inventory_group)
        self.low_stock_spin.setRange(0, 100)
        self.low_stock_spin.setSingleStep(5)
        self.low_stock_spin.setValue(
            float(self.settings.get('low_stock_threshold', 20.0)))
        inventory_layout.addWidget(self.low_stock_spin)
        note = QLabel(tr('low_stock_threshold_note'), inventory_group)
        note.setWordWrap(True)
        inventory_layout.addWidget(note)
        layout.addWidget(inventory_group)

        layout.addStretch(1)

    def _create_backup_tab(self, parent: QWidget) -> None:
        """Create the Backup settings tab."""
        layout = QVBoxLayout(parent)
        backup_settings = self.settings.get('backup', {})

        self.backup_enabled_check = QCheckBox(tr('enable_backups'), parent)
        self.backup_enabled_check.setChecked(
            backup_settings.get('enabled', True))
        layout.addWidget(self.backup_enabled_check)

        layout.addWidget(QLabel(tr('backup_frequency'), parent))
        current_freq = backup_settings.get('frequency', 'daily')
        self._freq_buttons = {}
        for value in ('on_startup', 'daily', 'weekly', 'monthly'):
            rb = QRadioButton(tr(value), parent)
            rb.setChecked(value == current_freq)
            layout.addWidget(rb)
            self._freq_buttons[value] = rb

        layout.addWidget(QLabel(tr('max_backups_to_keep'), parent))
        self.max_backups_spin = QSpinBox(parent)
        self.max_backups_spin.setRange(1, 100)
        self.max_backups_spin.setValue(
            int(backup_settings.get('max_backups', 10)))
        layout.addWidget(self.max_backups_spin)

        layout.addStretch(1)

    def _create_paths_tab(self, parent: QWidget) -> None:
        """Create the Paths settings tab."""
        layout = QFormLayout(parent)
        paths_settings = self.settings.get('paths', {})

        self.backup_dir_edit, backup_browse = self._path_row(
            parent, paths_settings.get('backup_dir', ''),
            tr('select_backup_directory'))
        backup_label = QLabel(tr('backup_directory'), parent)
        font = backup_label.font()
        font.setBold(True)
        backup_label.setFont(font)
        layout.addRow(backup_label)
        layout.addRow(self._wrap_row(self.backup_dir_edit, backup_browse))

        self.fdm_dir_edit, fdm_browse = self._path_row(
            parent, paths_settings.get('fdm_dir', ''),
            tr('select_fdm_directory'))
        fdm_label = QLabel(tr('fdm_files_directory'), parent)
        fdm_label.setFont(font)
        layout.addRow(fdm_label)
        layout.addRow(self._wrap_row(self.fdm_dir_edit, fdm_browse))

        note = QLabel(tr('default_paths_note'), parent)
        note.setWordWrap(True)
        layout.addRow(note)

    def _path_row(self, parent, value: str, dialog_title: str):
        """Create a path entry plus its browse button."""
        entry = QLineEdit(value, parent)
        browse = QPushButton(tr('browse'), parent)
        browse.clicked.connect(
            lambda _c=False, e=entry, t=dialog_title: self._browse_dir(e, t))
        return entry, browse

    @staticmethod
    def _wrap_row(entry: QLineEdit, browse: QPushButton) -> QWidget:
        """Wrap an entry and a browse button in a horizontal widget."""
        row = QWidget()
        hbox = QHBoxLayout(row)
        hbox.setContentsMargins(0, 0, 0, 0)
        hbox.addWidget(entry, 1)
        hbox.addWidget(browse)
        return row

    def _browse_dir(self, entry: QLineEdit, title: str) -> None:
        """Open a directory picker and store the result in the entry."""
        dir_path = QFileDialog.getExistingDirectory(
            self, title, entry.text() or os.path.expanduser('~'))
        if dir_path:
            entry.setText(dir_path)

    def _on_save(self) -> None:
        """Handle save button click."""
        self.settings['dark_mode'] = self.dark_mode_check.isChecked()
        self.settings['language'] = next(
            code for code, rb in self._lang_buttons.items() if rb.isChecked())
        self.settings['low_stock_threshold'] = self.low_stock_spin.value()

        self.settings['backup'] = {
            'enabled': self.backup_enabled_check.isChecked(),
            'frequency': next(
                value for value, rb in self._freq_buttons.items()
                if rb.isChecked()),
            'max_backups': self.max_backups_spin.value(),
            'backup_on_startup': True,
            'backup_on_exit': True,
            'include_logs': True,
            'backup_dir': self.backup_dir_edit.text() or 'backups',
        }

        self.settings['paths'] = {
            'backup_dir': self.backup_dir_edit.text() or 'backups',
            'fdm_dir': self.fdm_dir_edit.text() or os.path.join(
                os.path.expanduser('~'), '.3d_filament_manager', 'fdm'),
        }

        self.on_save(self.settings)
        self.accept()


def show_settings_dialog(parent, settings: Dict[str, Any],
                         on_save: Callable[[Dict[str, Any]], None]) -> None:
    """
    Show the settings dialog.

    Args:
        parent: The parent window.
        settings: Current application settings.
        on_save: Callback function called with new settings when saved.
    """
    SettingsDialog(parent, settings, on_save)
