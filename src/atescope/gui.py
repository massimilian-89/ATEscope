from __future__ import annotations
import sys
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
import numpy as np
import pandas as pd
import pyqtgraph as pg
import plotly.express as px
import plotly.graph_objects as go
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, QUrl
from PySide6.QtGui import QAction, QColor, QPalette
from PySide6.QtWidgets import (
    QApplication, QAbstractItemView, QCheckBox, QComboBox, QFileDialog,
    QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMainWindow, QMessageBox, QPushButton, QSpinBox,
    QSplitter, QStatusBar, QTableView, QTabWidget, QToolBar, QVBoxLayout,
    QWidget
)
from PySide6.QtWebEngineWidgets import QWebEngineView

APP_NAME = "ATEscope"
DEVELOPER = "Developed by Moh Nikaeen"
FAIL_BG = QColor("#F4B8B8")
MARGINAL_BG = QColor("#FFE08A")
PASS_BG = QColor("#BFE3B8")
UNKNOWN_BG = QColor("#E2E6EA")


def classify_results(df: pd.DataFrame, marginal_percent: float) -> pd.Series:
    required = {"res", "LLim", "ULim"}
    if not required.issubset(df.columns):
        return pd.Series("UNKNOWN", index=df.index, dtype="object")
    result = pd.to_numeric(df["res"], errors="coerce")
    low = pd.to_numeric(df["LLim"], errors="coerce")
    high = pd.to_numeric(df["ULim"], errors="coerce")
    lower = pd.concat([low, high], axis=1).min(axis=1, skipna=False)
    upper = pd.concat([low, high], axis=1).max(axis=1, skipna=False)
    status = pd.Series("UNKNOWN", index=df.index, dtype="object")
    valid = result.notna() & lower.notna() & upper.notna() & (upper >= lower)
    failed = valid & ((result < lower) | (result > upper))
    status.loc[failed] = "FAIL"
    passed = valid & ~failed
    span = upper - lower
    threshold = span * (marginal_percent / 100.0)
    zero_span = span == 0
    threshold.loc[zero_span] = lower.loc[zero_span].abs().clip(lower=1.0) * marginal_percent / 100.0
    edge_distance = pd.concat([(result - lower).abs(), (upper - result).abs()], axis=1).min(axis=1)
    marginal = passed & (edge_distance <= threshold)
    status.loc[passed] = "PASS"
    status.loc[marginal] = "MARGINAL PASS"
    return status


class DataFrameModel(QAbstractTableModel):
    def __init__(self):
        super().__init__()
        self._df = pd.DataFrame()

    def set_dataframe(self, dataframe):
        self.beginResetModel()
        self._df = dataframe.copy()
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._df)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._df.columns)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        row = self._df.iloc[index.row()]
        column = self._df.columns[index.column()]
        value = row.iloc[index.column()]
        if role == Qt.ItemDataRole.DisplayRole:
            if pd.isna(value):
                return ""
            return f"{value:.7g}" if isinstance(value, (float, np.floating)) else str(value)
        if role == Qt.ItemDataRole.BackgroundRole and "Status" in self._df.columns:
            return {
                "FAIL": FAIL_BG, "MARGINAL PASS": MARGINAL_BG,
                "PASS": PASS_BG, "UNKNOWN": UNKNOWN_BG
            }.get(row["Status"])
        if role == Qt.ItemDataRole.TextAlignmentRole:
            if pd.api.types.is_numeric_dtype(self._df[column]):
                return int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            return int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        return None

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        return str(self._df.columns[section]) if orientation == Qt.Orientation.Horizontal else str(section + 1)

    def sort(self, column, order):
        if self._df.empty:
            return
        self.layoutAboutToBeChanged.emit()
        self._df = self._df.sort_values(
            self._df.columns[column],
            ascending=order == Qt.SortOrder.AscendingOrder,
            kind="stable", na_position="last"
        ).reset_index(drop=True)
        self.layoutChanged.emit()

    def dataframe(self):
        return self._df.copy()


class ATEscopeWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ATEscope – Semiconductor Test Data Analysis")
        self.resize(1500, 900)
        self.df = pd.DataFrame()
        self.model = DataFrameModel()
        self.setAcceptDrops(True)
        self.build_ui()

    def build_ui(self):
        open_action = QAction("Open dataset", self)
        open_action.triggered.connect(self.open_dataset)
        import_stdf_action = QAction("Import STDF", self)
        import_stdf_action.triggered.connect(self.import_stdf_files)
        export_action = QAction("Export filtered data", self)
        export_action.triggered.connect(self.export_data)
        toolbar = QToolBar("Main")
        toolbar.setMovable(False)
        toolbar.addAction(open_action)
        toolbar.addAction(import_stdf_action)
        toolbar.addAction(export_action)
        self.addToolBar(toolbar)

        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(14, 12, 14, 10)
        heading = QHBoxLayout()
        title = QLabel("ATEscope")
        title.setStyleSheet("font-size: 24pt; font-weight: 700; color: #174a73;")
        heading.addWidget(title)
        heading.addWidget(QLabel("Semiconductor Test Data Analysis"))
        heading.addStretch()
        heading.addWidget(QLabel(DEVELOPER))
        root.addLayout(heading)

        self.drop_hint = QLabel(
            "Drop STDF files here, or use Import STDF to select one or more files"
        )
        self.drop_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.drop_hint.setStyleSheet(
            "background:#E7F1F8; color:#174A73; border:1px dashed #7FA9C7; "
            "border-radius:6px; padding:10px; font-weight:600;"
        )
        root.addWidget(self.drop_hint)

        controls = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search across all columns…")
        self.search.textChanged.connect(self.refresh_table)
        self.status_filter = QComboBox()
        self.status_filter.addItems(["All statuses", "FAIL", "MARGINAL PASS", "PASS", "UNKNOWN"])
        self.status_filter.currentTextChanged.connect(self.refresh_table)
        self.guard = QSpinBox()
        self.guard.setRange(0, 49)
        self.guard.setValue(10)
        self.guard.setSuffix("%")
        self.guard.valueChanged.connect(self.reclassify)
        controls.addWidget(QLabel("Search"))
        controls.addWidget(self.search, 3)
        controls.addWidget(QLabel("Status"))
        controls.addWidget(self.status_filter)
        controls.addWidget(QLabel("Marginal band"))
        controls.addWidget(self.guard)

        # Small information/flashlight hint explaining the marginal-band formula.
        marginal_info = QLabel("💡")
        marginal_info.setToolTip(
            "<b>Marginal band calculation</b><br>"
            "G = (USL − LSL) × P / 100<br><br>"
            "G is the guard-band width at each specification boundary.<br>"
            "P is the selected percentage.<br>"
            "A passing result within G of either limit is marked "
            "<b>MARGINAL PASS</b>.<br><br>"
            "This is an ATEscope visualization setting, not a change "
            "to the original test limits."
        )
        marginal_info.setCursor(Qt.CursorShape.WhatsThisCursor)
        marginal_info.setStyleSheet(
            "QLabel { color:#174A73; font-size:15pt; padding:0 5px; }"
        )
        marginal_info.setToolTipDuration(15000)
        controls.addWidget(marginal_info)
        root.addLayout(controls)

        self.tabs = QTabWidget()
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSortingEnabled(True)
        self.table.setSelectionBehavior(QTableView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.tabs.addTab(self.table, "Data Explorer")

        plot_page = QWidget()
        plot_root = QVBoxLayout(plot_page)
        plot_root.setContentsMargins(8, 8, 8, 8)

        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("Plot Builder mode"))
        self.plot_mode = QComboBox()
        self.plot_mode.addItems(["Simple", "Advanced"])
        self.plot_mode.currentTextChanged.connect(self.update_plot_mode)
        mode_row.addWidget(self.plot_mode)
        mode_row.addStretch()
        plot_root.addLayout(mode_row)

        plot_splitter = QSplitter(Qt.Orientation.Horizontal)
        config_panel = QWidget()
        config_layout = QVBoxLayout(config_panel)
        config_layout.setContentsMargins(8, 8, 8, 8)

        self.simple_panel = QWidget()
        simple_layout = QVBoxLayout(self.simple_panel)
        simple_layout.addWidget(QLabel("Chart type"))
        self.simple_chart = QComboBox()
        self.simple_chart.addItems([
            "DUT scatter plot", "Histogram", "Box plot",
            "Wafer map", "Bar chart", "Line plot", "Scatter plot"
        ])
        simple_layout.addWidget(self.simple_chart)
        simple_note = QLabel(
            "Simple mode uses measurement results (res) and automatically "
            "groups selected tests."
        )
        simple_note.setWordWrap(True)
        simple_note.setStyleSheet("color:#526170;")
        simple_layout.addWidget(simple_note)
        config_layout.addWidget(self.simple_panel)

        self.advanced_panel = QWidget()
        advanced_form = QFormLayout(self.advanced_panel)
        self.advanced_chart = QComboBox()
        self.advanced_chart.addItems([
            "DUT scatter plot", "Histogram", "Box plot", "Wafer map",
            "Scatter plot", "Line plot", "Bar chart", "Heatmap"
        ])
        self.x_column = QComboBox()
        self.y_column = QComboBox()
        self.group_column = QComboBox()
        self.aggregation = QComboBox()
        self.aggregation.addItems(["Mean", "Median", "Minimum", "Maximum", "Count"])
        advanced_form.addRow("Chart type", self.advanced_chart)
        advanced_form.addRow("X-axis", self.x_column)
        advanced_form.addRow("Y-axis / value", self.y_column)
        advanced_form.addRow("Group / color", self.group_column)
        advanced_form.addRow("Aggregation", self.aggregation)
        advanced_note = QLabel(
            "Advanced mode lets you choose the axes, grouping and aggregation. "
            "For a heatmap, X-axis is the row grouping and Test_Name defines columns."
        )
        advanced_note.setWordWrap(True)
        advanced_note.setStyleSheet("color:#526170;")
        advanced_form.addRow(advanced_note)
        config_layout.addWidget(self.advanced_panel)
        config_layout.addStretch()

        self.wafer_map_color = QComboBox()
        self.wafer_map_color.addItems(["Measurement result", "Pass/fail status"])
        config_layout.addWidget(QLabel("Wafer map color"))
        config_layout.addWidget(self.wafer_map_color)

        self.show_limits = QCheckBox("Show specification limits")
        self.show_limits.setChecked(True)
        self.show_marginal = QCheckBox("Show marginal bands")
        self.show_marginal.setChecked(True)
        config_layout.addWidget(self.show_limits)
        config_layout.addWidget(self.show_marginal)

        self.plot_button = QPushButton("Generate plot")
        self.plot_button.setToolTip(
            "Create a new plot tab without replacing plots already generated."
        )
        self.plot_button.clicked.connect(self.build_plot)
        config_layout.addWidget(self.plot_button)

        self.clear_plots_button = QPushButton("Clear all plots")
        self.clear_plots_button.setToolTip("Close all generated plot tabs.")
        self.clear_plots_button.clicked.connect(self.clear_plot_tabs)
        config_layout.addWidget(self.clear_plots_button)

        self.plot_tabs = QTabWidget()
        self.plot_tabs.setTabsClosable(True)
        self.plot_tabs.tabCloseRequested.connect(self.close_plot_tab)
        self.plot_tabs.setDocumentMode(True)
        self._plot_html_paths = []
        self.plot_placeholder = QLabel(
            "ATEscope Plot Builder\\n\\nConfigure a chart and click Generate plot. "
            "Each generated chart will open in its own tab."
        )
        self.plot_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.plot_placeholder.setStyleSheet(
            "color:#526170; font-size:14pt; padding:30px;"
        )
        self.plot_tabs.addTab(self.plot_placeholder, "Plot workspace")

        # Right-side Test_Name selector: engineers can choose exactly which
        # tests are included, independently of the chart configuration.
        test_panel = QWidget()
        test_layout = QVBoxLayout(test_panel)
        test_layout.setContentsMargins(8, 8, 8, 8)
        test_layout.addWidget(QLabel("Test_Name selection"))
        self.test_search = QLineEdit()
        self.test_search.setPlaceholderText("Find a test name…")
        self.test_search.textChanged.connect(self.filter_test_list)
        test_layout.addWidget(self.test_search)

        test_buttons = QHBoxLayout()
        self.select_all_tests_button = QPushButton("Select all")
        self.select_none_tests_button = QPushButton("Clear")
        self.select_all_tests_button.clicked.connect(
            lambda: self.set_all_test_checks(True)
        )
        self.select_none_tests_button.clicked.connect(
            lambda: self.set_all_test_checks(False)
        )
        test_buttons.addWidget(self.select_all_tests_button)
        test_buttons.addWidget(self.select_none_tests_button)
        test_layout.addLayout(test_buttons)

        self.test_selector = QListWidget()
        self.test_selector.setMinimumWidth(230)
        self.test_selector.setToolTip(
            "Check the Test_Name values you want to include in the plot."
        )
        test_layout.addWidget(self.test_selector, 1)
        self.test_selection_count = QLabel("0 tests selected")
        self.test_selection_count.setStyleSheet("color:#526170;")
        test_layout.addWidget(self.test_selection_count)

        plot_splitter.addWidget(config_panel)
        plot_splitter.addWidget(self.plot_tabs)
        plot_splitter.addWidget(test_panel)
        plot_splitter.setStretchFactor(0, 0)
        plot_splitter.setStretchFactor(1, 1)
        plot_splitter.setStretchFactor(2, 0)
        plot_splitter.setSizes([280, 900, 270])
        plot_root.addWidget(plot_splitter)
        self.tabs.addTab(plot_page, "Visualization")
        root.addWidget(self.tabs, 1)

        legend = QHBoxLayout()
        for text, color in [
            ("FAIL", FAIL_BG), ("MARGINAL PASS", MARGINAL_BG),
            ("PASS", PASS_BG), ("UNKNOWN", UNKNOWN_BG)
        ]:
            chip = QLabel(f"  {text}  ")
            chip.setStyleSheet(f"background:{color.name()}; border:1px solid #bbb; border-radius:4px; padding:4px;")
            legend.addWidget(chip)
        legend.addStretch()
        root.addLayout(legend)

        self.setCentralWidget(central)
        self.update_plot_mode("Simple")
        self.setStatusBar(QStatusBar())
        # Explicit colors avoid inheriting white text from a dark Windows palette.
        self.setStyleSheet("""
            QMainWindow, QWidget {
                background-color: #F3F6F9;
                color: #202B36;
                font-family: "Segoe UI";
                font-size: 10pt;
            }

            QToolBar {
                background-color: #E7EDF3;
                color: #202B36;
                border: 0;
                spacing: 8px;
                padding: 7px;
            }
            QToolButton {
                background-color: #FFFFFF;
                color: #173F5F;
                border: 1px solid #C5D0DA;
                border-radius: 5px;
                padding: 6px 10px;
                font-weight: 600;
            }
            QToolButton:hover { background-color: #DCEAF5; }

            QLabel { color: #202B36; background: transparent; }
            QLineEdit, QComboBox, QSpinBox {
                background-color: #FFFFFF;
                color: #202B36;
                border: 1px solid #AEBBC7;
                border-radius: 5px;
                padding: 7px;
                selection-background-color: #B9D8F0;
                selection-color: #17212B;
            }
            QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
                border: 1px solid #2878A8;
            }
            QComboBox QAbstractItemView {
                background-color: #FFFFFF;
                color: #202B36;
                selection-background-color: #D8EAF7;
                selection-color: #17212B;
                border: 1px solid #AEBBC7;
            }

            QPushButton {
                background-color: #174A73;
                color: #FFFFFF;
                border: 1px solid #123B5D;
                border-radius: 5px;
                padding: 8px 13px;
                font-weight: 600;
            }
            QPushButton:hover { background-color: #22618F; }
            QPushButton:pressed { background-color: #103653; }

            QTabWidget::pane {
                background-color: #FFFFFF;
                border: 1px solid #C8D1DA;
                border-radius: 3px;
            }
            QTabBar::tab {
                background-color: #E3EAF0;
                color: #344454;
                border: 1px solid #C8D1DA;
                padding: 9px 16px;
                margin-right: 2px;
            }
            QTabBar::tab:selected {
                background-color: #FFFFFF;
                color: #174A73;
                font-weight: 700;
                border-bottom-color: #FFFFFF;
            }
            QTabBar::tab:hover { background-color: #D5E4F0; }

            QTableView {
                background-color: #FFFFFF;
                alternate-background-color: #F7F9FB;
                color: #202B36;
                gridline-color: #D9E0E6;
                selection-background-color: #C8E1F4;
                selection-color: #17212B;
                border: 1px solid #C8D1DA;
            }
            QTableView::item { padding: 3px; }
            QTableView::item:selected {
                background-color: #C8E1F4;
                color: #17212B;
            }
            QHeaderView::section {
                background-color: #E5ECF2;
                color: #263746;
                padding: 7px;
                border: 1px solid #CBD5DE;
                font-weight: 700;
            }
            QStatusBar {
                background-color: #E7EDF3;
                color: #344454;
                border-top: 1px solid #CBD5DE;
            }
            QStatusBar QLabel { color: #344454; }
            QToolTip {
                background-color: #FFFFFF;
                color: #202B36;
                border: 1px solid #AEBBC7;
            }
        """)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            local_files = [
                url.toLocalFile() for url in event.mimeData().urls()
                if url.isLocalFile()
            ]
            if any(Path(p).suffix.lower() in
                   (".stdf", ".std", ".parquet", ".pq", ".csv")
                   for p in local_files):
                event.acceptProposedAction()
                return
        event.ignore()

    def dropEvent(self, event):
        paths = [
            Path(url.toLocalFile()) for url in event.mimeData().urls()
            if url.isLocalFile()
        ]
        supported = [
            p for p in paths
            if p.suffix.lower() in (".stdf", ".std", ".parquet", ".pq", ".csv")
        ]
        if not supported:
            event.ignore()
            return
        event.acceptProposedAction()
        if all(p.suffix.lower() in (".stdf", ".std") for p in supported):
            self.load_stdf_files(supported)
        elif len(supported) == 1:
            self.load_dataset_path(supported[0])
        else:
            QMessageBox.information(
                self, "Multiple files",
                "For this first import version, drop one dataset at a time, "
                "or use Import STDF for multiple STDF files."
            )

    def open_dataset(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open ATE dataset", str(Path.cwd()),
            "ATE datasets (*.stdf *.std *.parquet *.pq *.csv);;"
            "STDF files (*.stdf *.std);;Parquet (*.parquet *.pq);;"
            "CSV (*.csv);;All files (*)"
        )
        if path:
            self.load_dataset_path(Path(path))

    def import_stdf_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Import STDF files", str(Path.cwd()),
            "STDF files (*.stdf *.std);;All files (*)"
        )
        if paths:
            self.load_stdf_files([Path(p) for p in paths])

    def load_dataset_path(self, source: Path):
        try:
            suffix = source.suffix.lower()
            if suffix in (".stdf", ".std"):
                self.load_stdf_files([source])
                return
            if suffix in (".parquet", ".pq"):
                dataframe = pd.read_parquet(source)
            elif suffix == ".csv":
                dataframe = pd.read_csv(source)
            else:
                raise ValueError(f"Unsupported file type: {suffix}")

            self.df = dataframe
            self.source_parquet_path = source if suffix in (".parquet", ".pq") else None
            self.reclassify()
            self.statusBar().showMessage(
                f"Loaded {source.name}: {len(self.df):,} rows × "
                f"{len(self.df.columns)-1:,} source columns"
            )
        except Exception as exc:
            QMessageBox.critical(self, "Could not open dataset", str(exc))

    def load_stdf_files(self, sources):
        converter = shutil.which("stdfconvert")
        if not converter:
            QMessageBox.critical(
                self, "STDF converter not found",
                "Could not find 'stdfconvert'. Activate the ATEscope virtual "
                "environment and install stdf-tamer with its file-format dependencies."
            )
            return

        converted_frames = []
        converted_paths = []
        failures = []

        for number, source in enumerate(sources, start=1):
            source = Path(source)
            try:
                # A unique output folder prevents accidentally reusing an old
                # Parquet file from an earlier conversion of the same STDF.
                stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                output_dir = (
                    source.parent / "atescope_converted" /
                    f"{source.stem}_{stamp}"
                )
                output_dir.mkdir(parents=True, exist_ok=True)

                self.statusBar().showMessage(
                    f"Converting STDF {number}/{len(sources)}: {source.name}"
                )
                QApplication.processEvents()

                completed = subprocess.run(
                    [converter, str(source), str(output_dir), "parquet"],
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=1800
                )
                if completed.returncode != 0:
                    details = completed.stderr.strip() or completed.stdout.strip()
                    raise RuntimeError(details or "stdfconvert returned an error.")

                parquet_files = sorted(output_dir.glob("*.parquet"))
                if not parquet_files:
                    raise RuntimeError(
                        "Conversion completed but no Parquet output was found. "
                        + completed.stdout.strip()
                    )

                frames_for_file = [pd.read_parquet(p) for p in parquet_files]
                converted_frames.extend(frames_for_file)
                converted_paths.extend(parquet_files)

            except subprocess.TimeoutExpired:
                failures.append(f"{source.name}: conversion timed out after 30 minutes")
            except Exception as exc:
                failures.append(f"{source.name}: {exc}")

        if not converted_frames:
            QMessageBox.critical(
                self, "STDF import failed",
                "No STDF files could be converted.\n\n" + "\n".join(failures)
            )
            return

        self.df = pd.concat(converted_frames, ignore_index=True, sort=False)
        self.source_parquet_path = converted_paths[0] if len(converted_paths) == 1 else None
        self.reclassify()

        message = (
            f"Imported {len(converted_frames):,} Parquet output(s) from "
            f"{len(sources):,} STDF file(s): {len(self.df):,} rows × "
            f"{len(self.df.columns)-1:,} source columns"
        )
        self.statusBar().showMessage(message)

        if failures:
            QMessageBox.warning(
                self, "Some STDF files were not imported",
                message + "\n\nFailures:\n" + "\n".join(failures)
            )
        else:
            QMessageBox.information(self, "STDF import complete", message)

    def reclassify(self, *_):
        if self.df.empty:
            return
        self.df["Status"] = classify_results(self.df, float(self.guard.value()))
        self.populate_plot_controls()
        self.refresh_table()

    def refresh_table(self, *_):
        if self.df.empty:
            return
        view = self.df
        status = self.status_filter.currentText()
        if status != "All statuses":
            view = view[view["Status"] == status]
        query = self.search.text().strip().lower()
        if query:
            mask = view.astype(str).apply(
                lambda col: col.str.lower().str.contains(query, regex=False, na=False)
            ).any(axis=1)
            view = view[mask]
        self.model.set_dataframe(view.reset_index(drop=True))
        self.statusBar().showMessage(f"Showing {len(view):,} of {len(self.df):,} rows")

    def update_plot_mode(self, mode):
        is_simple = mode == "Simple"
        self.simple_panel.setVisible(is_simple)
        self.advanced_panel.setVisible(not is_simple)

    def populate_plot_controls(self):
        if self.df.empty:
            return

        test_names = []
        if "Test_Name" in self.df.columns:
            test_names = sorted(
                self.df["Test_Name"].dropna().astype(str).unique().tolist()
            )
        self.test_selector.clear()
        for name in test_names:
            item = QListWidgetItem()
            checkbox = QCheckBox(name)
            checkbox.setChecked(False)
            checkbox.setStyleSheet(
                "QCheckBox { color:#263746; spacing:7px; padding:3px; }"
                "QCheckBox::indicator { width:15px; height:15px; }"
                "QCheckBox::indicator:unchecked { border:1px solid #718096; "
                "background:#FFFFFF; border-radius:3px; }"
                "QCheckBox::indicator:checked { border:1px solid #174A73; "
                "background:#174A73; border-radius:3px; }"
            )
            checkbox.toggled.connect(self.on_test_selection_changed)
            self.test_selector.addItem(item)
            self.test_selector.setItemWidget(item, checkbox)
            item.setSizeHint(checkbox.sizeHint())
        self.update_test_selection_count()

        columns = [str(c) for c in self.df.columns if c != "Status"]
        numeric = [
            str(c) for c in self.df.select_dtypes(include="number").columns
            if c != "Status"
        ]

        for combo in (self.x_column, self.y_column, self.group_column):
            previous = combo.currentText()
            combo.blockSignals(True)
            combo.clear()
            combo.addItem("(None)")
            combo.addItems(columns)
            if previous in columns:
                combo.setCurrentText(previous)
            combo.blockSignals(False)

        if "Test_Nr" in columns:
            self.x_column.setCurrentText("Test_Nr")
        if "res" in numeric:
            self.y_column.setCurrentText("res")
        if "Test_Name" in columns:
            self.group_column.setCurrentText("Test_Name")

    def _test_checkbox(self, index):
        item = self.test_selector.item(index)
        return self.test_selector.itemWidget(item)

    def _selected_test_names(self):
        return [
            self._test_checkbox(i).text()
            for i in range(self.test_selector.count())
            if self._test_checkbox(i) is not None
            and self._test_checkbox(i).isChecked()
        ]

    def filter_test_list(self, text):
        needle = text.strip().casefold()
        for i in range(self.test_selector.count()):
            checkbox = self._test_checkbox(i)
            item = self.test_selector.item(i)
            item.setHidden(needle not in checkbox.text().casefold())

    def set_all_test_checks(self, checked):
        for i in range(self.test_selector.count()):
            item = self.test_selector.item(i)
            if not item.isHidden():
                checkbox = self._test_checkbox(i)
                checkbox.setChecked(checked)
        self.update_test_selection_count()

    def on_test_selection_changed(self, _checked=False):
        self.update_test_selection_count()

    def update_test_selection_count(self):
        if not hasattr(self, "test_selector"):
            return
        selected = sum(
            self._test_checkbox(i).isChecked()
            for i in range(self.test_selector.count())
        )
        total = self.test_selector.count()
        self.test_selection_count.setText(f"{selected} of {total} tests selected")

    def _plot_source(self, selected_tests):
        data = self.df.copy()
        if "Test_Name" in data.columns:
            if not selected_tests:
                return data.iloc[0:0].copy()
            data = data[data["Test_Name"].astype(str).isin(selected_tests)]
        return data

    def _add_specification_shapes(self, fig, data, chart_kind, y_column):
        if not self.show_limits.isChecked():
            return
        if not {"LLim", "ULim"}.issubset(data.columns):
            return

        low = pd.to_numeric(data["LLim"], errors="coerce").dropna()
        high = pd.to_numeric(data["ULim"], errors="coerce").dropna()
        if low.empty or high.empty:
            return

        # Draw limits only when the plotted records share one unambiguous
        # specification window. Do not mix limits from different tests.
        lsl_values = low.unique()
        usl_values = high.unique()
        if len(lsl_values) != 1 or len(usl_values) != 1:
            return

        lsl = float(lsl_values[0])
        usl = float(usl_values[0])
        lower, upper = min(lsl, usl), max(lsl, usl)

        if chart_kind == "Histogram":
            fig.add_vline(x=lower, line_dash="dash", line_color="#D62728",
                          annotation_text="LSL")
            fig.add_vline(x=upper, line_dash="dash", line_color="#D62728",
                          annotation_text="USL")
            if self.show_marginal.isChecked():
                band = (upper - lower) * self.guard.value() / 100.0
                fig.add_vrect(x0=lower, x1=lower + band,
                              fillcolor="#F5C84C", opacity=0.16, line_width=0)
                fig.add_vrect(x0=upper - band, x1=upper,
                              fillcolor="#F5C84C", opacity=0.16, line_width=0)
        elif y_column == "res" or chart_kind == "DUT scatter plot":
            fig.add_hline(y=lower, line_dash="dash", line_color="#D62728",
                          annotation_text="LSL")
            fig.add_hline(y=upper, line_dash="dash", line_color="#D62728",
                          annotation_text="USL")
            if self.show_marginal.isChecked():
                band = (upper - lower) * self.guard.value() / 100.0
                fig.add_hrect(y0=lower, y1=lower + band,
                              fillcolor="#F5C84C", opacity=0.13, line_width=0)
                fig.add_hrect(y0=upper - band, y1=upper,
                              fillcolor="#F5C84C", opacity=0.13, line_width=0)

    def build_plot(self):
        if self.df.empty:
            QMessageBox.information(self, "No data", "Load a dataset before plotting.")
            return

        selected_tests = self._selected_test_names()
        data = self._plot_source(selected_tests)
        if data.empty:
            QMessageBox.information(self, "No matching data", "No records match the selected tests.")
            return

        mode = self.plot_mode.currentText()
        if mode == "Simple":
            chart_kind = self.simple_chart.currentText()
            if "Test_Name" not in data.columns or "res" not in data.columns:
                QMessageBox.warning(
                    self, "Required columns missing",
                    "Simple mode requires Test_Name and res columns."
                )
                return
            x_col, y_col, group_col = "Test_Name", "res", "Test_Name"
        else:
            chart_kind = self.advanced_chart.currentText()
            x_col = self.x_column.currentText()
            y_col = self.y_column.currentText()
            group_col = self.group_column.currentText()
            if x_col == "(None)":
                x_col = None
            if group_col == "(None)":
                group_col = None
            if chart_kind != "Histogram" and not x_col:
                QMessageBox.warning(self, "Choose an X-axis", "Select an X-axis column.")
                return
            if not y_col or y_col == "(None)":
                QMessageBox.warning(self, "Choose a Y-axis", "Select a Y-axis/value column.")
                return

        try:
            if chart_kind == "Histogram":
                value_col = y_col if mode == "Advanced" else "res"
                values = pd.to_numeric(data[value_col], errors="coerce")
                data = data.assign(_plot_value=values).dropna(subset=["_plot_value"])
                if data.empty:
                    raise ValueError(f"No numeric values available in {value_col}.")
                color = group_col if group_col in data.columns else None
                if "Test_Name" in data.columns and data["Test_Name"].nunique() > 1:
                    fig = px.histogram(
                        data, x="_plot_value", facet_col="Test_Name",
                        facet_col_wrap=2, opacity=0.78, nbins=50,
                        title=f"Individual measurement distributions — {value_col}"
                    )
                else:
                    fig = px.histogram(
                        data, x="_plot_value", color=color, barmode="overlay",
                        opacity=0.72, nbins=50,
                        title=f"Measurement distribution — {value_col}"
                    )
                fig.update_xaxes(title=value_col)
                fig.update_yaxes(title="Count")
                self._add_specification_shapes(fig, data, "Histogram", value_col)

            elif chart_kind == "DUT scatter plot":
                if "res" not in data.columns:
                    raise ValueError("DUT scatter plot requires a 'res' measurement column.")
                # Preserve source row order: the sequence is an analysis index,
                # not a claim about physical wafer coordinates or tester timing.
                data = data.copy().reset_index(drop=True)
                data["_DUT_sequence"] = range(1, len(data) + 1)
                data["_plot_result"] = pd.to_numeric(data["res"], errors="coerce")
                data = data.dropna(subset=["_plot_result"])
                if data.empty:
                    raise ValueError("No numeric measurement results are available.")
                hover_cols = [
                    c for c in ["Test_Name", "part_id", "X_coord", "Y_coord",
                                "site", "head", "START_T", "Status"]
                    if c in data.columns
                ]
                color = "Status" if "Status" in data.columns else None
                fig = px.scatter(
                    data, x="_DUT_sequence", y="_plot_result", color=color,
                    hover_data=hover_cols,
                    title="DUT measurement scatter — source record sequence"
                )
                fig.update_xaxes(title="DUT sequence (source record order)")
                fig.update_yaxes(title="Measurement result (res)")
                self._add_specification_shapes(fig, data, chart_kind, "res")

            elif chart_kind == "Wafer map":
                if len(selected_tests) != 1:
                    raise ValueError(
                        "Select exactly one Test_Name for a wafer map. "
                        "Different tests may have different units and limits."
                    )
                required = {"X_coord", "Y_coord", "res"}
                missing = required.difference(data.columns)
                if missing:
                    raise ValueError(
                        "Wafer map requires X_coord, Y_coord and res. "
                        "Missing: " + ", ".join(sorted(missing))
                    )

                wafer = data.copy()
                wafer["X_coord"] = pd.to_numeric(wafer["X_coord"], errors="coerce")
                wafer["Y_coord"] = pd.to_numeric(wafer["Y_coord"], errors="coerce")
                wafer["res"] = pd.to_numeric(wafer["res"], errors="coerce")
                # STDF commonly uses -32768 as an unavailable coordinate sentinel.
                valid = (
                    wafer["X_coord"].notna()
                    & wafer["Y_coord"].notna()
                    & wafer["res"].notna()
                    & (wafer["X_coord"] != -32768)
                    & (wafer["Y_coord"] != -32768)
                )
                wafer = wafer.loc[valid].copy()
                if wafer.empty:
                    raise ValueError(
                        "No valid wafer coordinates are available for this test. "
                        "The dataset may contain -32768 coordinate placeholders. "
                        "A wafer map requires real X_coord and Y_coord values."
                    )

                hover_cols = [
                    c for c in ["Test_Name", "part_id", "res", "Status",
                                "site", "head"]
                    if c in wafer.columns
                ]
                color_by_status = (
                    self.wafer_map_color.currentText() == "Pass/fail status"
                )
                if color_by_status and "Status" in wafer.columns:
                    wafer["Status"] = wafer["Status"].fillna("UNKNOWN").astype(str)
                    fig = px.scatter(
                        wafer, x="X_coord", y="Y_coord", color="Status",
                        hover_data=hover_cols,
                        title=f"Wafer map — {selected_tests[0]} (status)",
                        labels={"X_coord": "Die X", "Y_coord": "Die Y"}
                    )
                else:
                    fig = px.scatter(
                        wafer, x="X_coord", y="Y_coord", color="res",
                        color_continuous_scale="RdYlGn",
                        hover_data=hover_cols,
                        title=f"Wafer map — {selected_tests[0]} (measurement)",
                        labels={"X_coord": "Die X", "Y_coord": "Die Y",
                                "res": "Measurement result"}
                    )
                fig.update_traces(
                    marker=dict(size=12, symbol="square", line=dict(width=0.5, color="#526170"))
                )
                fig.update_yaxes(scaleanchor="x", scaleratio=1)
                if not color_by_status:
                    fig.update_layout(coloraxis_colorbar_title="res")

            elif chart_kind == "Scatter plot":
                x_num = pd.to_numeric(data[x_col], errors="coerce")
                y_num = pd.to_numeric(data[y_col], errors="coerce")
                data = data.assign(_plot_x=x_num, _plot_y=y_num).dropna(
                    subset=["_plot_x", "_plot_y"]
                )
                color = group_col if group_col in data.columns else None
                fig = px.scatter(
                    data, x="_plot_x", y="_plot_y", color=color,
                    hover_data=[c for c in ["Test_Name", "part_id", "site", "head"]
                                if c in data.columns],
                    title=f"{y_col} vs {x_col}"
                )
                fig.update_xaxes(title=x_col)
                fig.update_yaxes(title=y_col)
                self._add_specification_shapes(fig, data, chart_kind, y_col)

            elif chart_kind == "Line plot":
                data = data.copy()
                if pd.api.types.is_numeric_dtype(data[x_col]):
                    data = data.sort_values(x_col)
                color = group_col if group_col in data.columns else None
                fig = px.line(
                    data, x=x_col, y=y_col, color=color, markers=True,
                    hover_data=[c for c in ["Test_Name", "part_id", "site", "head"]
                                if c in data.columns],
                    title=f"{y_col} across {x_col}"
                )
                self._add_specification_shapes(fig, data, chart_kind, y_col)

            elif chart_kind == "Box plot":
                category = x_col if mode == "Advanced" else "Test_Name"
                color = group_col if group_col in data.columns and group_col != category else None
                if mode == "Simple" and "Test_Name" in data.columns and data["Test_Name"].nunique() > 1:
                    fig = px.box(
                        data, y=y_col, facet_col="Test_Name", facet_col_wrap=2,
                        points="outliers",
                        title=f"Individual distributions of {y_col} by test"
                    )
                else:
                    fig = px.box(
                        data, x=category, y=y_col, color=color, points="outliers",
                        title=f"Distribution of {y_col} by {category}"
                    )
                fig.update_xaxes(tickangle=-35)
                self._add_specification_shapes(fig, data, chart_kind, y_col)

            elif chart_kind == "Bar chart":
                category = x_col if mode == "Advanced" else "Test_Name"
                agg_name = self.aggregation.currentText() if mode == "Advanced" else "Mean"
                agg_map = {
                    "Mean": "mean", "Median": "median",
                    "Minimum": "min", "Maximum": "max", "Count": "count"
                }
                values = pd.to_numeric(data[y_col], errors="coerce")
                data = data.assign(_plot_value=values)
                if agg_map[agg_name] == "count":
                    summary = data.groupby(category, dropna=False)["_plot_value"].count().reset_index(name="_aggregate")
                else:
                    summary = data.groupby(category, dropna=False)["_plot_value"].agg(
                        agg_map[agg_name]
                    ).reset_index(name="_aggregate")
                fig = px.bar(
                    summary, x=category, y="_aggregate",
                    title=f"{agg_name} {y_col} by {category}"
                )
                fig.update_xaxes(tickangle=-35)
                fig.update_yaxes(title=f"{agg_name}({y_col})")

            elif chart_kind == "Heatmap":
                if "Test_Name" not in data.columns:
                    raise ValueError("Heatmap requires a Test_Name column.")
                row_group = x_col or "part_id"
                values = pd.to_numeric(data[y_col], errors="coerce")
                data = data.assign(_plot_value=values)
                pivot = data.pivot_table(
                    index=row_group, columns="Test_Name", values="_plot_value",
                    aggfunc="mean"
                )
                if pivot.empty:
                    raise ValueError("Not enough numeric data to create a heatmap.")
                fig = px.imshow(
                    pivot, aspect="auto", color_continuous_scale="RdYlGn_r",
                    labels={"x": "Test_Name", "y": row_group, "color": f"Mean {y_col}"},
                    title=f"Mean {y_col} heatmap by {row_group} and Test_Name"
                )
            else:
                raise ValueError(f"Unsupported chart type: {chart_kind}")

            fig.update_layout(
                template="plotly_white",
                autosize=True,
                margin=dict(l=55, r=25, t=65, b=90),
                legend_title_text=group_col or "Series",
                font=dict(family="Segoe UI, Arial", color="#263746"),
            )
            html = fig.to_html(
                full_html=True, include_plotlyjs=True,
                config={"responsive": True, "displaylogo": False,
                        "scrollZoom": True, "toImageButtonOptions": {
                            "format": "png", "filename": "atescope_plot"
                        }}
            )
            # Each generated chart gets its own tab. Existing plots remain open
            # while the user changes selections/configuration and creates more.
            html_file = tempfile.NamedTemporaryFile(
                mode="w", suffix=".html", prefix="atescope_plot_",
                encoding="utf-8", delete=False
            )
            with html_file:
                html_file.write(html)
            html_path = Path(html_file.name)
            self._plot_html_paths.append(html_path)

            plot_view = QWebEngineView()
            plot_view.load(QUrl.fromLocalFile(str(html_path)))

            # Remove the empty workspace placeholder when the first chart is made.
            if self.plot_tabs.count() == 1 and self.plot_tabs.widget(0) is self.plot_placeholder:
                self.plot_tabs.removeTab(0)

            plot_title = f"{chart_kind} {self.plot_tabs.count() + 1}"
            self.plot_tabs.addTab(plot_view, plot_title)
            self.plot_tabs.setCurrentWidget(plot_view)
            self.tabs.setCurrentIndex(1)
            self.statusBar().showMessage(
                f"Plot created: {chart_kind} — {len(data):,} records"
            )

        except Exception as exc:
            QMessageBox.critical(self, "Could not create plot", str(exc))

    def close_plot_tab(self, index):
        widget = self.plot_tabs.widget(index)
        if widget is self.plot_placeholder:
            return
        self.plot_tabs.removeTab(index)
        widget.deleteLater()
        if self.plot_tabs.count() == 0:
            self.plot_tabs.addTab(self.plot_placeholder, "Plot workspace")

    def clear_plot_tabs(self):
        for index in reversed(range(self.plot_tabs.count())):
            widget = self.plot_tabs.widget(index)
            if widget is not self.plot_placeholder:
                self.plot_tabs.removeTab(index)
                widget.deleteLater()
        if self.plot_tabs.count() == 0:
            self.plot_tabs.addTab(self.plot_placeholder, "Plot workspace")
        self.statusBar().showMessage("All generated plots were closed.")

    def export_data(self):
        if self.df.empty:
            QMessageBox.information(self, "Nothing to export", "Load a dataset first.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export filtered data", "atescope_export.csv",
            "CSV (*.csv);;Excel (*.xlsx);;Parquet (*.parquet)"
        )
        if not path:
            return
        try:
            data = self.model.dataframe()
            suffix = Path(path).suffix.lower()
            if suffix == ".xlsx":
                data.to_excel(path, index=False)
            elif suffix == ".parquet":
                data.to_parquet(path, index=False)
            else:
                data.to_csv(path if suffix == ".csv" else path + ".csv", index=False)
            self.statusBar().showMessage(f"Exported {len(data):,} rows")
        except Exception as exc:
            QMessageBox.critical(self, "Export failed", str(exc))


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("ATEscope")
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor("#F3F6F9"))
    palette.setColor(QPalette.ColorRole.WindowText, QColor("#202B36"))
    palette.setColor(QPalette.ColorRole.Base, QColor("#FFFFFF"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#F7F9FB"))
    palette.setColor(QPalette.ColorRole.Text, QColor("#202B36"))
    palette.setColor(QPalette.ColorRole.Button, QColor("#E7EDF3"))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor("#202B36"))
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#C8E1F4"))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#17212B"))
    app.setPalette(palette)
    window = ATEscopeWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
