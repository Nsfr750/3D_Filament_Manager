"""
Main window of the 3D Filament Manager application (PySide6).

Provides the filament list with search, sortable and customizable columns,
a tabbed details panel, filament image display with native Qt drag & drop,
and a status bar. It coordinates with the controller for all data
operations.
"""
from typing import Any, Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import (
    QAction, QActionGroup, QColor, QFont, QFontMetrics, QPixmap,
)
from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QPushButton, QSizePolicy, QSplitter, QTableWidget, QTableWidgetItem,
    QTabWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from src.ui.lang import tr, get_available_languages, get_language

# All columns available in the filament list.
# (column id, translation key, data field, kind)
ALL_COLUMNS = [
    ('filename', 'col_filename', 'filename', 'text'),
    ('brand', 'col_brand', 'brand', 'text'),
    ('material', 'col_material', 'material', 'text'),
    ('color', 'col_color', 'color', 'text'),
    ('remaining', 'col_remaining', 'remaining_quantity', 'grams'),
    ('diameter', 'col_diameter', 'diameter', 'float2'),
    ('density', 'col_density', 'density', 'float2'),
    ('initial_qty', 'col_initial_qty', 'initial_quantity', 'grams'),
    ('cost_per_kg', 'col_cost', 'cost_per_kg', 'money'),
    ('vendor', 'col_vendor', 'vendor', 'text'),
]

DEFAULT_VISIBLE_COLUMNS = ['filename', 'brand', 'material', 'color', 'remaining']

# Maximum number of rows measured when auto-sizing columns (performance)
_COLUMN_MEASURE_SAMPLE = 200

_LOW_STOCK_COLOR = QColor('#e53935')


def _to_float(value: Any, default: float = 0.0) -> float:
    """Safely convert a value to float."""
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


def format_column_value(data: Dict[str, Any], data_key: str, kind: str) -> str:
    """Format a filament data value for display in a table column."""
    if data_key == 'filename':
        return str(data.get('filename', ''))
    raw = data.get(data_key)
    if kind == 'grams':
        return f"{_to_float(raw):.1f} g"
    if kind == 'money':
        return f"€{_to_float(raw):.2f}" if raw not in (None, '') else tr('not_available')
    if kind == 'float2':
        return f"{_to_float(raw):.2f}"
    return str(raw) if raw not in (None, '') else ''


def sort_key_for_column(data: Dict[str, Any], filename: str, col_id: str):
    """Return the sort key for a filament row under the given column."""
    for cid, _trk, data_key, kind in ALL_COLUMNS:
        if cid == col_id:
            if data_key == 'filename':
                return filename.lower()
            if kind == 'text':
                return str(data.get(data_key, '') or '').lower()
            return _to_float(data.get(data_key))
    return filename.lower()


class ImageDropLabel(QLabel):
    """QLabel that accepts dropped image files and forwards them to a callback."""

    def __init__(self, on_dropped, parent=None):
        super().__init__(parent)
        self._on_dropped = on_dropped
        self.setAlignment(Qt.AlignCenter)
        self.setAcceptDrops(True)

    def dragEnterEvent(self, event) -> None:
        """Accept drags that carry file URLs."""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        """Forward the first dropped local file to the controller."""
        urls = event.mimeData().urls()
        if urls and urls[0].isLocalFile():
            self._on_dropped(urls[0].toLocalFile())
            event.acceptProposedAction()


