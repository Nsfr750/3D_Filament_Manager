"""
Add/Edit Filament Dialog

This module provides a dialog for adding new filaments or editing existing ones.
"""
import json

from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QMessageBox,
    QPlainTextEdit, QTabWidget, QVBoxLayout, QWidget,
)


class AddEditDialog(QDialog):
    """
    A modal dialog for adding new filaments or editing existing ones.

    This dialog provides a form with fields for all filament properties including:
    - Basic information (brand, material, color, description)
    - Physical properties (diameter, density)
    - Quantity and cost information
    - Custom slicer settings in a text area

    The dialog can be used in two modes:
    1. Add mode: When creating a new filament (filament_data is None)
    2. Edit mode: When modifying an existing filament (filament_data contains current values)
    """

    def __init__(self, parent, controller, title="Add/Edit Filament",
                 filament_data=None, original_filename=None):
        """
        Initialize the Add/Edit Filament dialog.

        Args:
            parent: The parent widget
            controller: The controller that will handle the filament data
            title: Dialog title (default: "Add/Edit Filament")
            filament_data: Dictionary containing existing filament data for editing,
                         or None for creating a new filament
            original_filename: Original filename if editing, None for new filaments
        """
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.controller = controller
        self.filament_data = filament_data or {}
        self.original_filename = original_filename
        self.entries = {}
        self.result = None

        layout = QVBoxLayout(self)
        self.body(layout)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel, parent=self)
        buttons.accepted.connect(self.ok)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        if self.entries:
            next(iter(self.entries.values())).setFocus()

        self.resize(520, 560)
        self.exec()

    def body(self, layout):
        """Create dialog body inside the given layout."""
        notebook = QTabWidget(self)
        layout.addWidget(notebook)

        # Basic Info Tab
        basic_tab = QWidget(notebook)
        notebook.addTab(basic_tab, "Basic Info")
        self._create_fields(basic_tab, [
            ("Brand", "brand", ""),
            ("Material", "material", ""),
            ("Color", "color", ""),
            ("Description", "description", ""),
            ("Vendor", "vendor", ""),
            ("Vendor SKU", "vendor_sku", ""),
            ("Purchase Date", "purchase_date", ""),
            ("Purchase Location", "purchase_location", ""),
        ])

        # Physical Properties Tab
        props_tab = QWidget(notebook)
        notebook.addTab(props_tab, "Properties")
        self._create_fields(props_tab, [
            ("Diameter (mm)", "diameter", "1.75"),
            ("Density (g/cm³)", "density", "1.24"),
            ("Melting Point (°C)", "melting_point", ""),
            ("Glass Transition Temp. (°C)", "glass_transition_temp", ""),
            ("Tensile Strength (MPa)", "tensile_strength", ""),
            ("Flexural Modulus (MPa)", "flexural_modulus", ""),
            ("Impact Strength (J/m)", "impact_strength", ""),
        ])

        # Quantity & Cost Tab
        qty_tab = QWidget(notebook)
        notebook.addTab(qty_tab, "Quantity & Cost")
        self._create_fields(qty_tab, [
            ("Initial Weight (g)", "initial_weight", "1000"),
            ("Remaining Weight (g)", "remaining_weight", "1000"),
            ("Price", "price", ""),
            ("Price per Unit", "price_per_unit", ""),
            ("Currency", "currency", "EUR"),
            ("Purchase URL", "purchase_url", ""),
        ])

        # Slicer Settings Tab
        slicer_tab = QWidget(notebook)
        notebook.addTab(slicer_tab, "Slicer Settings")
        slicer_layout = QVBoxLayout(slicer_tab)
        self.slicer_text = QPlainTextEdit(slicer_tab)
        self.slicer_text.setPlaceholderText(
            "Custom Slicer Settings (JSON format):")
        slicer_layout.addWidget(self.slicer_text)

        if self.filament_data and "slicer_settings" in self.filament_data:
            try:
                self.slicer_text.setPlainText(
                    json.dumps(self.filament_data["slicer_settings"], indent=2))
            except (TypeError, ValueError):
                self.slicer_text.setPlainText(
                    str(self.filament_data["slicer_settings"]))

    def _create_fields(self, parent, fields):
        """Create a form of label/entry pairs inside the given tab."""
        form = QFormLayout(parent)
        for label, key, default in fields:
            entry = QLineEdit(parent)
            value = (self.filament_data.get(key, default)
                     if self.filament_data else default)
            entry.setText(str(value))
            form.addRow(f"{label}:", entry)
            self.entries[key] = entry

    def ok(self):
        """Process the form when OK is clicked."""
        if not self.validate():
            return
        self.apply()
        if self.result is not None:
            self.controller.save_filament(self.result, self.original_filename)
        self.accept()

    def validate(self):
        """Validate the form data."""
        required = ["brand", "material", "diameter", "density"]
        for field in required:
            if field in self.entries and not self.entries[field].text().strip():
                QMessageBox.warning(
                    self, "Validation Error",
                    f"{field.replace('_', ' ').title()} is a required field.")
                return False

        try:
            float(self.entries["diameter"].text())
            float(self.entries["density"].text())
            for key in ("initial_weight", "remaining_weight",
                        "price", "price_per_unit"):
                if self.entries[key].text():
                    float(self.entries[key].text())
        except ValueError:
            QMessageBox.critical(
                self, "Validation Error",
                "Please enter valid numeric values for all numeric fields.")
            return False

        return True

    def apply(self):
        """Process the form data and store the result."""
        result = {key: widget.text().strip()
                  for key, widget in self.entries.items()}

        slicer_text = self.slicer_text.toPlainText().strip()
        if slicer_text:
            try:
                result["slicer_settings"] = json.loads(slicer_text)
            except json.JSONDecodeError:
                # If not valid JSON, store as plain text
                result["slicer_settings"] = slicer_text

        # Convert numeric fields
        for key in ("diameter", "density", "initial_weight", "remaining_weight",
                    "price", "price_per_unit"):
            if key in result and result[key]:
                result[key] = float(result[key])

        # Add original filename if in edit mode
        if self.original_filename:
            result["original_filename"] = self.original_filename

        self.result = result

    def get_result(self):
        """Return the form data as a dictionary."""
        return self.result
