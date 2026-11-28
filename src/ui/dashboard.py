"""
Dashboard dialog with filament usage and price statistics (PySide6).

Provides an at-a-glance overview of the filament inventory:
- Summary cards (spool count, remaining weight, stock value, low stock)
- Usage / inventory charts (matplotlib via QtAgg backend)
- Price history with linear trend prediction
- Cost-per-print estimation and manual usage recording
"""
import logging
from datetime import datetime
from typing import Any, Dict, List

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QTableWidget,
    QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from src.ui.lang import tr
from src.data.price_tracker import PriceTracker
from src.analysis.cost_analyzer import CostAnalyzer
from src.config import APP_DATA_DIR

logger = logging.getLogger(__name__)

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:  # pragma: no cover
    np = None
    HAS_NUMPY = False

try:
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
    HAS_MPL = True
except ImportError:  # pragma: no cover
    Figure = None
    FigureCanvasQTAgg = None
    HAS_MPL = False


def _to_float(value: Any, default: float = 0.0) -> float:
    """Safely convert a value to float."""
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


class DashboardDialog(QDialog):
    """
    Dashboard window showing inventory, usage and price statistics.

    Args:
        parent: Parent widget.
        controller: Application controller (provides data_manager and
            low-stock threshold settings).
    """

    def __init__(self, parent, controller):
        super().__init__(parent)
        self.parent = parent
        self.controller = controller
        self.data_manager = controller.data_manager
        self.price_tracker = PriceTracker(data_dir=APP_DATA_DIR)
        self.cost_analyzer = CostAnalyzer(data_dir=APP_DATA_DIR)

        self.setWindowTitle(tr('dashboard_title'))
        self.setModal(False)
        self.resize(900, 620)
        self.setMinimumSize(700, 500)

        layout = QVBoxLayout(self)
        self._build_summary(layout)
        self._build_notebook(layout)
        self._build_close_button(layout)
        self.refresh()
        self.show()

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def _build_summary(self, layout: QVBoxLayout) -> None:
        """Create the top strip of summary cards."""
        summary = QHBoxLayout()
        layout.addLayout(summary)

        self._stat_labels: Dict[str, QLabel] = {}
        cards = [
            ('dash_total_spools', '0'),
            ('dash_total_remaining', '0 g'),
            ('dash_inventory_value', '€0.00'),
            ('dash_low_stock', '0'),
        ]
        for key, default in cards:
            group = QGroupBox(tr(key), self)
            group_layout = QVBoxLayout(group)
            label = QLabel(default, group)
            font = label.font()
            font.setPointSize(14)
            font.setBold(True)
            label.setFont(font)
            label.setAlignment(Qt.AlignCenter)
            group_layout.addWidget(label)
            summary.addWidget(group)
            self._stat_labels[key] = label

    def _build_notebook(self, layout: QVBoxLayout) -> None:
        """Create the tabbed area with charts, prices and estimator."""
        notebook = QTabWidget(self)
        layout.addWidget(notebook, 1)

        self.overview_tab = QWidget(notebook)
        notebook.addTab(self.overview_tab, tr('dash_tab_overview'))
        self._build_overview_tab(self.overview_tab)

        self.prices_tab = QWidget(notebook)
        notebook.addTab(self.prices_tab, tr('dash_tab_prices'))
        self._build_prices_tab(self.prices_tab)

        self.estimator_tab = QWidget(notebook)
        notebook.addTab(self.estimator_tab, tr('dash_tab_estimator'))
        self._build_estimator_tab(self.estimator_tab)

        self.stock_tab = QWidget(notebook)
        notebook.addTab(self.stock_tab, tr('dash_tab_stock'))
        self._build_stock_tab(self.stock_tab)

    def _build_close_button(self, layout: QVBoxLayout) -> None:
        """Add the close button (bottom right, red with white text)."""
        row = QHBoxLayout()
        row.addStretch(1)
        close_btn = QPushButton(tr('close'), self, clicked=self.accept)
        close_btn.setObjectName('redButton')
        row.addWidget(close_btn)
        layout.addLayout(row)

    # ------------------------------------------------------------------
    # Overview tab
    # ------------------------------------------------------------------
    def _build_overview_tab(self, parent: QWidget) -> None:
        """Create inventory charts (or a hint when matplotlib is missing)."""
        tab_layout = QVBoxLayout(parent)
        if not HAS_MPL:
            hint = QLabel(tr('dash_no_matplotlib'), parent)
            hint.setWordWrap(True)
            hint.setAlignment(Qt.AlignCenter)
            tab_layout.addWidget(hint)
            return
        self._charts_frame = QWidget(parent)
        self._charts_layout = QVBoxLayout(self._charts_frame)
        self._charts_layout.setContentsMargins(0, 0, 0, 0)
        tab_layout.addWidget(self._charts_frame)

    @staticmethod
    def _clear_layout(layout) -> None:
        """Remove and delete all widgets inside a layout."""
        while layout.count():
            item = layout.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()

    def _draw_overview_charts(self, filaments: Dict[str, Dict[str, Any]]) -> None:
        """Draw remaining-by-material and value-by-brand bar charts."""
        if not HAS_MPL:
            return
        self._clear_layout(self._charts_layout)

        by_material: Dict[str, float] = {}
        value_by_brand: Dict[str, float] = {}
        for meta in filaments.values():
            material = meta.get('material') or '?'
            brand = meta.get('brand') or '?'
            remaining = _to_float(meta.get('remaining_quantity'))
            cost = _to_float(meta.get('cost_per_kg'))
            by_material[material] = by_material.get(material, 0.0) + remaining
            value_by_brand[brand] = (value_by_brand.get(brand, 0.0)
                                     + remaining * cost / 1000.0)

        fig = Figure(figsize=(8.5, 4.6), dpi=100)
        ax1 = fig.add_subplot(121)
        items = sorted(by_material.items(), key=lambda x: x[1],
                       reverse=True)[:12]
        if items:
            ax1.barh([k for k, _ in items][::-1],
                     [v for _, v in items][::-1], color='#1e88e5')
        ax1.set_title(tr('dash_remaining_by_material'))
        ax1.set_xlabel('g')

        ax2 = fig.add_subplot(122)
        items2 = sorted(value_by_brand.items(), key=lambda x: x[1],
                        reverse=True)[:12]
        if items2:
            ax2.barh([k for k, _ in items2][::-1],
                     [v for _, v in items2][::-1], color='#43a047')
        ax2.set_title(tr('dash_value_by_brand'))
        ax2.set_xlabel('€')

        fig.tight_layout()
        canvas = FigureCanvasQTAgg(fig)
        canvas.draw()
        self._charts_layout.addWidget(canvas)

    # ------------------------------------------------------------------
    # Prices tab
    # ------------------------------------------------------------------
    def _build_prices_tab(self, parent: QWidget) -> None:
        """Create the price history / prediction area."""
        tab_layout = QVBoxLayout(parent)

        top = QHBoxLayout()
        top.addWidget(QLabel(tr('dash_filament'), parent))
        self.price_combo = QComboBox(parent)
        self.price_combo.setMinimumWidth(300)
        self.price_combo.currentTextChanged.connect(
            lambda _text: self._draw_price_chart())
        top.addWidget(self.price_combo)
        top.addStretch(1)
        tab_layout.addLayout(top)

        self._price_info = QLabel('', parent)
        tab_layout.addWidget(self._price_info)

        self._price_chart_frame = QWidget(parent)
        self._price_chart_layout = QVBoxLayout(self._price_chart_frame)
        self._price_chart_layout.setContentsMargins(0, 0, 0, 0)
        tab_layout.addWidget(self._price_chart_frame, 1)

    def _draw_price_chart(self) -> None:
        """Draw price history with a linear trend prediction for the selection."""
        self._clear_layout(self._price_chart_layout)
        self._price_info.setText('')

        filament_id = self.price_combo.currentText()
        if not filament_id:
            return
        history = self.price_tracker.get_price_history(filament_id)
        if not history or len(history.entries) < 2:
            no_data = QLabel(tr('dash_no_price_data'), self._price_chart_frame)
            no_data.setAlignment(Qt.AlignCenter)
            self._price_chart_layout.addWidget(no_data)
            return

        times = [datetime.fromisoformat(e.timestamp) for e in history.entries]
        prices = [e.price_per_gram for e in history.entries]

        # Linear trend prediction (least squares over ordinal days)
        prediction_text = ''
        forecast_x: List[datetime] = []
        forecast_y: List[float] = []
        if len(prices) >= 2:
            x = [t.toordinal() for t in times]
            if HAS_NUMPY:
                slope, intercept = np.polyfit(x, prices, 1)
            else:
                # Simple two-point slope fallback
                slope = ((prices[-1] - prices[0]) / (x[-1] - x[0])
                         if x[-1] != x[0] else 0.0)
                intercept = prices[0] - slope * x[0]
            horizon = times[-1].toordinal() + 30
            forecast_x = [times[0], datetime.fromordinal(horizon)]
            forecast_y = [slope * x[0] + intercept, slope * horizon + intercept]
            pred_30 = slope * horizon + intercept
            pct = ((pred_30 - prices[-1]) / prices[-1] * 100
                   if prices[-1] else 0.0)
            prediction_text = tr('dash_prediction', price=f"{pred_30:.4f}",
                                 pct=f"{pct:+.1f}")

        trend, pct_change = history.get_price_trend(days=30)
        self._price_info.setText(
            f"{tr('dash_trend')}: {trend.value} ({pct_change:+.1f}%)  "
            f"{prediction_text}")

        if not HAS_MPL:
            hint = QLabel(tr('dash_no_matplotlib'), self._price_chart_frame)
            hint.setAlignment(Qt.AlignCenter)
            self._price_chart_layout.addWidget(hint)
            return

        fig = Figure(figsize=(8.5, 4.4), dpi=100)
        ax = fig.add_subplot(111)
        ax.plot(times, prices, marker='o', color='#1e88e5',
                label=tr('dash_price_history'))
        if forecast_x:
            ax.plot(forecast_x, forecast_y, linestyle='--', color='#e53935',
                    label=tr('dash_forecast'))
        ax.set_ylabel(tr('dash_price_per_gram'))
        ax.legend()
        fig.autofmt_xdate()
        fig.tight_layout()
        canvas = FigureCanvasQTAgg(fig)
        canvas.draw()
        self._price_chart_layout.addWidget(canvas)

    # ------------------------------------------------------------------
    # Cost estimator tab
    # ------------------------------------------------------------------
    def _build_estimator_tab(self, parent: QWidget) -> None:
        """Create the cost-per-print estimator."""
        tab_layout = QVBoxLayout(parent)

        form = QFormLayout()
        self.est_combo = QComboBox(parent)
        self.est_combo.setMinimumWidth(300)
        self.est_combo.currentTextChanged.connect(
            lambda _text: self._update_estimate())
        form.addRow(tr('dash_filament'), self.est_combo)

        self.est_grams_edit = QLineEdit('100', parent)
        self.est_grams_edit.setMaximumWidth(120)
        self.est_grams_edit.textChanged.connect(
            lambda _text: self._update_estimate())
        form.addRow(tr('dash_grams_used'), self.est_grams_edit)
        tab_layout.addLayout(form)

        self.est_result_label = QLabel('', parent)
        font = self.est_result_label.font()
        font.setPointSize(11)
        font.setBold(True)
        self.est_result_label.setFont(font)
        tab_layout.addWidget(self.est_result_label)

        tab_layout.addWidget(QPushButton(
            tr('dash_record_usage'), parent, clicked=self._record_usage))

        # Recent usage entries
        self.usage_list = QPlainTextEdit(parent)
        self.usage_list.setReadOnly(True)
        self.usage_list.setMaximumBlockCount(0)
        tab_layout.addWidget(self.usage_list, 1)

    def _estimate_cost_per_gram(self, filename: str) -> float:
        """Return the best known cost per gram for a filament."""
        meta = self.data_manager.get_filament_metadata(filename) or {}
        cost_per_kg = _to_float(meta.get('cost_per_kg'))
        if cost_per_kg > 0:
            return cost_per_kg / 1000.0
        history = self.price_tracker.get_price_history(filename)
        if history:
            latest = history.get_latest_price()
            if latest:
                return latest.price_per_gram
        return 0.0

    def _update_estimate(self) -> None:
        """Recompute the estimated cost for the selected filament/grams."""
        filename = self.est_combo.currentText()
        grams = _to_float(self.est_grams_edit.text(), -1)
        if not filename or grams < 0:
            self.est_result_label.setText('')
            return
        cost_per_gram = self._estimate_cost_per_gram(filename)
        if cost_per_gram <= 0:
            self.est_result_label.setText(tr('dash_no_cost_data'))
            return
        total = cost_per_gram * grams
        self.est_result_label.setText(
            tr('dash_estimated_cost', grams=f"{grams:.1f}",
               cost=f"{total:.2f}", per_gram=f"{cost_per_gram:.4f}"))

    def _record_usage(self) -> None:
        """Record a print's filament usage and update the spool's stock."""
        filename = self.est_combo.currentText()
        grams = _to_float(self.est_grams_edit.text(), -1)
        if not filename or grams <= 0:
            QMessageBox.warning(self, tr('error_title'),
                                tr('dash_invalid_usage'))
            return
        meta = self.data_manager.get_filament_metadata(filename) or {}
        used = _to_float(meta.get('used_quantity')) + grams
        updated, errors = self.data_manager.batch_update(
            [filename], {'used_quantity': used})
        if not updated:
            QMessageBox.critical(self, tr('error_title'),
                                 tr('dash_usage_failed'))
            return
        cost_per_gram = self._estimate_cost_per_gram(filename)
        try:
            self.cost_analyzer.record_usage(
                project_id='manual', filament_id=filename,
                filament_type=meta.get('material', '?'),
                grams_used=grams, cost_per_gram=cost_per_gram)
        except Exception as e:
            logger.error(f"Failed to record usage: {e}")
        self.controller.update_view()
        self.refresh()
        self.est_result_label.setText(
            tr('dash_usage_recorded', grams=f"{grams:.1f}"))

    def _refresh_usage_list(self) -> None:
        """Fill the recent usage list from the cost analyzer data."""
        entries = self.cost_analyzer._load_entries()[-30:]
        lines = []
        for e in reversed(entries):
            ts = e.get('timestamp', '')[:16].replace('T', ' ')
            lines.append(f"{ts}  {e.get('filament_id', '')}  "
                         f"{e.get('grams_used', 0):.1f} g  "
                         f"€{e.get('total_cost', 0):.2f}")
        self.usage_list.setPlainText("\n".join(lines) or tr('dash_no_usage'))

    # ------------------------------------------------------------------
    # Low stock tab
    # ------------------------------------------------------------------
    def _build_stock_tab(self, parent: QWidget) -> None:
        """Create the low-stock list."""
        tab_layout = QVBoxLayout(parent)
        self.stock_table = QTableWidget(0, 5, parent)
        self.stock_table.setHorizontalHeaderLabels([
            tr('dash_filament'), tr('col_material'), tr('col_remaining'),
            tr('col_initial_qty'), tr('dash_pct')])
        self.stock_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.stock_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.stock_table.verticalHeader().setVisible(False)
        self.stock_table.horizontalHeader().setStretchLastSection(True)
        tab_layout.addWidget(self.stock_table)

    # ------------------------------------------------------------------
    # Refresh
    # ------------------------------------------------------------------
    def refresh(self) -> None:
        """Recompute all dashboard statistics and refresh widgets."""
        filaments = self.data_manager.get_all_filaments()
        threshold = getattr(self.controller, 'low_stock_threshold', 20.0)
        low_stock = self.data_manager.get_low_stock(threshold)

        total_remaining = sum(_to_float(m.get('remaining_quantity'))
                              for m in filaments.values())
        total_value = sum(_to_float(m.get('remaining_quantity')) *
                          _to_float(m.get('cost_per_kg')) / 1000.0
                          for m in filaments.values())

        self._stat_labels['dash_total_spools'].setText(str(len(filaments)))
        self._stat_labels['dash_total_remaining'].setText(
            f"{total_remaining:,.0f} g")
        self._stat_labels['dash_inventory_value'].setText(
            f"€{total_value:,.2f}")
        self._stat_labels['dash_low_stock'].setText(str(len(low_stock)))

        self._draw_overview_charts(filaments)

        # Price filament choices: tracked histories + inventory
        tracked = set(self.price_tracker.get_all_histories().keys())
        choices = sorted(tracked | set(filaments.keys()))
        current_choice = self.price_combo.currentText()
        self.price_combo.clear()
        self.price_combo.addItems(choices)
        if current_choice in choices:
            self.price_combo.setCurrentText(current_choice)
        self.est_combo.clear()
        self.est_combo.addItems(sorted(filaments.keys()))

        self._draw_price_chart()
        self._update_estimate()
        self._refresh_usage_list()

        # Low stock list
        self.stock_table.setRowCount(0)
        rows = sorted(
            low_stock.items(),
            key=lambda kv: _to_float(kv[1].get('remaining_quantity')) /
            max(_to_float(kv[1].get('initial_quantity')), 1.0))
        self.stock_table.setRowCount(len(rows))
        for row, (filename, meta) in enumerate(rows):
            initial = _to_float(meta.get('initial_quantity'))
            remaining = _to_float(meta.get('remaining_quantity'))
            pct = remaining / initial * 100 if initial else 0.0
            for col, text in enumerate((
                    filename, meta.get('material', ''),
                    f"{remaining:.0f} g", f"{initial:.0f} g", f"{pct:.0f}%")):
                self.stock_table.setItem(row, col, QTableWidgetItem(text))


def show_dashboard(parent, controller) -> DashboardDialog:
    """Open the dashboard dialog."""
    return DashboardDialog(parent, controller)