class MainWindow(QMainWindow):
    """
    The main window of the 3D Filament Manager application.

    This class handles the main user interface including the filament list,
    search, and detailed filament information display. It coordinates with
    the controller for data operations and updates the UI accordingly.

    Attributes:
        controller: The application controller handling business logic.
        sort_by: Current column id to sort by.
        sort_order: Current sort order ('asc' or 'desc').
    """

    def __init__(self, parent, controller):
        super().__init__(parent)
        self.parent = parent
        self.controller = controller
        self.sort_by = 'brand'  # Default sort column
        self.sort_order = 'asc'  # Default sort order

        self.setWindowTitle(tr('title'))
        self.resize(1024, 640)

        # Filament image (kept as attribute to avoid garbage collection)
        self._filament_photo: Optional[QPixmap] = None
        self._current_filename: Optional[str] = None
        self._busy_cursor = 0

        self._create_menu()
        self.setup_ui()

    # ------------------------------------------------------------------
    # Column handling
    # ------------------------------------------------------------------
    @property
    def columns(self) -> List[str]:
        """Return the ids of the currently visible columns."""
        visible = self.controller.get_visible_columns()
        valid = [c for c in visible if any(cid == c for cid, *_ in ALL_COLUMNS)]
        return valid or DEFAULT_VISIBLE_COLUMNS

    def apply_visible_columns(self) -> None:
        """Apply the controller's visible-column selection to the table."""
        visible = set(self.columns)
        for i, (cid, _tr_key, _dk, _kind) in enumerate(ALL_COLUMNS):
            self.filament_list.setColumnHidden(i, cid not in visible)

    # ------------------------------------------------------------------
    # Loading indicator
    # ------------------------------------------------------------------
    def show_loading(self, show: bool, message: str = "Loading...") -> None:
        """
        Show or hide the loading indicator.

        Displays a wait cursor and a status-bar message while data loads.

        Args:
            show: Whether to show the loading indicator.
            message: Optional message to display while loading.
        """
        if show:
            if self._busy_cursor == 0:
                QApplication.setOverrideCursor(Qt.WaitCursor)
            self._busy_cursor += 1
            self.set_status(message)
            QApplication.processEvents()
        else:
            self._busy_cursor = max(0, self._busy_cursor - 1)
            if self._busy_cursor == 0:
                QApplication.restoreOverrideCursor()
                self.set_status(tr('status_ready'))

    # ------------------------------------------------------------------
    # Menus
    # ------------------------------------------------------------------
    def _create_menu(self) -> None:
        """
        Create and configure the main menu bar.

        Sets up the following menus:
        - File: Reload, backups, import/export filaments, exit
        - Edit: Undo/redo and batch editing
        - Language: Language selection with flag icons
        - View: Theme toggle, visible columns, settings
        - Tools: Dashboard, price tracker, barcode utility
        - Help: Help, about, and sponsor information
        """
        menubar = self.menuBar()

        # File menu
        file_menu = menubar.addMenu(tr('file'))
        file_menu.addAction(
            f"🔄 {tr('reload_filaments')}", self.controller.reload_filaments)

        backup_menu = file_menu.addMenu(f"🔒 {tr('backup')}")
        backup_menu.addAction(
            f"💾 {tr('create_backup')}", self.controller.create_backup)
        backup_menu.addAction(
            f"⏮️ {tr('restore_backup')}", self.controller.restore_backup)
        backup_menu.addAction(
            f"📋 {tr('manage_backups')}", self.controller.manage_backups)

        file_menu.addSeparator()
        file_menu.addAction(
            f"⬆️ {tr('import_filaments')}", self.controller.import_from_zip)
        file_menu.addAction(
            f"⬇️ {tr('export_filaments')}", self.controller.export_to_zip)
        file_menu.addSeparator()
        file_menu.addAction(f"🚪 {tr('exit')}", self.close)

        # Edit menu (undo/redo + batch editing); labels refresh on open
        self._edit_menu = menubar.addMenu(tr('edit_menu'))
        self._undo_action = self._edit_menu.addAction(
            f"↩️ {tr('undo')}", self.controller.undo)
        self._undo_action.setShortcut('Ctrl+Z')
        self._redo_action = self._edit_menu.addAction(
            f"↪️ {tr('redo')}", self.controller.redo)
        self._redo_action.setShortcut('Ctrl+Y')
        self._edit_menu.addSeparator()
        self._edit_menu.addAction(
            f"📝 {tr('batch_edit')}", self.controller.batch_edit_filaments)
        self._edit_menu.aboutToShow.connect(self._refresh_edit_menu)

        # Language menu with flag icons
        lang_menu = menubar.addMenu(tr('language_menu'))
        lang_name_map = {
            'en': ('english', '🇬🇧'),
            'it': ('italian', '🇮🇹'),
        }
        lang_group = QActionGroup(self)
        lang_group.setExclusive(True)
        current_lang = get_language()
        for lang_code in get_available_languages():
            lang_name, flag_icon = lang_name_map.get(lang_code, (lang_code, '🌐'))
            action = lang_menu.addAction(f"{flag_icon} {tr(lang_name)}")
            action.setCheckable(True)
            action.setChecked(lang_code == current_lang)
            action.triggered.connect(
                lambda _checked=False, code=lang_code:
                self.controller.change_language(code))
            lang_group.addAction(action)

        # View menu with theme toggle and columns
        view_menu = menubar.addMenu(tr('view'))
        self._dark_mode_action = view_menu.addAction(
            self._dark_mode_label())
        self._dark_mode_action.setCheckable(True)
        self._dark_mode_action.setChecked(
            getattr(self.controller, 'dark_mode', True))
        self._dark_mode_action.triggered.connect(self._on_theme_toggled)

        self._columns_menu = view_menu.addMenu(f"🗂️ {tr('columns')}")
        self._column_actions: Dict[str, QAction] = {}
        for cid, tr_key, _dk, _kind in ALL_COLUMNS:
            action = self._columns_menu.addAction(tr(tr_key))
            action.setCheckable(True)
            action.setChecked(cid in self.controller.get_visible_columns())
            action.triggered.connect(
                lambda checked=False, c=cid:
                self.controller.set_column_visible(c, checked))
            self._column_actions[cid] = action

        view_menu.addSeparator()
        view_menu.addAction(
            f"⚙️ {tr('settings')}", self.controller.show_settings)

        # Tools menu
        tools_menu = menubar.addMenu(tr('tools'))
        tools_menu.addAction(
            f"📈 {tr('dashboard')}", self.controller.show_dashboard)
        tools_menu.addAction(
            f"📊 {tr('price_tracker')}", self.controller.show_price_tracker)
        if hasattr(self.controller, 'show_barcode_utility'):
            tools_menu.addAction(
                f"📱 {tr('barcode_utility')}",
                self.controller.show_barcode_utility)

        # Help menu
        help_menu = menubar.addMenu(tr('help'))
        help_menu.addAction(f"❓ {tr('help')}", self.controller.show_help)
        help_menu.addAction(f"ℹ️ {tr('about')}", self.controller.show_about)
        help_menu.addAction(
            f"❤️ {tr('sponsor')}", self.controller.show_sponsor_dialog)

    def _refresh_edit_menu(self) -> None:
        """Update undo/redo labels and enabled state when the menu opens."""
        undo_desc = self.controller.undo_description()
        redo_desc = self.controller.redo_description()
        self._undo_action.setEnabled(bool(undo_desc))
        self._undo_action.setText(
            f"↩️ {tr('undo')}" + (f" ({undo_desc})" if undo_desc else ''))
        self._redo_action.setEnabled(bool(redo_desc))
        self._redo_action.setText(
            f"↪️ {tr('redo')}" + (f" ({redo_desc})" if redo_desc else ''))

    def _dark_mode_label(self) -> str:
        """Return the themed label for the dark-mode toggle action."""
        icon = '🌙' if getattr(self.controller, 'dark_mode', True) else '☀️'
        return f"{icon} {tr('dark_mode')}"

    def _on_theme_toggled(self) -> None:
        """Toggle the theme via the controller and refresh the menu label."""
        self.controller.toggle_theme()
        self._dark_mode_action.setText(self._dark_mode_label())
        self._dark_mode_action.setChecked(self.controller.dark_mode)

    # ------------------------------------------------------------------
    # Central UI
    # ------------------------------------------------------------------
    def setup_ui(self) -> None:
        """
        Set up the main user interface components.

        Creates the main application layout with resizable left/right panels
        and a status bar:
        - Left panel: Filament list with search and action buttons
        - Right panel: Detailed filament information in tabs
        """
        central = QWidget(self)
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(10, 10, 10, 10)

        self.splitter = QSplitter(Qt.Horizontal, central)
        layout.addWidget(self.splitter, 1)

        self._create_left_panel()
        self._create_right_panel()
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 2)

        # Bottom-right close button (red background, white text)
        bottom_row = QHBoxLayout()
        bottom_row.addStretch(1)
        close_btn = QPushButton(
            f"🚪 {tr('exit')}", central, clicked=self.close)
        close_btn.setObjectName('redButton')
        bottom_row.addWidget(close_btn)
        layout.addLayout(bottom_row)

        self._create_status_bar()

    def _create_left_panel(self) -> None:
        """
        Create the left panel containing the filament list and controls.

        The panel includes:
        - Search box for filtering filaments (debounced by the controller)
        - Sortable list of filaments with customizable columns
        - Action buttons (Add, Edit, Delete, Batch Edit)
        """
        left = QWidget(self.splitter)
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)

        search_row = QHBoxLayout()
        search_row.addWidget(QLabel(tr('search_label')))
        self.search_edit = QLineEdit(left)
        self.search_edit.textChanged.connect(
            lambda _text: self.controller.filter_filaments())
        search_row.addWidget(self.search_edit, 1)
        left_layout.addLayout(search_row)

        all_col_ids = [cid for cid, *_ in ALL_COLUMNS]
        self.filament_list = QTableWidget(0, len(all_col_ids), left)
        self.filament_list.setHorizontalHeaderLabels(
            [tr(tr_key) for _cid, tr_key, _dk, _kind in ALL_COLUMNS])
        self.filament_list.setSelectionBehavior(QTableWidget.SelectRows)
        self.filament_list.setSelectionMode(QTableWidget.ExtendedSelection)
        self.filament_list.setEditTriggers(QTableWidget.NoEditTriggers)
        self.filament_list.verticalHeader().setVisible(False)
        self.filament_list.setShowGrid(True)
        self.filament_list.horizontalHeader().sectionClicked.connect(
            lambda index: self.controller.sort_filaments(all_col_ids[index]))
        self.filament_list.itemSelectionChanged.connect(
            self.controller.on_filament_select)
        self.apply_visible_columns()
        left_layout.addWidget(self.filament_list, 1)

        button_grid = QVBoxLayout()
        row1 = QHBoxLayout()
        row1.addWidget(QPushButton(tr('add_filament'), clicked=self.controller.add_filament))
        row1.addWidget(QPushButton(tr('edit_filament'), clicked=self.controller.edit_filament))
        row2 = QHBoxLayout()
        row2.addWidget(QPushButton(tr('delete_filament'), clicked=self.controller.delete_filament))
        row2.addWidget(QPushButton(tr('batch_edit'), clicked=self.controller.batch_edit_filaments))
        button_grid.addLayout(row1)
        button_grid.addLayout(row2)
        left_layout.addLayout(button_grid)

        self.splitter.addWidget(left)

    def _create_right_panel(self) -> None:
        """
        Create the right panel showing detailed filament information.

        The panel includes a tab widget with four tabs:
        - Details: Basic filament information
        - Properties: Physical and usage properties
        - Slicer Settings: 3D printing parameters
        - Image: Filament image with lazy loading and drag & drop
        """
        self.details_notebook = QTabWidget(self.splitter)

        self.details_text = QTextBrowser()
        self.properties_text = QTextBrowser()
        self.slicer_settings_text = QTextBrowser()
        for widget in (self.details_text, self.properties_text,
                       self.slicer_settings_text):
            widget.setOpenExternalLinks(False)

        self.details_notebook.addTab(self.details_text, tr('details_title'))
        self.details_notebook.addTab(self.properties_text, tr('properties_title'))
        self.details_notebook.addTab(self.slicer_settings_text, tr('slicer_settings'))

        self._create_image_tab()
        self.splitter.addWidget(self.details_notebook)

    def _create_image_tab(self) -> None:
        """
        Create the filament image tab.

        Shows the filament image (lazily loaded), a hint when empty, buttons
        to set/remove the image, and accepts dropped image files via Qt's
        native drag & drop support.
        """
        image_tab = QWidget(self.details_notebook)
        layout = QVBoxLayout(image_tab)
        layout.setContentsMargins(10, 10, 10, 10)

        self.image_label = ImageDropLabel(
            self.controller.on_image_dropped, image_tab)
        self.image_label.setSizePolicy(
            QSizePolicy.Expanding, QSizePolicy.Expanding)
        layout.addWidget(self.image_label, 1)

        buttons = QHBoxLayout()
        buttons.addWidget(QPushButton(
            tr('set_image'), clicked=self.controller.browse_filament_image))
        buttons.addWidget(QPushButton(
            tr('remove_image'), clicked=self.controller.remove_filament_image))
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self.details_notebook.addTab(image_tab, tr('image_tab'))
        self._reset_image_hint()

    def _create_status_bar(self) -> None:
        """Create the status bar at the bottom of the window."""
        self.statusBar().showMessage(tr('status_ready'))
        self.count_label = QLabel(self)
        self.statusBar().addPermanentWidget(self.count_label)

    def set_status(self, message: str) -> None:
        """Show a transient message in the status bar."""
        self.statusBar().showMessage(message)

    def _image_hint(self) -> str:
        """Return the empty-image hint including the drag & drop tip."""
        return f"{tr('no_image')}\n{tr('drop_image_hint')}"

    def _reset_image_hint(self) -> None:
        """Clear the image display and show the empty-image hint."""
        self.image_label.setPixmap(QPixmap())
        self.image_label.setText(self._image_hint())

    # ------------------------------------------------------------------
    # Data display
    # ------------------------------------------------------------------
    def update_filament_list(self, filaments: Dict[str, Any]) -> None:
        """
        Update the filament list with the given filament data.

        Args:
            filaments: Dictionary mapping filenames to filament data.
        """
        self.filament_list.blockSignals(True)
        self.filament_list.setRowCount(0)

        threshold = getattr(self.controller, 'low_stock_threshold', 20.0)
        low_count = 0
        col_specs = [(cid, dk, kind) for cid, _t, dk, kind in ALL_COLUMNS]

        sorted_filaments = sorted(
            filaments.items(),
            key=lambda item: sort_key_for_column(item[1], item[0], self.sort_by),
            reverse=self.sort_order == 'desc')

        self.filament_list.setRowCount(len(sorted_filaments))
        for row, (filename, data) in enumerate(sorted_filaments):
            data = dict(data)
            data['filename'] = filename

            initial = _to_float(data.get('initial_quantity'))
            remaining = _to_float(data.get('remaining_quantity'))
            is_low = initial > 0 and (remaining / initial * 100.0) < threshold
            if is_low:
                low_count += 1

            for col, (_cid, data_key, kind) in enumerate(col_specs):
                item = QTableWidgetItem(format_column_value(data, data_key, kind))
                if col == 0:
                    item.setData(Qt.UserRole, filename)
                if is_low:
                    item.setForeground(_LOW_STOCK_COLOR)
                self.filament_list.setItem(row, col, item)

        self.filament_list.blockSignals(False)
        self.count_label.setText(
            tr('filaments_count', count=len(sorted_filaments), low=low_count))

        self._adjust_column_widths()

    def update_details_panel(self, data: Dict[str, Any]) -> None:
        """
        Update the details panel with filament information.

        Args:
            data: Dictionary containing filament data.
        """
        self._current_filename = data.get('filename')

        def _safe_format(value, format_spec: str,
                         default_val: str = tr('not_available')) -> str:
            """Safely format a numeric value with a format specifier."""
            try:
                return format(float(value), format_spec)
            except (ValueError, TypeError):
                return default_val

        self.details_text.setPlainText(
            f"{tr('detail_brand')}: {data.get('brand', tr('not_available'))}\n"
            f"{tr('detail_material')}: {data.get('material', tr('not_available'))}\n"
            f"{tr('detail_color')}: {data.get('color', tr('not_available'))}\n"
            f"{tr('detail_description')}: {data.get('description', tr('not_available'))}")

        self.properties_text.setPlainText(
            f"{tr('detail_diameter')}: {_safe_format(data.get('diameter'), '.2f')} mm\n"
            f"{tr('detail_density')}: {_safe_format(data.get('density'), '.2f')} g/cm³\n"
            f"{tr('detail_cost_per_kg')}: €{_safe_format(data.get('cost_per_kg'), '.2f')}\n"
            f"{tr('detail_cost_per_meter')}: €{_safe_format(data.get('cost_per_meter'), '.4f')}\n"
            f"{tr('detail_initial_qty')}: {_safe_format(data.get('initial_quantity'), '.1f')} g\n"
            f"{tr('detail_remaining_qty')}: {_safe_format(data.get('remaining_quantity'), '.1f')} g\n"
            f"{tr('detail_last_used')}: {data.get('last_used', tr('never'))}")

        self.slicer_settings_text.setPlainText(
            str(data.get('slicer_settings', tr('no_slicer_settings'))))

        self._update_image_panel(data.get('image'))

    def _update_image_panel(self, image_name: Optional[str]) -> None:
        """Lazily load and display the filament image, or show a hint."""
        pixmap = (self.controller.get_filament_photo(image_name)
                  if image_name else None)
        self._filament_photo = pixmap  # keep a reference alive
        if pixmap is not None and not pixmap.isNull():
            self.image_label.setPixmap(pixmap)
            self.image_label.setText('')
        else:
            self._reset_image_hint()

    def clear_details_panel(self) -> None:
        """
        Clear all content from the details panel tabs.

        Resets the text in all detail tabs to be empty and disabled.
        """
        self._current_filename = None
        self._filament_photo = None
        for widget in (self.details_text, self.properties_text,
                       self.slicer_settings_text):
            widget.clear()
        self._reset_image_hint()

    def get_selected_filenames(self) -> List[str]:
        """Return the filenames of all currently selected rows."""
        rows = sorted({item.row()
                       for item in self.filament_list.selectedItems()})
        filenames = []
        for row in rows:
            item = self.filament_list.item(row, 0)
            if item is not None:
                filenames.append(item.data(Qt.UserRole))
        return filenames

    def get_search_query(self) -> str:
        """
        Get the current search query from the search box.

        Returns:
            str: The current search text entered by the user.
        """
        return self.search_edit.text()

    def _adjust_column_widths(self) -> None:
        """Adjust column widths based on content (sampled for performance)."""
        metrics = QFontMetrics(QFont())
        visible = set(self.columns)
        row_count = min(self.filament_list.rowCount(), _COLUMN_MEASURE_SAMPLE)

        for col, (cid, tr_key, _dk, _kind) in enumerate(ALL_COLUMNS):
            if cid not in visible:
                continue
            max_text = tr(tr_key)
            for row in range(row_count):
                item = self.filament_list.item(row, col)
                if item is not None and len(item.text()) > len(max_text):
                    max_text = item.text()
            width = metrics.horizontalAdvance(max_text) + 30
            if self.filament_list.columnWidth(col) < width:
                self.filament_list.setColumnWidth(col, width)
