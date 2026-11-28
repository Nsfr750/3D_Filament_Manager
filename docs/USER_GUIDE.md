# User Guide

## Table of Contents

1. [Getting Started](#getting-started)
2. [Main Interface](#main-interface)
3. [Filament Management](#filament-management)
4. [Filament Images](#filament-images)
5. [Tools](#tools)
6. [Backup & Restore](#backup--restore)
7. [Settings](#settings)
8. [Keyboard Shortcuts](#keyboard-shortcuts)

## Getting Started

### First Launch

When you first launch the 3D Filament Manager, it will create the necessary directories and configuration files in your user application data folder.

### Application Layout

The main window (a Qt-based interface) is divided into the following sections:

- **Menu Bar**: Access to all application features
- **Filament List**: Displays all your filaments in a sortable table
- **Action Buttons**: Add, Edit, Delete and Batch Edit below the list
- **Details Panel**: Tabbed view (Details, Properties, Slicer Settings, Image) for the selected filament
- **Status Bar**: Shows filament count, low-stock count and action feedback

The two panels are separated by a draggable splitter — resize them as you like.

## Main Interface

### Menu Options

#### File Menu

- **Reload Filaments**: Re-scan the `fdm/` directory and refresh the list
- **Backup**: Create, restore and manage backups
- **Import/Export Filaments**: Share your library as `.zip` archives
- **Exit**: Close the application

#### Edit Menu

- **Undo** (`Ctrl+Z`): Revert the last add/edit/delete/batch operation
- **Redo** (`Ctrl+Y`): Re-apply the last undone operation
- **Batch Edit**: Apply a property change to multiple selected filaments

#### Language Menu

- Switch between English and Italian (selection persists across restarts)

#### View Menu

- **Dark Mode**: Toggle between dark and light themes
- **Columns**: Show/hide individual columns in the filament list
- **Settings**: Open the settings dialog

#### Tools Menu

- **Dashboard**: Inventory statistics, usage charts, price trends and the low-stock list
- **Price Tracker**: Interactive price history and vendor comparison
- **Barcode Utility**: Scan and generate barcodes for filaments

#### Help Menu

- **Help**: Usage documentation
- **About**: Version and license information
- **Sponsor**: Ways to support the project

## Filament Management

### Adding a New Filament

1. Click the **Add Filament** button below the list
2. Fill in the filament details (brand, material, color, diameter, weight, cost, notes, ...)
3. Click **Save** to add the filament to your inventory

### Editing a Filament

1. Select a filament from the list
2. Click the **Edit Filament** button
3. Modify the desired fields
4. Click **Save** to apply changes

### Deleting Filaments

1. Select one or more filaments (Ctrl/Shift-click for multi-select)
2. Click **Delete Filament** and confirm

### Batch Editing

1. Select multiple filaments in the list
2. Choose **Edit > Batch Edit** (or the Batch Edit button)
3. Pick a property and a new value — it is applied to every selected filament

### Undo/Redo

Every add, edit, delete and batch operation can be reverted with `Ctrl+Z`
and re-applied with `Ctrl+Y`. The Edit menu shows what will be undone/redone.

### Filtering and Sorting

- Use the search box to filter filaments by any property (input is debounced)
- Click on column headers to sort the list
- Use **View > Columns** to show or hide columns

### Low-Stock Alerts

Filaments whose remaining quantity falls below the configured threshold are
highlighted in the list and shown in the dashboard's low-stock section.
The threshold can be changed in **View > Settings**.

## Filament Images

Each filament can have an associated image, shown in the **Image** tab of
the details panel:

- Drag & drop an image file onto the Image tab
- Or use the **Set Image** button to browse for a file
- Use **Remove Image** to detach it

Images are processed with Wand (ImageMagick) and loaded lazily.

## Tools

### Dashboard

**Tools > Dashboard** opens a statistics view with:

- Inventory summary (total spools, weight, value)
- Usage and price charts
- 30-day price trend prediction
- Cost-per-print estimation with usage recording
- The current low-stock list

### Price Tracker

**Tools > Price Tracker** shows interactive price history, statistics
(min/max/average/trend) and a vendor price comparison.

### Barcode Utility

**Tools > Barcode Utility** scans barcodes from image files (via pyzbar +
Wand) and generates printable barcodes for your filaments.

## Backup & Restore

### Creating a Backup

1. Go to **File > Backup > Create Backup**
2. A timestamped backup is created in the configured backup directory

Automatic backups can also run at startup/exit (see Settings).

### Restoring from Backup

1. Go to **File > Backup > Restore Backup** or **Manage Backups**
2. Select a backup and confirm the restore
3. Restart the application to see the restored data

## Settings

Access settings via **View > Settings**:

- **General**: Language, dark mode, low-stock threshold
- **Backup**: Auto-backup on startup/exit, backup directory, max backups, include logs

Settings are stored in a JSON file inside the per-user application
config directory.

## Keyboard Shortcuts

| Shortcut | Action |
| -------- | ------ |
| `Ctrl+Z` | Undo last operation |
| `Ctrl+Y` | Redo last operation |
| `Ctrl+Click` / `Shift+Click` | Multi-select filaments |

### Navigation

- `↑/↓`: Navigate through filaments
- `Home/End`: Jump to first/last filament
- `Page Up/Down`: Scroll through list

---

For additional help or to report issues, please visit our [GitHub repository](https://github.com/Nsfr750/3D_Filament_Manager).
