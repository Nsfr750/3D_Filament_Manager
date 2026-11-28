"""
Batch edit dialog.

Apply the same property change to several filaments at once. The user picks
a field, enters the new value, and the change is applied to every selected
filament through the controller.
"""
from typing import Any, Dict, List, Optional

from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit,
    QMessageBox, QPlainTextEdit, QVBoxLayout,
)

from src.ui.lang import tr

# Fields offered for batch editing: (translation key, data key)
BATCH_FIELDS = [
    ('label_brand', 'brand'),
    ('label_material', 'material'),
    ('label_color', 'color'),
    ('label_vendor', 'vendor'),
    ('label_diameter', 'diameter'),
    ('label_density', 'density'),
    ('label_spool_weight', 'weight'),
    ('label_initial_qty', 'initial_quantity'),
    ('label_used_qty', 'used_quantity'),
    ('label_cost', 'cost_per_kg'),
    ('detail_description', 'description'),
]

_NUMERIC_KEYS = {'diameter', 'density', 'weight', 'initial_quantity',
                 'used_quantity', 'cost_per_kg'}


class BatchEditDialog(QDialog):
    """
    Modal dialog for editing a property on multiple filaments at once.

    Args:
        parent: Parent widget.
        controller: Application controller.
        filenames: Filament filenames selected for editing.
    """

    def __init__(self, parent, controller, filenames: List[str]):
        super().__init__(parent)
        self.controller = controller
        self.filenames = list(filenames)
        self.result: Optional[Dict[str, Any]] = None

        self.setWindowTitle(tr('batch_edit_title'))
        self.setModal(True)

        layout = QVBoxLayout(self)

        count_label = QLabel(
            tr('batch_edit_count', count=len(self.filenames)), self)
        font = count_label.font()
        font.setBold(True)
        font.setPointSize(10)
        count_label.setFont(font)
        layout.addWidget(count_label)

        form = QFormLayout()
        self.field_combo = QComboBox(self)
        self.field_combo.addItems([tr(k) for k, _ in BATCH_FIELDS])
        self.field_combo.setCurrentIndex(0)
        form.addRow(tr('batch_field'), self.field_combo)

        self.value_edit = QLineEdit(self)
        form.addRow(tr('batch_value'), self.value_edit)
        layout.addLayout(form)

        layout.addWidget(QLabel(tr('batch_selected'), self))
        preview = QPlainTextEdit("\n".join(self.filenames), self)
        preview.setReadOnly(True)
        preview.setMaximumBlockCount(0)
        preview.setFixedHeight(110)
        layout.addWidget(preview)

        buttons = QDialogButtonBox(self)
        apply_btn = buttons.addButton(
            tr('apply'), QDialogButtonBox.AcceptRole)
        apply_btn.clicked.connect(self._on_apply)
        buttons.addButton(
            tr('cancel'), QDialogButtonBox.RejectRole)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.exec()

    def _selected_key(self) -> str:
        """Return the data key of the currently selected field."""
        index = self.field_combo.currentIndex()
        return BATCH_FIELDS[index][1] if 0 <= index < len(BATCH_FIELDS) else ''

    def _on_apply(self) -> None:
        """Validate the value and apply the batch edit."""
        key = self._selected_key()
        value = self.value_edit.text().strip()
        if not key:
            return
        if not value:
            QMessageBox.warning(self, tr('error_title'), tr('batch_empty_value'))
            return
        if key in _NUMERIC_KEYS:
            try:
                value = float(value)
            except ValueError:
                QMessageBox.critical(
                    self, tr('error_title'), tr('batch_invalid_number'))
                return

        answer = QMessageBox.question(
            self, tr('batch_edit_title'),
            tr('batch_confirm_msg', count=len(self.filenames),
               field=self.field_combo.currentText(), value=value))
        if answer != QMessageBox.Yes:
            return

        self.result = {key: value}
        self.accept()


def show_batch_edit_dialog(parent, controller,
                           filenames: List[str]) -> Optional[Dict[str, Any]]:
    """
    Show the batch edit dialog.

    Returns:
        The {field: value} update dictionary, or None if cancelled.
    """
    dialog = BatchEditDialog(parent, controller, filenames)
    return dialog.result
