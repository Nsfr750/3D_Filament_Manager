"""
Backup management dialog for the 3D Filament Manager (PySide6).

Provides a user interface for creating, restoring, and managing backups.
"""
import logging
import os
import shutil
from datetime import datetime
from typing import Callable, Optional

from PySide6.QtWidgets import (
    QCheckBox, QDialog, QFileDialog, QGroupBox, QHBoxLayout, QLabel,
    QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from src.services.backup_service import backup_service
from src.config import backup_config, APP_NAME
from src.ui.lang import tr


class BackupDialog(QDialog):
    """Dialog for managing application backups."""

    def __init__(self, parent, on_backup_complete: Optional[Callable] = None):
        """
        Initialize the backup dialog.

        Args:
            parent: Parent window
            on_backup_complete: Optional callback when a backup is created
        """
        super().__init__(parent)
        self.parent = parent
        self.on_backup_complete = on_backup_complete
        self.logger = logging.getLogger(__name__)

        self.setWindowTitle(f"{tr('backup_management')} - {APP_NAME}")
        self.setModal(True)
        self.resize(800, 600)
        self.setMinimumSize(600, 400)

        self._create_widgets()
        self._load_backups()
        self.exec()

    def _create_widgets(self) -> None:
        """Create and arrange the dialog widgets."""
        layout = QVBoxLayout(self)

        # Backup controls frame
        ctrl_group = QGroupBox(tr('create_backup'), self)
        ctrl_layout = QVBoxLayout(ctrl_group)
        self.include_logs_check = QCheckBox(
            tr('include_logs'), ctrl_group)
        self.include_logs_check.setChecked(backup_config.include_logs)
        ctrl_layout.addWidget(self.include_logs_check)
        ctrl_layout.addWidget(QPushButton(
            tr('create_backup_now'), ctrl_group,
            clicked=self._create_backup))
        layout.addWidget(ctrl_group)

        # Restore frame
        restore_group = QGroupBox(tr('restore_backup'), self)
        restore_layout = QVBoxLayout(restore_group)

        self.backup_table = QTableWidget(0, 3, restore_group)
        self.backup_table.setHorizontalHeaderLabels(
            [tr('date'), tr('size'), tr('path')])
        self.backup_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.backup_table.setSelectionMode(QTableWidget.SingleSelection)
        self.backup_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.backup_table.verticalHeader().setVisible(False)
        self.backup_table.setColumnWidth(0, 150)
        self.backup_table.setColumnWidth(1, 100)
        self.backup_table.horizontalHeader().setStretchLastSection(True)
        self.backup_table.itemSelectionChanged.connect(
            self._on_selection_change)
        restore_layout.addWidget(self.backup_table, 1)

        # Button row
        btn_row = QHBoxLayout()
        self.restore_btn = QPushButton(
            tr('restore_selected'), restore_group,
            clicked=self._restore_backup)
        self.restore_btn.setEnabled(False)
        btn_row.addWidget(self.restore_btn)

        self.delete_btn = QPushButton(
            tr('delete_selected'), restore_group,
            clicked=self._delete_backup)
        self.delete_btn.setEnabled(False)
        btn_row.addWidget(self.delete_btn)

        btn_row.addWidget(QPushButton(
            tr('import_backup'), restore_group,
            clicked=self._import_backup))
        btn_row.addStretch(1)

        close_btn = QPushButton(tr('close'), restore_group, clicked=self.accept)
        close_btn.setObjectName('redButton')
        btn_row.addWidget(close_btn)
        restore_layout.addLayout(btn_row)

        layout.addWidget(restore_group, 1)

        # Status bar
        self.status_label = QLabel(self)
        layout.addWidget(self.status_label)

    def _load_backups(self) -> None:
        """Load and display the list of available backups."""
        self.backup_table.setRowCount(0)

        backups = backup_service.list_backups()
        backups.sort(key=lambda x: x['modified'], reverse=True)

        self.backup_table.setRowCount(len(backups))
        for row, backup in enumerate(backups):
            try:
                dt = datetime.fromisoformat(backup['modified'])
                date_str = dt.strftime('%Y-%m-%d %H:%M:%S')
                size_mb = backup['size_bytes'] / (1024 * 1024)
                for col, text in enumerate(
                        (date_str, f"{size_mb:.2f} MB", backup['path'])):
                    self.backup_table.setItem(
                        row, col, QTableWidgetItem(text))
            except Exception as e:
                self.logger.error(
                    f"Error loading backup {backup.get('path', 'unknown')}: {e}")

        count = len(backups)
        self._set_status(
            tr('no_backups_found') if count == 0
            else tr('backups_found', count=count))

    def _set_status(self, message: str) -> None:
        """Update the status label."""
        self.status_label.setText(message)

    def _selected_backup_path(self) -> Optional[str]:
        """Return the path stored in the selected backup row, if any."""
        items = self.backup_table.selectedItems()
        if not items:
            return None
        path_item = self.backup_table.item(items[0].row(), 2)
        return path_item.text() if path_item else None

    def _on_selection_change(self) -> None:
        """Handle selection changes in the backup list."""
        enabled = bool(self.backup_table.selectedItems())
        self.restore_btn.setEnabled(enabled)
        self.delete_btn.setEnabled(enabled)

    def _create_backup(self) -> None:
        """Create a new backup."""
        try:
            self._set_status(tr('creating_backup') + '...')
            from PySide6.QtWidgets import QApplication
            QApplication.processEvents()

            backup_path = backup_service.create_backup(
                include_logs=self.include_logs_check.isChecked())

            if backup_path:
                self._set_status(tr('backup_created_successfully'))
                self._load_backups()
                if self.on_backup_complete:
                    self.on_backup_complete(backup_path)
            else:
                self._set_status(tr('failed_to_create_backup'))

        except Exception as e:
            self.logger.error(f"Error creating backup: {e}", exc_info=True)
            QMessageBox.critical(
                self, tr('error'),
                tr('failed_to_create_backup_detailed', error=str(e)))
            self._set_status(tr('error_occurred'))

    def _restore_backup(self) -> None:
        """Restore the selected backup."""
        backup_path = self._selected_backup_path()
        if not backup_path:
            return

        if not os.path.exists(backup_path):
            QMessageBox.critical(
                self, tr('error'), tr('backup_file_not_found'))
            return

        answer = QMessageBox.question(
            self, tr('confirm_restore'), tr('confirm_restore_message'))
        if answer != QMessageBox.Yes:
            return

        try:
            self._set_status(tr('restoring_backup') + '...')
            from PySide6.QtWidgets import QApplication
            QApplication.processEvents()

            if backup_service.restore_backup(backup_path):
                self._set_status(tr('backup_restored_successfully'))
                QMessageBox.information(
                    self, tr('success'), tr('restore_completed_restart'))
                self.accept()
            else:
                self._set_status(tr('failed_to_restore_backup'))

        except Exception as e:
            self.logger.error(f"Error restoring backup: {e}", exc_info=True)
            QMessageBox.critical(
                self, tr('error'),
                tr('failed_to_restore_backup_detailed', error=str(e)))
            self._set_status(tr('error_occurred'))

    def _delete_backup(self) -> None:
        """Delete the selected backup."""
        backup_path = self._selected_backup_path()
        if not backup_path:
            return

        if not os.path.exists(backup_path):
            QMessageBox.critical(
                self, tr('error'), tr('backup_file_not_found'))
            return

        answer = QMessageBox.question(
            self, tr('confirm_delete'), tr('confirm_delete_backup'))
        if answer != QMessageBox.Yes:
            return

        try:
            os.remove(backup_path)
            self._set_status(tr('backup_deleted_successfully'))
            self._load_backups()

        except Exception as e:
            self.logger.error(f"Error deleting backup: {e}", exc_info=True)
            QMessageBox.critical(
                self, tr('error'),
                tr('failed_to_delete_backup_detailed', error=str(e)))
            self._set_status(tr('error_occurred'))

    def _import_backup(self) -> None:
        """Import a backup from a file."""
        file_path, _filter = QFileDialog.getOpenFileName(
            self, tr('select_backup_file'), '',
            f"{tr('backup_files')} (*.zip);;{tr('all_files')} (*.*)")
        if not file_path:
            return

        try:
            filename = os.path.basename(file_path)
            dest_path = os.path.join(backup_config.backup_dir, filename)

            # Ensure the destination filename is unique
            counter = 1
            base, ext = os.path.splitext(filename)
            while os.path.exists(dest_path):
                dest_path = os.path.join(
                    backup_config.backup_dir, f"{base}_{counter}{ext}")
                counter += 1

            shutil.copy2(file_path, dest_path)
            self._set_status(tr('backup_imported_successfully'))
            self._load_backups()

        except Exception as e:
            self.logger.error(f"Error importing backup: {e}", exc_info=True)
            QMessageBox.critical(
                self, tr('error'),
                tr('failed_to_import_backup_detailed', error=str(e)))
            self._set_status(tr('error_occurred'))


def show_backup_dialog(parent,
                       on_backup_complete: Optional[Callable] = None) -> None:
    """
    Show the backup management dialog.

    Args:
        parent: Parent window
        on_backup_complete: Optional callback when a backup is created
    """
    BackupDialog(parent, on_backup_complete)
