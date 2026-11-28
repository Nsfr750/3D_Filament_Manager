# 3D Filament Manager - To Do List

## Recently Completed

* **v1.4.0 (2026-11-28)**:
  * Migrated the entire UI from tkinter to PySide6 (Qt)
  * Replaced PIL/Pillow with Wand (ImageMagick) for all image processing
  * Settings now stored in a JSON config file in the user config directory
  * Native Qt drag & drop for filament images (tkinterdnd2 no longer needed)
  * Updated requirements.txt and created SECURITY.md

* **v1.3.0 (2026-11-28)**:
  * Added dashboard with usage/price statistics, trend prediction and cost-per-print estimation
  * Implemented undo/redo for all edit operations (Ctrl+Z / Ctrl+Y)
  * Added customizable columns and batch editing for the filament list
  * Added filament images with lazy loading and drag & drop support
  * Implemented low-stock alerts (highlighting, threshold setting, dashboard list)
  * Improved layout with resizable panels, scrollbars and a status bar
  * Optimized performance: debounced search, sampled column sizing, mtime-aware LRU cache
  * Fixed critical startup bugs, add/edit dialog never saving, namespaced XML parsing

* **v1.2.0 (2025-08-25)**:
  * Implemented interactive price analysis with visualizations
  * Added price history tracking for filaments
  * Created vendor price comparison chart
  * Added price statistics (min, max, avg, trend)
  * Implemented time-based filtering for price history
  * Integrated matplotlib for data visualization

* **v1.1.1 (2025-08-24)**:
  * Implemented automatic backup system
  * Fixed theme initialization in backup dialog
  * Added Italian translations for backup UI
  * Improved error handling in backup management
  * Added backup scheduling options

## Documentation

* Updated README with latest features
* Updated CHANGELOG with recent changes
* Added docstrings to all Python functions

* **v1.1.0 (2025-08-24)**:
  * Added emoji icons to menu items
  * Implemented settings persistence in config/
  * Added dark/light theme toggle
  * Fixed menu implementation issues
  * Improved code organization and documentation

* **v1.0.0 (2025-06-13)**:
  * Complete application rewrite with modular architecture
  * Full-featured GUI with filament management
  * Dynamic filtering and sorting
  * CRUD operations for filament profiles
  * Multi-language support (English/Italian)
  * Import/export functionality
  * Comprehensive logging system

## Future Enhancements (Backlog)

### UI/UX Improvements

* [x] Dashboard with filament usage and price statistics (v1.3.0)
  * [x] Price trend predictions (v1.3.0)
  * [x] Cost per print estimation (v1.3.0)
* [x] Drag and drop support for filament images (v1.3.0; native Qt drag & drop since v1.4.0)
* [x] Customizable columns in the filament list (v1.3.0)
* [x] Batch editing of filament properties (v1.3.0)
* [x] Add icons to buttons and menu items (v1.1.0)
* [x] Improve the layout and responsiveness of the UI (v1.3.0)
* [x] Filament inventory management (low stock alerts) (v1.3.0)
* [x] Add an "Undo/Redo" feature for edits (v1.3.0)
* [x] Optimize large filament library performance (v1.3.0)
* [x] Add lazy loading for filament images (v1.3.0)
* [x] Implement caching for frequently accessed data (v1.3.0)

### Changes

* [x] converire la app da tkinter a pyside6 (v1.4.0)
* [x] sostiruire pillow con wand (v1.4.0)
* [x] aggiungere supporto per i file di configurazione JSON (v1.4.0)
* [x] aggiornare requirements.txt (v1.4.0)
* [x] Aumentare il numero di versione a 1.3.0 (version.py e assets/version_info.txt)
* [x] creare SECURITY.md (v1.4.0)
* [x] aggiornare README.md CHANGELOG.md TO_DO.md e tutti i files in docs/ (v1.4.0)

### NEW FEATURES

* [ ] Refactor code to use more modern Python features
* [ ] Improve error handling and user feedback
* [ ] Add more comprehensive unit tests

### Packaging

* [ ] Create standalone executables for Windows, macOS, and Linux using PyInstaller or similar tools

---

Last updated: November 28, 2026
