"""
Price Tracker Dialog (PySide6)

This module provides a dialog for tracking filament prices over time.
"""
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QRadioButton,
    QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)


class PriceTrackerDialog(QDialog):
    """
    A dialog for tracking filament prices over time.

    This dialog provides functionality for:
    - Viewing price history for filaments
    - Adding new price entries
    - Analyzing price trends
    - Setting price alerts
    """

    def __init__(self, parent, filament_data: Optional[Dict] = None):
        """
        Initialize the PriceTrackerDialog.

        Args:
            parent: The parent widget
            filament_data: Optional dictionary containing filament data
        """
        super().__init__(parent)
        self.parent = parent
        self.filament_data = filament_data or {}
        self.price_history = self._load_price_history()

        self.setWindowTitle("Filament Price Tracker")
        self.setModal(True)
        self.resize(800, 600)

        self._create_widgets()
        self._update_display()
        self.exec()

    def _create_widgets(self):
        """Create and arrange the dialog widgets."""
        layout = QVBoxLayout(self)

        self.notebook = QTabWidget(self)
        layout.addWidget(self.notebook, 1)

        # Price History Tab
        self.history_tab = QWidget(self.notebook)
        self.notebook.addTab(self.history_tab, "Price History")
        self._create_history_tab()

        # Add Price Tab
        self.add_tab = QWidget(self.notebook)
        self.notebook.addTab(self.add_tab, "Add Price")
        self._create_add_tab()

        # Analysis Tab
        self.analysis_tab = QWidget(self.notebook)
        self.notebook.addTab(self.analysis_tab, "Price Analysis")
        self._create_analysis_tab()

        # Close button (bottom right, red with white text)
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        close_btn = QPushButton("Close", self, clicked=self.accept)
        close_btn.setObjectName('redButton')
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

    def _create_history_tab(self):
        """Create the price history tab."""
        layout = QVBoxLayout(self.history_tab)

        self.history_table = QTableWidget(0, 5, self.history_tab)
        self.history_table.setHorizontalHeaderLabels(
            ["Date", "Price", "Currency", "Vendor", "Notes"])
        self.history_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.history_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.history_table.verticalHeader().setVisible(False)
        self.history_table.setColumnWidth(0, 120)
        self.history_table.setColumnWidth(1, 80)
        self.history_table.setColumnWidth(2, 80)
        self.history_table.setColumnWidth(3, 150)
        self.history_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.history_table)

    def _create_add_tab(self):
        """Create the add price tab."""
        layout = QVBoxLayout(self.add_tab)
        form = QFormLayout()

        self.entry_vars = {}
        for label, field in (("Price:", "price"), ("Currency:", "currency"),
                             ("Vendor:", "vendor")):
            entry = QLineEdit(self.add_tab)
            form.addRow(label, entry)
            self.entry_vars[field] = entry

        self.entry_vars["currency"].setText("EUR")

        self.notes_edit = QPlainTextEdit(self.add_tab)
        self.notes_edit.setMaximumHeight(80)
        form.addRow("Notes:", self.notes_edit)
        layout.addLayout(form)

        layout.addWidget(QPushButton(
            "Add Price Entry", self.add_tab, clicked=self._add_price_entry))
        layout.addStretch(1)

    def _create_analysis_tab(self):
        """Create the price analysis tab with visualization and statistics."""
        layout = QVBoxLayout(self.analysis_tab)

        # Analysis controls frame
        controls_group = QGroupBox("Analysis Options", self.analysis_tab)
        controls = QGridLayout(controls_group)

        # Time range selection
        controls.addWidget(QLabel("Time Range:"), 0, 0)
        self.time_range = "6m"
        self._range_buttons = {}
        time_ranges = [("1 Month", "1m"), ("3 Months", "3m"),
                       ("6 Months", "6m"), ("1 Year", "1y"),
                       ("All Time", "all")]
        for i, (text, value) in enumerate(time_ranges):
            rb = QRadioButton(text, controls_group)
            rb.setChecked(value == self.time_range)
            rb.toggled.connect(
                lambda checked, v=value: self._set_range(v, checked))
            controls.addWidget(rb, 0, i + 1)
            self._range_buttons[value] = rb

        # Analysis type selection
        controls.addWidget(QLabel("View:"), 1, 0)
        self.analysis_type = "trend"
        analysis_types = [("Price Trend", "trend"),
                          ("Price Distribution", "distribution"),
                          ("Vendor Comparison", "vendor")]
        for i, (text, value) in enumerate(analysis_types):
            rb = QRadioButton(text, controls_group)
            rb.setChecked(value == self.analysis_type)
            rb.toggled.connect(
                lambda checked, v=value: self._set_analysis(v, checked))
            controls.addWidget(rb, 1, i + 1)
        layout.addWidget(controls_group)

        # Canvas for matplotlib figure
        self.analysis_canvas_frame = QWidget(self.analysis_tab)
        self._canvas_layout = QVBoxLayout(self.analysis_canvas_frame)
        self._canvas_layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.analysis_canvas_frame, 1)

        # Statistics frame
        stats_group = QGroupBox("Price Statistics", self.analysis_tab)
        stats_layout = QHBoxLayout(stats_group)
        self.stats_labels = {}
        for key, default in (('min', "Min: N/A"), ('max', "Max: N/A"),
                             ('avg', "Average: N/A"),
                             ('last', "Last Price: N/A"),
                             ('trend', "30-Day Trend: N/A")):
            label = QLabel(default, stats_group)
            font = label.font()
            font.setBold(True)
            label.setFont(font)
            stats_layout.addWidget(label)
            self.stats_labels[key] = label
        layout.addWidget(stats_group)

        # Initialize matplotlib figure
        self._init_plot()
        self._update_analysis()

    def _set_range(self, value: str, checked: bool) -> None:
        """Handle time-range radio button changes."""
        if checked:
            self.time_range = value
            self._update_analysis()

    def _set_analysis(self, value: str, checked: bool) -> None:
        """Handle analysis-type radio button changes."""
        if checked:
            self.analysis_type = value
            self._update_analysis()

    def _init_plot(self):
        """Initialize the matplotlib plot."""
        try:
            from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
            from matplotlib.figure import Figure

            self.fig = Figure(figsize=(8, 4), dpi=100)
            self.ax = self.fig.add_subplot(111)
            self.canvas = FigureCanvasQTAgg(self.fig)
            self._canvas_layout.addWidget(self.canvas)

            self.ax.set_title("Price Trend")
            self.ax.set_xlabel("Date")
            self.ax.set_ylabel("Price")
            self.ax.grid(True)

        except ImportError:
            error_label = QLabel(
                "Matplotlib is required for price analysis.\n"
                "Please install it with: pip install matplotlib",
                self.analysis_canvas_frame)
            error_label.setAlignment(Qt.AlignCenter)
            error_label.setStyleSheet("color: red;")
            self._canvas_layout.addWidget(error_label)

    def _update_analysis(self):
        """Update the analysis based on current selections."""
        if not hasattr(self, 'fig') or not hasattr(self, 'ax'):
            return

        self.ax.clear()

        prices = self._get_filtered_prices()

        if not prices:
            self.ax.text(0.5, 0.5, 'No price data available',
                         horizontalalignment='center',
                         verticalalignment='center',
                         transform=self.ax.transAxes)
            self.canvas.draw()
            return

        self._update_statistics(prices)

        if self.analysis_type == "trend":
            self._plot_price_trend(prices)
        elif self.analysis_type == "distribution":
            self._plot_price_distribution(prices)
        elif self.analysis_type == "vendor":
            self._plot_vendor_comparison(prices)

        self.fig.tight_layout()
        self.canvas.draw()

    def _get_filtered_prices(self):
        """Get price history filtered by selected time range."""
        if not self.price_history:
            return []

        filament_id = self._get_filament_id()
        if filament_id not in self.price_history:
            return []

        prices = self.price_history[filament_id]

        if self.time_range == "all":
            return prices

        now = datetime.now()
        days = {"1m": 30, "3m": 90, "6m": 180, "1y": 365}.get(self.time_range)
        if days is None:
            return prices
        cutoff = now - timedelta(days=days)
        return [p for p in prices
                if datetime.strptime(p['date'], '%Y-%m-%d %H:%M') >= cutoff]

    def _update_statistics(self, prices):
        """Update the statistics display."""
        if not prices:
            return

        price_values = [p['price'] for p in prices]
        min_price = min(price_values)
        max_price = max(price_values)
        avg_price = sum(price_values) / len(price_values)
        last_price = prices[-1]['price']
        currency = prices[0].get('currency', '')

        trend = "N/A"
        if len(prices) > 1:
            thirty_days_ago = datetime.now() - timedelta(days=30)
            recent_prices = [
                p for p in prices
                if datetime.strptime(p['date'], '%Y-%m-%d %H:%M')
                >= thirty_days_ago]
            if len(recent_prices) > 1:
                first = recent_prices[0]['price']
                last = recent_prices[-1]['price']
                change = ((last - first) / first) * 100
                trend = f"{'↑' if change >= 0 else '↓'} {abs(change):.1f}%"

        self.stats_labels['min'].setText(f"Min: {min_price:.2f} {currency}")
        self.stats_labels['max'].setText(f"Max: {max_price:.2f} {currency}")
        self.stats_labels['avg'].setText(f"Avg: {avg_price:.2f} {currency}")
        self.stats_labels['last'].setText(f"Last: {last_price:.2f} {currency}")
        self.stats_labels['trend'].setText(f"30-Day Trend: {trend}")

    def _plot_price_trend(self, prices):
        """Plot price trend over time."""
        dates = [datetime.strptime(p['date'], '%Y-%m-%d %H:%M') for p in prices]
        price_values = [p['price'] for p in prices]

        self.ax.plot(dates, price_values, 'b-', marker='o', markersize=4,
                     linewidth=2)
        self.ax.set_title("Price Trend Over Time")
        self.ax.set_xlabel("Date")
        self.ax.set_ylabel(f"Price ({prices[0].get('currency', '')})")
        self.ax.grid(True)
        self.fig.autofmt_xdate()

    def _plot_price_distribution(self, prices):
        """Plot price distribution histogram."""
        price_values = [p['price'] for p in prices]

        self.ax.hist(price_values, bins=10, alpha=0.7, color='skyblue',
                     edgecolor='black')
        self.ax.set_title("Price Distribution")
        self.ax.set_xlabel(f"Price ({prices[0].get('currency', '')})")
        self.ax.set_ylabel("Frequency")
        self.ax.grid(True)

    def _plot_vendor_comparison(self, prices):
        """Plot price comparison by vendor."""
        from collections import defaultdict

        vendor_prices = defaultdict(list)
        for p in prices:
            vendor_prices[p.get('vendor', 'Unknown')].append(p['price'])
        if not vendor_prices:
            return

        vendors, avg_prices = [], []
        for vendor, vendor_data in vendor_prices.items():
            vendors.append(vendor)
            avg_prices.append(sum(vendor_data) / len(vendor_data))

        sorted_data = sorted(zip(avg_prices, vendors))
        avg_prices, vendors = zip(*sorted_data)

        y_pos = range(len(vendors))
        self.ax.barh(y_pos, avg_prices, color='skyblue', alpha=0.7)
        self.ax.set_yticks(y_pos)
        self.ax.set_yticklabels(vendors)
        self.ax.set_title("Average Price by Vendor")
        currency = (prices[0].get('currency', '') if prices else '')
        self.ax.set_xlabel(f"Average Price ({currency})")
        self.ax.grid(True, axis='x')

    def _add_price_entry(self):
        """Add a new price entry to the history."""
        try:
            entry = {
                "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "price": float(self.entry_vars["price"].text()),
                "currency": self.entry_vars["currency"].text().strip(),
                "vendor": self.entry_vars["vendor"].text().strip(),
                "notes": self.notes_edit.toPlainText().strip(),
            }

            filament_id = self._get_filament_id()
            self.price_history.setdefault(filament_id, []).append(entry)
            self._save_price_history()
            self._update_display()
            self.notes_edit.clear()
            self.notebook.setCurrentIndex(0)

        except ValueError as e:
            QMessageBox.critical(self, "Error", f"Invalid price: {str(e)}")

    def _update_display(self):
        """Update the price history display."""
        self.history_table.setRowCount(0)

        filament_id = self._get_filament_id()
        entries = self.price_history.get(filament_id, [])
        self.history_table.setRowCount(len(entries))
        for row, entry in enumerate(entries):
            for col, text in enumerate((
                    entry.get("date", ""),
                    f"{entry.get('price', 0):.2f}",
                    entry.get("currency", ""),
                    entry.get("vendor", ""),
                    entry.get("notes", ""))):
                self.history_table.setItem(row, col, QTableWidgetItem(text))

    def _get_filament_id(self) -> str:
        """Get a unique ID for the current filament."""
        if not self.filament_data:
            return "default"

        return (f"{self.filament_data.get('brand', '')}_"
                f"{self.filament_data.get('material', '')}_"
                f"{self.filament_data.get('color', '')}")

    def _load_price_history(self) -> Dict:
        """Load price history from file."""
        history_file = self._get_history_file()
        if not history_file.exists():
            return {}

        try:
            with open(history_file, 'r') as f:
                return json.load(f)
        except Exception as e:
            QMessageBox.warning(
                self, "Warning",
                f"Could not load price history: {str(e)}")
            return {}

    def _save_price_history(self):
        """Save price history to file."""
        history_file = self._get_history_file()
        try:
            with open(history_file, 'w') as f:
                json.dump(self.price_history, f, indent=2)
        except Exception as e:
            QMessageBox.critical(
                self, "Error",
                f"Could not save price history: {str(e)}")

    def _get_history_file(self) -> Path:
        """Get the path to the price history file."""
        data_dir = Path.home() / ".3d_filament_manager"
        data_dir.mkdir(exist_ok=True)
        return data_dir / "price_history.json"
