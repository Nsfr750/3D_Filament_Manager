from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QFileDialog, QMessageBox
import logging
import os

from src.data.filament_manager import FilamentManager
from src.ui.main_window import MainWindow, DEFAULT_VISIBLE_COLUMNS
from src.ui.dialogs import (AddEditDialog, PriceTrackerDialog,
                            show_batch_edit_dialog)
from src.ui.dialogs.settings_dialog import show_settings_dialog
from src.utils.undo_manager import UndoManager
from src.utils import image_manager
from src.utils.image_manager import ImageCache
from src.config import (
    BACKUP_DIR, SETTINGS_FILE, ensure_directories_exist,
    load_settings as _config_load_settings,
    save_settings as _config_save_settings)
from src.ui.lang import set_language, tr
from src.ui.theme import apply_dark_theme, apply_light_theme
from src.utils.backup_manager import BackupManager

class FilamentManagerApp:
    """
    Main application controller for the 3D Filament Manager.
    
    This class manages the main application window, user interactions, and coordinates
    between the data layer (FilamentManager) and the UI layer (MainWindow).
    
    Attributes:
        root: The root Tkinter window.
        logger: Logger instance for application logging.
        settings_file: Path to the settings JSON file.
        settings: Dictionary containing application settings.
        dark_mode: Boolean indicating if dark mode is enabled.
        data_manager: Instance of FilamentManager for data operations.
        main_window: Main application window UI component.
    """

    def __init__(self, app):
        """
        Initialize the FilamentManager application.

        Args:
            app: The QApplication instance.
        """
        self.app = app
        self.logger = logging.getLogger(__name__)

        # Load settings (JSON config file in the app config directory)
        self.settings_file = SETTINGS_FILE
        self.settings = self._load_settings()

        # Apply theme
        self.dark_mode = self.settings.get('dark_mode', True)
        self._apply_theme()
        
        # Ensure all required directories exist
        ensure_directories_exist()
        
        # Initialize backup manager with settings
        self.backup_settings = self.settings.get('backup', {
            'enabled': True,
            'frequency': 'daily',
            'max_backups': 10,
            'include_logs': True,
            'backup_on_startup': True,
            'backup_on_exit': True,
            'backup_dir': BACKUP_DIR
        })
        
        # Ensure backup directory exists
        os.makedirs(self.backup_settings['backup_dir'], exist_ok=True)
        
        # Initialize backup manager with settings
        backup_config = {
            'backup_dir': self.backup_settings['backup_dir'],
            'max_backups': self.backup_settings['max_backups'],
            'auto_backup': self.backup_settings['enabled'],
            'backup_on_exit': self.backup_settings['backup_on_exit'],
            'include_logs': self.backup_settings['include_logs']
        }
        self.backup_manager = BackupManager(backup_config)
        
        # Create initial backup if enabled
        if self.backup_settings.get('backup_on_startup', True):
            QTimer.singleShot(1000, self._create_startup_backup)

        self.data_manager = FilamentManager()

        # Undo/redo history and UI preferences
        self.undo_manager = UndoManager(self.data_manager)
        self.image_cache = ImageCache()
        self.low_stock_threshold = float(self.settings.get('low_stock_threshold', 20.0))
        self.visible_columns = self.settings.get(
            'visible_columns', list(DEFAULT_VISIBLE_COLUMNS))

        # Debounce timer for the search box
        self._search_timer = QTimer(self.app)
        self._search_timer.setSingleShot(True)
        self._search_timer.timeout.connect(self.update_view)

        self.main_window = MainWindow(None, self)
        # The main window is the parent widget for dialogs
        self.root = self.main_window

        self.load_initial_data()

    def load_initial_data(self):
        """Load initial filament data with progress feedback."""
        self.logger.info("Loading initial data...")
        
        # Show loading indicator
        self.main_window.show_loading(True, "Loading filament data...")
        
        try:
            # Update the view - FilamentManager already loaded metadata in __init__
            self.update_view()
            
            # Get the count of loaded filaments
            loaded_count = len(self.data_manager.get_all_filaments())
            self.logger.info(f"Successfully loaded {loaded_count} filaments")
            
        except Exception as e:
            self.logger.error(f"Error loading initial data: {e}")
            QMessageBox.critical(self.root, "Error", "Failed to load filament data. Check logs for details.")
        finally:
            # Hide loading indicator
            self.main_window.show_loading(False)
            
    def reload_filaments(self):
        """Reload all filament data from disk."""
        self.logger.info("Reloading filaments from disk.")
        self.load_initial_data()

    def update_view(self):
        """Update the view with filtered and sorted filaments."""
        query = self.main_window.get_search_query().strip()
        
        # Use the search index for faster searching
        if query:
            filaments = self.data_manager.search_filaments(query)
        else:
            filaments = self.data_manager.get_all_filaments()
        
        # Update the UI (sorting is applied by the view)
        self.main_window.update_filament_list(filaments)

    def sort_filaments(self, column):
        """
        Sort the filament list by the specified column.
        
        Toggles between ascending and descending order if the same column is clicked
        multiple times. Updates the view to reflect the new sort order.
        
        Args:
            column (str): The column name to sort by.
        """
        if self.main_window.sort_by == column:
            self.main_window.sort_order = 'desc' if self.main_window.sort_order == 'asc' else 'asc'
        else:
            self.main_window.sort_by = column
            self.main_window.sort_order = 'asc'
        self.update_view()

    def on_filament_select(self, event=None):
        """Handle filament selection in the list."""
        selected_items = self.main_window.get_selected_filenames()
        if not selected_items:
            self.main_window.clear_details_panel()
            return

        filename = selected_items[0]
        self.show_details(filename)

    def show_details(self, filename):
        """Show details for a given filament."""
        # Use get_filament to load full data on demand
        filament_data = self.data_manager.get_filament(filename)
        if filament_data:
            self.main_window.update_details_panel(filament_data)
        else:
            self.main_window.clear_details_panel()

    def filter_filaments(self, *args):
        """
        Apply the current search filter to the filament list.
        
        Debounced: the view is refreshed 250 ms after the last keystroke so
        large libraries stay responsive while typing.

        Args:
            *args: Variable length argument list (unused, for callback compatibility).
        """
        self._search_timer.start(250)  # restarting the timer = debounce

    def add_filament(self):
        """
        Open the dialog to add a new filament.
        
        Creates and displays a new AddEditDialog in 'add' mode.
        The user can enter details for a new filament profile.
        """
        self.logger.info("Opening 'Add New Filament' dialog.")
        AddEditDialog(self.root, self, title="Add New Filament")

    def edit_filament(self):
        """
        Open the dialog to edit the selected filament.
        
        Retrieves the currently selected filament's data and opens an
        AddEditDialog pre-populated with the filament's current values.
        
        Shows a warning if no filament is selected.
        """
        selected_items = self.main_window.get_selected_filenames()
        if not selected_items:
            QMessageBox.warning(self.root, "No Selection", "Please select a filament to edit.")
            return
        
        filename = selected_items[0]
        filament_data = self.data_manager.get_all_filaments().get(filename)
        if filament_data:
            self.logger.info(f"Opening 'Edit Filament' dialog for {filename}.")
            AddEditDialog(self.root, self, title=tr('edit_dialog_title'), filament_data=filament_data, original_filename=filename)

    def delete_filament(self):
        """Delete the selected filament(s)."""
        selected_items = self.main_window.get_selected_filenames()
        if not selected_items:
            QMessageBox.warning(self.root, tr('no_filament_selected_msg'), tr('no_filament_selected_msg'))
            return

        if QMessageBox.question(self.root, tr('confirm_deletion_title'), tr('confirm_deletion_msg')) == QMessageBox.Yes:
            try:
                # Snapshot file contents so the deletion can be undone
                snapshots = [(fn, self.data_manager.get_file_bytes(fn))
                             for fn in selected_items]
                deleted = []
                for filename in selected_items:
                    if self.data_manager.delete_filament(filename):
                        deleted.append(filename)
                        self.logger.info(f"Filament '{filename}' deleted successfully.")
                if deleted:
                    if len(deleted) == 1:
                        self.undo_manager.record({
                            'type': 'delete', 'filename': deleted[0],
                            'before': snapshots[0][1]})
                    else:
                        self.undo_manager.record({
                            'type': 'delete_multi',
                            'files': [(fn, data) for fn, data in snapshots
                                      if fn in deleted]})
                self.load_initial_data()
            except Exception as e:
                self.logger.error(f"Failed to delete filaments: {e}")
                QMessageBox.critical(self.root, tr('error_title'), f"{tr('delete_error_msg')}\n{e}")

    def save_filament(self, data, original_filename=None):
        """
        Save filament data to disk.
        
        Handles both new filament creation and updates to existing filaments.
        Reloads the filament list after successful save.
        
        Args:
            data (dict): Dictionary containing the filament's data.
            original_filename (str, optional): Filename of the filament being updated.
                                             If None, a new filament is created.
        """
        self.logger.info(f"Saving filament data. Original filename: {original_filename}")
        try:
            # Snapshot previous content so the edit can be undone
            before = (self.data_manager.get_file_bytes(original_filename)
                      if original_filename else None)
            filename = self.data_manager.save_filament(data, original_filename)
            after = (self.data_manager.get_file_bytes(filename)
                     if filename else None)
            if original_filename and before is not None:
                self.undo_manager.record({
                    'type': 'edit', 'filename': filename,
                    'before': before, 'after': after})
            elif filename:
                self.undo_manager.record({
                    'type': 'add', 'filename': filename, 'after': after})
            self.logger.info("Filament saved successfully. Reloading data.")
            self.load_initial_data()
        except Exception as e:
            self.logger.error(f"Failed to save filament: {e}")
            QMessageBox.critical(self.root, tr('error_title'), f"{tr('save_error_msg')}\n{e}")

    # ------------------------------------------------------------------
    # Undo / Redo
    # ------------------------------------------------------------------
    def undo(self):
        """Undo the last data-changing action."""
        description = self.undo_manager.undo()
        if description:
            self.update_view()
            self.main_window.set_status(tr('undo_done', action=description))
        else:
            self.main_window.set_status(tr('nothing_to_undo'))

    def redo(self):
        """Redo the last undone action."""
        description = self.undo_manager.redo()
        if description:
            self.update_view()
            self.main_window.set_status(tr('redo_done', action=description))
        else:
            self.main_window.set_status(tr('nothing_to_redo'))

    def undo_description(self):
        """Return a description of the next undoable action, if any."""
        return self.undo_manager.undo_description()

    def redo_description(self):
        """Return a description of the next redoable action, if any."""
        return self.undo_manager.redo_description()

    # ------------------------------------------------------------------
    # Batch editing and column customization
    # ------------------------------------------------------------------
    def batch_edit_filaments(self):
        """Open the batch edit dialog for all selected filaments."""
        selected = self.main_window.get_selected_filenames()
        if not selected:
            QMessageBox.warning(self.root, tr('no_filament_selected_title'),
                                tr('no_filament_selected_msg'))
            return
        updates = show_batch_edit_dialog(self.root, self, selected)
        if not updates:
            return
        snapshots = [(fn, self.data_manager.get_file_bytes(fn)) for fn in selected]
        updated, errors = self.data_manager.batch_update(selected, updates)
        if updated:
            self.undo_manager.record({'type': 'batch', 'files': snapshots,
                                      'updates': updates})
            self.update_view()
            self.main_window.set_status(
                tr('batch_applied_msg', count=updated))
        if errors:
            QMessageBox.warning(
                self.root, tr('error_title'),
                tr('batch_errors_msg', count=len(errors)))

    def get_visible_columns(self):
        """Return the ids of the currently visible list columns."""
        return self.visible_columns

    def set_column_visible(self, column_id: str, visible: bool):
        """
        Show or hide a column in the filament list and persist the choice.
        
        Args:
            column_id: The column identifier.
            visible: Whether the column should be visible.
        """
        if visible and column_id not in self.visible_columns:
            self.visible_columns.append(column_id)
        elif not visible and column_id in self.visible_columns:
            self.visible_columns.remove(column_id)
        if not self.visible_columns:
            self.visible_columns = list(DEFAULT_VISIBLE_COLUMNS)
        self.settings['visible_columns'] = self.visible_columns
        self._save_settings()
        self.main_window.apply_visible_columns()
        self.update_view()

    # ------------------------------------------------------------------
    # Filament images
    # ------------------------------------------------------------------
    def get_filament_photo(self, image_name):
        """Return the cached PhotoImage for a filament image, loading lazily."""
        return self.image_cache.get(image_name)

    def _current_image_filament(self):
        """Return the filename of the filament shown in the details panel."""
        if self.main_window._current_filename:
            return self.main_window._current_filename
        selection = self.main_window.get_selected_filenames()
        return selection[0] if selection else None

    def browse_filament_image(self):
        """Open a file dialog to choose an image for the current filament."""
        filename = self._current_image_filament()
        if not filename:
            QMessageBox.warning(self.root, tr('no_filament_selected_title'),
                                tr('no_filament_selected_msg'))
            return
        path, _filter = QFileDialog.getOpenFileName(
            self.root, tr('set_image'), '',
            f"{tr('image_files')} (*.png *.gif *.jpg *.jpeg *.bmp *.webp);;"
            "All files (*.*)")
        if path:
            self._set_filament_image(filename, path)

    def on_image_dropped(self, file_path: str):
        """
        Handle an image file dropped onto the image panel.

        Args:
            file_path: Local path of the dropped image file.
        """
        filename = self._current_image_filament()
        if not filename or not file_path:
            return
        self._set_filament_image(filename, file_path)

    def _set_filament_image(self, filename: str, source_path: str):
        """Store an image file for a filament and persist the reference."""
        before = self.data_manager.get_file_bytes(filename)
        image_name = image_manager.set_filament_image(filename, source_path)
        if not image_name:
            QMessageBox.critical(self.root, tr('error_title'), tr('image_error'))
            return
        self.image_cache.invalidate(image_name)
        updated, _errors = self.data_manager.batch_update(
            [filename], {'image': image_name})
        if updated and before is not None:
            self.undo_manager.record({
                'type': 'batch', 'files': [(filename, before)],
                'updates': {'image': image_name}})
        self.main_window.set_status(tr('image_set_msg'))
        self.show_details(filename)

    def remove_filament_image(self):
        """Remove the image associated with the current filament."""
        filename = self._current_image_filament()
        if not filename:
            return
        meta = self.data_manager.get_filament_metadata(filename) or {}
        image_name = meta.get('image')
        before = self.data_manager.get_file_bytes(filename)
        self.data_manager.batch_update([filename], {'image': ''})
        if image_name:
            self.image_cache.invalidate(image_name)
            image_manager.remove_filament_image(image_name)
        if before is not None:
            self.undo_manager.record({
                'type': 'batch', 'files': [(filename, before)],
                'updates': {'image': ''}})
        self.main_window.set_status(tr('image_removed_msg'))
        self.show_details(filename)

    def show_dashboard(self):
        """Open the statistics dashboard dialog."""
        try:
            from src.ui.dashboard import show_dashboard
            show_dashboard(self.root, self)
        except Exception as e:
            self.logger.error(f"Error showing dashboard: {e}")
            QMessageBox.critical(self.root, tr('error'), f"{tr('dashboard_error')}: {e}")

    def change_language(self, lang_code):
        """Change the application language and prompt for a restart."""
        self.logger.info(f"Language changed to {lang_code}.")
        set_language(lang_code)
        QMessageBox.information(
            self.root,
            tr('language_change_title'),
            tr('language_change_msg')
        )
        self.main_window.close()

    def import_from_zip(self):
        """Import filament profiles from a zip archive."""
        filepath, _filter = QFileDialog.getOpenFileName(
            self.root, tr('import_zip_title'), '',
            "Zip files (*.zip);;All files (*.*)")
        if not filepath:
            return
        try:
            self.data_manager.import_from_zip(filepath)
            self.reload_filaments()
            QMessageBox.information(self.root, tr('import_success_title'), tr('import_success_msg'))
        except Exception as e:
            self.logger.error(f"Failed to import from zip: {e}")
            QMessageBox.critical(self.root, tr('import_error_title'), f"{tr('import_error_msg')}\n{e}")

    def export_to_zip(self):
        """Export all filament profiles to a zip archive."""
        filepath, _filter = QFileDialog.getSaveFileName(
            self.root, tr('export_zip_title'), '',
            "Zip files (*.zip);;All files (*.*)")
        if not filepath:
            return
        if not filepath.lower().endswith('.zip'):
            filepath += '.zip'
        try:
            self.data_manager.export_to_zip(filepath)
            QMessageBox.information(self.root, tr('export_success_title'), tr('export_success_msg'))
        except Exception as e:
            self.logger.error(f"Failed to export filaments: {e}")
            QMessageBox.critical(self.root, tr('export_error_title'), f"{tr('export_error_msg')}\n{e}")

    def _load_settings(self):
        """Load application settings from the JSON config file."""
        try:
            return _config_load_settings()
        except Exception as e:
            self.logger.error(f"Error loading settings: {e}")
            return {
                'dark_mode': True,
                'language': 'en',
                'low_stock_threshold': 20.0,
            }

    def _save_settings(self):
        """Save current settings to the JSON config file."""
        try:
            _config_save_settings(self.settings)
        except Exception as e:
            self.logger.error(f"Error saving settings: {e}")
    
    def toggle_theme(self):
        """Toggle between dark and light theme."""
        self.dark_mode = not self.dark_mode
        self.settings['dark_mode'] = self.dark_mode
        self._save_settings()
        self._apply_theme()
    
    def _apply_theme(self):
        """Apply the current theme based on settings."""
        if self.dark_mode:
            apply_dark_theme(self.app)
        else:
            apply_light_theme(self.app)
    
    def show_about(self):
        """Show the about dialog."""
        from src.ui.about import show_about_dialog
        show_about_dialog(self.root, dark_mode=self.dark_mode)

    def show_help(self):
        """Show the help dialog."""
        self.logger.info("Showing Help dialog.")
        from src.ui.help import show_help_dialog
        show_help_dialog(self.root, dark_mode=self.dark_mode)

    def show_sponsor_dialog(self):
        """
        Display the sponsor/donation dialog.
        
        Shows information about supporting the project through donations
        or other means of sponsorship.
        """
        self.logger.info("Showing Sponsor dialog.")
        from src.ui.sponsor import show_sponsor_dialog
        show_sponsor_dialog(self.root, dark_mode=self.dark_mode)

    def show_settings(self):
        """Show the settings dialog."""
        def on_settings_saved(new_settings):
            old_language = self.settings.get('language')
            # Update settings
            self.settings = new_settings

            # Apply theme if changed
            if 'dark_mode' in new_settings and new_settings['dark_mode'] != self.dark_mode:
                self.dark_mode = new_settings['dark_mode']
                self._apply_theme()

            # Apply low stock threshold if changed
            if 'low_stock_threshold' in new_settings:
                try:
                    self.low_stock_threshold = float(new_settings['low_stock_threshold'])
                except (ValueError, TypeError):
                    pass

            # Apply language if changed
            if 'language' in new_settings and new_settings['language'] != old_language:
                set_language(new_settings['language'])
                # Rebuild the UI to show the new language
                self.main_window.close()
                self.main_window = MainWindow(None, self)
                self.root = self.main_window
                self.main_window.show()
                self.update_view()
                
            # Update backup settings if changed
            if 'backup' in new_settings:
                self.backup_settings = new_settings['backup']
                self.backup_manager.config.update({
                    'backup_dir': self.backup_settings.get('backup_dir', str(BACKUP_DIR)),
                    'max_backups': self.backup_settings.get('max_backups', 10),
                    'auto_backup': self.backup_settings.get('enabled', True),
                    'backup_on_exit': self.backup_settings.get('backup_on_exit', True),
                    'include_logs': self.backup_settings.get('include_logs', True)
                })
                
            # Save settings to file
            self._save_settings()
            
        # Show settings dialog
        show_settings_dialog(self.root, self.settings, on_settings_saved)
        
    def _create_startup_backup(self):
        """Create a backup on application startup if enabled in settings."""
        try:
            if self.backup_settings.get('enabled', True) and self.backup_settings.get('backup_on_startup', True):
                self.logger.info("Creating startup backup...")
                data_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data')
                include_logs = self.backup_settings.get('include_logs', True)
                backup_path = self.backup_manager.create_backup(data_dir=data_dir, include_logs=include_logs)
                if backup_path:
                    self.logger.info(f"Startup backup created: {backup_path}")
                else:
                    self.logger.warning("Failed to create startup backup")
        except Exception as e:
            self.logger.error(f"Error during startup backup: {e}")
    
    def _create_exit_backup(self):
        """Create a backup on application exit if enabled in settings."""
        try:
            if self.backup_settings.get('enabled', True) and self.backup_settings.get('backup_on_exit', True):
                self.logger.info("Creating exit backup...")
                data_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data')
                include_logs = self.backup_settings.get('include_logs', True)
                backup_path = self.backup_manager.create_backup(data_dir=data_dir, include_logs=include_logs)
                if backup_path:
                    self.logger.info(f"Exit backup created: {backup_path}")
                else:
                    self.logger.warning("Failed to create exit backup")
        except Exception as e:
            self.logger.error(f"Error during exit backup: {e}")
    
    def create_backup(self):
        """Create a manual backup of the application data."""
        try:
            data_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data')
            include_logs = self.backup_settings.get('include_logs', True)
            backup_path = self.backup_manager.create_backup(data_dir=data_dir, include_logs=include_logs)
            if backup_path:
                QMessageBox.information(self.root, tr('success'), tr('backup_created'))
                self.logger.info(f"Manual backup created: {backup_path}")
                return True
            else:
                QMessageBox.critical(self.root, tr('error'), tr('backup_failed'))
                return False
        except Exception as e:
            self.logger.error(f"Error creating backup: {e}")
            QMessageBox.critical(self.root, tr('error'), f"{tr('backup_failed')}: {str(e)}")
            return False
    
    def restore_backup(self, backup_path=None):
        """
        Restore application data from a backup.
        
        Args:
            backup_path: Path to the backup file to restore from. If None, a file dialog will be shown.
        """
        try:
            if backup_path is None:
                backup_path, _filter = QFileDialog.getOpenFileName(
                    self.root, tr('select_backup'),
                    self.backup_settings['backup_dir'],
                    "ZIP files (*.zip);;All files (*.*)")
                if not backup_path:
                    return False

            # Confirm before restoring
            if QMessageBox.question(
                self.root,
                tr('confirm'),
                tr('confirm_restore')
            ) != QMessageBox.Yes:
                return False

            # Perform the restore
            if self.backup_manager.restore_backup(backup_path):
                QMessageBox.information(self.root, tr('success'), tr('backup_restored'))
                self.logger.info(f"Successfully restored from backup: {backup_path}")

                # Reload data after restore
                self.data_manager = FilamentManager()
                self.update_view()
                return True
            else:
                QMessageBox.critical(self.root, tr('error'), tr('restore_failed'))
                return False

        except Exception as e:
            self.logger.error(f"Error restoring backup: {e}")
            QMessageBox.critical(self.root, tr('error'), f"{tr('restore_failed')}: {str(e)}")
            return False
    
    def manage_backups(self):
        """Open the backup management dialog."""
        try:
            from src.ui.dialogs.backup_dialog import show_backup_dialog
            show_backup_dialog(self.root)
        except Exception as e:
            self.logger.error(f"Error opening backup dialog: {e}")
            QMessageBox.critical(self.root, tr('error'), f"Failed to open backup manager: {str(e)}")
    
    def update_backup_settings(self, new_settings):
        """
        Update backup settings and save them to the config.
        
        Args:
            new_settings: Dictionary containing the new backup settings.
        """
        try:
            self.backup_settings.update(new_settings)
            self.settings['backup'] = self.backup_settings
            self._save_settings()
            
            # Update backup manager with new settings
            self.backup_manager.max_backups = self.backup_settings.get('max_backups', 10)
            self.backup_manager.include_logs = self.backup_settings.get('include_logs', True)
            
            # Ensure backup directory exists
            os.makedirs(self.backup_settings['backup_dir'], exist_ok=True)
            
            return True
        except Exception as e:
            self.logger.error(f"Error updating backup settings: {e}")
            return False
    
    def show_barcode_utility(self):
        """Show the barcode utility dialog if available."""
        try:
            from src.ui.dialogs.barcode_dialog import BarcodeDialog
            BarcodeDialog(self.root)
        except ImportError as e:
            QMessageBox.critical(
                self.root,
                "Barcode Functionality Not Available",
                "The barcode utility requires additional packages to be installed.\n\n"
                "Please install the required packages by running:\n"
                "pip install python-barcode pyzbar Wand"
            )
            self.logger.error(f"Barcode utility not available: {e}")
        except Exception as e:
            self.logger.error(f"Error showing barcode utility: {e}")
            QMessageBox.critical(
                self.root,
                tr('error'),
                f"{tr('error_loading_barcode_utility')}: {str(e)}"
            )
    
    def show_price_tracker(self, filament_data=None):
        """
        Show the price tracker dialog.
        
        Args:
            filament_data: Optional dictionary containing filament data to track
        """
        try:
            PriceTrackerDialog(self.root, filament_data)
        except Exception as e:
            self.logger.error(f"Error showing price tracker: {e}")
            QMessageBox.critical(
                self.root,
                tr('error'),
                f"{tr('error_loading_price_tracker')}: {str(e)}"
            )

    def run(self):
        """
        Start the main application event loop.

        This method should be called after initializing the application
        to begin processing user input and updating the UI.
        """
        try:
            self.main_window.show()
            self.app.exec()
        finally:
            # Create backup on exit if enabled
            if hasattr(self, 'backup_settings') and self.backup_settings.get('enabled', True) and self.backup_settings.get('backup_on_exit', True):
                self._create_exit_backup()
