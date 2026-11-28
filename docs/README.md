# 3D Filament Manager Documentation

Welcome to the official documentation for the 3D Filament Manager application. This documentation will help you understand, install, and use the application effectively.

## Table of Contents

1. [Overview](#overview)
2. [Installation](#installation)
3. [Quick Start](#quick-start)
4. [User Guide](#user-guide)
5. [Features](#features)
6. [Troubleshooting](#troubleshooting)
7. [Contributing](#contributing)
8. [License](#license)

## Overview

The 3D Filament Manager is a desktop application designed to help 3D printing enthusiasts and professionals manage their filament inventory, track usage, and maintain detailed information about their 3D printing materials.

## Installation

### Prerequisites

- Python 3.9 or higher
- pip (Python package manager)
- ImageMagick (required by Wand for image processing)
- Git (optional, for development)

### Installation Steps

1. Clone the repository (or download the source code):

   ```bash
   git clone https://github.com/Nsfr750/3D_Filament_Manager.git
   cd 3D_Filament_Manager
   ```

2. Install the required dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Run the application:

   ```bash
   python main.py
   ```

## Quick Start

1. Launch the application using `python main.py`
2. Use the main interface to add, edit, or remove filament entries
3. Track your filament usage and manage your inventory

## User Guide

### Main Interface

[Describe the main interface components here]

### Adding a New Filament

[Steps to add a new filament]

### Managing Inventory

[How to manage and track filament inventory]

## Features

- **Qt-based UI**: Modern interface built with PySide6 (light/dark themes)
- **Filament Management**: Add, edit, and remove filament entries
- **Dashboard**: Usage statistics, price trends and low-stock alerts
- **Undo/Redo**: Revert any add, edit, delete or batch operation
- **Filament Images**: Attach images with lazy loading and drag & drop
- **Barcode Support**: Scan and generate barcodes for quick identification
- **Price Tracking**: Monitor filament costs and usage
- **Multi-language Support**: Available in English and Italian
- **Backup & Restore**: Safeguard your data with automatic backups
- **Batch Editing**: Update multiple filaments at once

## Troubleshooting

### Common Issues

1. **Application won't start**
   - Ensure all dependencies are installed
   - Check the log file for error messages

2. **Missing dependencies**
   - Run `pip install -r requirements.txt` to install all required packages

## Contributing

Contributions are welcome! Please read our [Contributing Guidelines](CONTRIBUTING.md) for details on how to contribute to this project.

## License

This project is licensed under the GPLv3 License - see the [LICENSE](LICENSE) file for details.

---

© 2023-2026 Tuxxle. All rights reserved.
