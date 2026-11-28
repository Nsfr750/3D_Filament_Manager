# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.4.0] - 2026-11-28

### Changed in v1.4.0

* **UI Framework**: Migrated the entire user interface from tkinter to PySide6 (Qt). All windows, dialogs, menus, the filament table, the status bar and matplotlib charts now use Qt widgets
* **Drag & Drop**: Filament images now use native Qt drag & drop — the optional `tkinterdnd2` dependency is no longer needed
* **Image Processing**: Replaced PIL/Pillow with Wand (ImageMagick) everywhere (barcode scanning, logos, QR codes). Barcode generation uses python-barcode's SVGWriter rendered via QtSvg
* **Configuration**: Settings are now stored in a JSON config file in the per-user application config directory (via `src/config.py`), instead of a `settings.json` file in the working directory
* **Event Loop**: `QApplication.exec()` replaces `tk.mainloop()`; `QTimer` replaces `root.after()` for deferred callbacks

### Removed in v1.4.0

* **Dependencies**: Dropped `tkinter`/`tkinterdnd2`/`Pillow` requirements — fixes launching on systems without Tk (e.g. Windows Python builds without Tcl/Tk)

### Added in v1.4.0

* **SECURITY.md**: Security policy with vulnerability reporting instructions

## [1.3.0] - 2026-11-28

### Added in v1.3.0

* **Dashboard**: New statistics dashboard (Tools > Dashboard) with inventory summary, usage charts, price history with linear trend prediction, and a low-stock list
* **Cost per Print Estimation**: Estimate the cost of a print from grams used and record usage directly from the dashboard (updates spool stock automatically)
* **Price Trend Predictions**: 30-day price forecast based on a linear fit of the recorded price history
* **Undo/Redo**: Full undo/redo support (Ctrl+Z / Ctrl+Y) for add, edit, delete and batch operations via the new Edit menu
* **Customizable Columns**: Show/hide columns in the filament list from View > Columns (diameter, density, cost, vendor, ...); persisted in settings
* **Batch Editing**: Apply a property change to multiple selected filaments at once (Edit > Batch Edit)
* **Filament Images**: Attach an image to each filament (new Image tab) with lazy loading and drag & drop support when `tkinterdnd2` is installed; browse button always available
* **Inventory Management**: Low-stock alerts — filaments below a configurable threshold are highlighted in red and listed in the dashboard; threshold configurable in Settings
* **Status Bar**: Shows filament count, low-stock count and action feedback

### Changed in v1.3.0

* **Layout**: Resizable panels using a PanedWindow, scrollbars on all detail tabs, larger default window (1024x640)
* **Performance**: Debounced search input, sampled column auto-sizing, LRU cache with mtime validation for parsed filament data, lazy image loading
* **Data**: Filament profiles are now saved in standard Cura `fdm_material` XML format; metadata load includes usage and cost fields

### Fixed in v1.3.0

* **Startup**: Fixed `NameError`/`ModuleNotFoundError` that prevented the app from starting (broken `version_info`/`get_version` imports)
* **Add/Edit**: Fixed the Add/Edit dialog never saving data (the result was discarded)
* **Details Panel**: Fixed namespaced XML parsing so brand/material/settings are shown correctly
* **List**: The Remaining column now shows the real remaining quantity instead of always `0.0 g`
* **Search**: Deleting a filament now removes it from the search index
* **Translations**: Added missing English/Italian strings (backup dialog, settings) and removed unused Patreon/Discord entries

## [1.2.0] - 2025-08-25

### Added in v1.2.0

* **Price Analysis**: Added interactive price analysis with visualizations
* **Price Tracking**: Implemented price history tracking for filaments
* **Vendor Comparison**: Added vendor price comparison chart
* **Price Statistics**: Added price statistics (min, max, avg, trend)
* **Time Range Filtering**: Added time-based filtering for price history

### Changed in v1.2.0

* **Dependencies**: Added matplotlib for data visualization
* **UI**: Enhanced price tracker dialog with new analysis features
* **Documentation**: Updated README with new features and requirements

## [1.1.1] - 2025-08-24

### Fixed in v1.1.1

* **Backup Dialog**: Fixed theme initialization error when opening backup management
* **Italian Localization**: Added missing translations for backup dialog strings
* **Error Handling**: Improved error handling in backup management

## [1.1.0] - 2025-08-24

### Added in v1.1.0

* **Enhanced UI**: Added emoji icons to menu items for better visual feedback
* **Improved Settings**: All settings are now saved in the `config/` directory
* **Dark/Light Theme Toggle**: Added a theme toggle with appropriate icons

### Changed in v1.1.0

* **Code Quality**: Improved code organization and removed unused dependencies
* **Dependencies**: Updated and optimized project dependencies
* **Documentation**: Updated README and CHANGELOG with latest changes

### Fixed in v1.1.0

* **Menu System**: Fixed menu implementation to use standard Tkinter Menu
* **Settings Persistence**: Ensured settings are properly saved and loaded

## [1.0.0] - 2025-06-13

### Added in v1.0.0

* **Complete Application Rewrite**: Migrated from a single-file script to a modular, multi-file architecture for improved maintainability and scalability.
* **Full-Featured GUI**: Developed a new graphical user interface using Python's native `tkinter` library.
* **Filament List**: Implemented a `ttk.Treeview` to display all filament profiles with sortable columns.
* **Dynamic Filtering**: Added a search bar to filter the filament list in real-time.
* **Detailed View**: Created a tabbed panel to show detailed information and slicer settings for the selected filament.
* **CRUD Functionality**: Implemented "Add", "Edit", and "Delete" operations for filament profiles.
* **Import/Export**: Added functionality to import and export filament profiles as `.zip` archives.
* **Localization**: Integrated dual-language support for English and Italian.
* **Dialogs**: Created "About", "Help", and "Sponsor" dialogs.
* **Robust Logging**: Implemented comprehensive logging for debugging and error tracking.

### Fixed in v1.0.0

* **Critical Edit Dialog Crash**: Resolved a `KeyError` that occurred when opening the "Edit Filament" dialog.
* **Blank Edit Dialog**: Fixed a bug where the edit dialog would open with empty fields.
* **Data Saving Errors**: Corrected multiple `KeyError` crashes that prevented filament edits from being saved.
* **Column Sorting**: Fixed and enhanced the sorting logic to work correctly for all columns, including numeric and text data.
* **Sponsor Dialog**: Ensured the sponsor dialog appears correctly when triggered from the menu.
* **UI Stability**: Addressed various minor bugs and data type mismatches to improve overall application stability.
