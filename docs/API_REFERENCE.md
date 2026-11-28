# API Reference

This document provides detailed information about the 3D Filament Manager's API, including classes, methods, and their usage.

## Table of Contents

1. [Core Classes](#core-classes)
   - [FilamentManagerApp](#filamentmanagerapp)
   - [FilamentManager](#filamentmanager)
   - [MainWindow](#mainwindow)
2. [Data Models](#data-models)
3. [UI Components](#ui-components)
4. [Utilities](#utilities)

## Core Classes

### FilamentManagerApp

The main application controller class that manages the application lifecycle and coordinates between different components.

**Location**: `src/app.py`

#### FilamentManagerApp Methods

```python
def __init__(self, app):
    """
    Initialize the FilamentManager application.

    Args:
        app: The QApplication instance.
    """

def run(self):
    """Start the Qt application event loop."""

def _load_settings(self):
    """Load application settings from settings file."""

def _save_settings(self):
    """Save current settings to file."""

def add_filament(self, filament_data):
    """
    Add a new filament to the inventory.
    
    Args:
        filament_data (dict): Dictionary containing filament properties.
    """

def edit_filament(self, filament_id, new_data):
    """
    Edit an existing filament.
    
    Args:
        filament_id: ID of the filament to edit
        new_data: Dictionary of updated filament properties
    """

def delete_filament(self, filament_id):
    """
    Delete a filament from the inventory.
    
    Args:
        filament_id: ID of the filament to delete
    """
```

### FilamentManager

Handles all data operations related to filament management.

**Location**: `src/data/filament_manager.py`

#### FilamentManager Methods

```python
def __init__(self, data_file=None):
    """
    Initialize the FilamentManager.
    
    Args:
        data_file (str, optional): Path to the data file. Defaults to None.
    """

def load_filaments(self):
    """Load filaments from the data file."""

def save_filaments(self):
    """Save current filaments to the data file."""

def get_filament(self, filament_id):
    """
    Get a filament by ID.
    
    Args:
        filament_id: ID of the filament to retrieve
    """

def get_all_filaments(self, filters=None):
    """
    Get all filaments matching optional filters.
    
    Args:
        filters (dict, optional): Dictionary of filters to apply
    """
```

### MainWindow

The main application window class (`QMainWindow`).

**Location**: `src/ui/main_window.py`

#### MainWindow Methods

```python
def __init__(self, parent, controller):
    """
    Initialize the main window.

    Args:
        parent: The parent widget
        controller: Reference to the FilamentManagerApp controller
    """

def setup_ui(self):
    """Create and arrange all UI elements."""

def update_filament_list(self, filaments):
    """
    Update the filament list display.

    Args:
        filaments: Mapping of filename to parsed filament data.
    """

def get_selected_filenames(self):
    """Return the filenames of the currently selected rows."""

def set_status(self, message):
    """Show a message in the status bar."""
```

## Data Models

### Filament

Represents a single filament spool.

**Location**: `src/data/models.py`

#### Properties

- `id`: Unique identifier
- `material`: Material type (PLA, ABS, PETG, etc.)
- `color`: Filament color
- `brand`: Manufacturer brand
- `weight`: Current weight in grams
- `purchase_date`: Date of purchase
- `purchase_price`: Purchase price in local currency
- `notes`: Additional notes

## UI Components

All UI components are built with PySide6 (Qt). Dialogs derive from `QDialog`.

### AddEditDialog

Dialog for adding or editing filament entries.

**Location**: `src/ui/dialogs/add_edit_dialog.py`

### BatchEditDialog

Dialog for applying a property change to multiple selected filaments.

**Location**: `src/ui/dialogs/batch_edit_dialog.py`

### SettingsDialog

Dialog for application settings (language, theme, backups, low-stock threshold).

**Location**: `src/ui/dialogs/settings_dialog.py`

### BackupDialog

Dialog for managing data backups (create, restore, delete, import).

**Location**: `src/ui/dialogs/backup_dialog.py`

### BarcodeDialog

Dialog for barcode scanning and generation. Uses Wand (ImageMagick) for
image decoding and python-barcode's SVGWriter rendered via QtSvg for
generation — no PIL/Pillow involved.

**Location**: `src/ui/dialogs/barcode_dialog.py`

### PriceTrackerDialog

Dialog for tracking filament prices (matplotlib with the QtAgg backend).

**Location**: `src/ui/dialogs/price_tracker_dialog.py`

### DashboardDialog

Statistics dashboard with inventory summary, usage charts, price trends
and the low-stock list (matplotlib with the QtAgg backend).

**Location**: `src/ui/dashboard.py`

### ImageDropLabel

`QLabel` subclass providing native Qt drag & drop for filament images.

**Location**: `src/ui/main_window.py`

## Utilities

### BackupManager

Handles application data backup and restore operations.

**Location**: `src/utils/backup_manager.py`

### ErrorLogger

Manages application error logging.

**Location**: `src/utils/error_logger.py`

### UndoManager

Snapshot-based undo/redo stacks for add, edit, delete and batch operations.

**Location**: `src/utils/undo_manager.py`

### ImageManager

Filament image loading and caching (lazy loading, mtime-aware LRU cache).
Uses Wand (ImageMagick) for image processing — no PIL/Pillow.

**Location**: `src/utils/image_manager.py`

### Config

Application configuration and constants, including the JSON settings file
(`SETTINGS_FILE`) stored in the per-user config directory.

**Location**: `src/config.py`

---

For more detailed information about specific components, please refer to the source code documentation.
