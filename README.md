# ATEscope

**ATE Data Analysis & Engineering Toolkit**

ATEscope is a customizable Python toolkit for semiconductor Automated Test Equipment (ATE) data analysis.

The goal is to provide a common data model and reusable analysis workflows across Advantest V93000/SmarTest, Teradyne J750/IG-XL and other semiconductor test platforms.

ATEscope is designed to support STDF, CSV and Excel data, with capabilities for DUT-level inspection, parametric analysis, yield analysis, visualization, single-wafer inspection and multi-wafer/lot comparison.

---

## Project Status: v0.2 – GUI and STDF Integration Prototype

ATEscope has evolved from its initial Python-based analysis foundation into a desktop application with an interactive data explorer and plotting environment.

### Implemented

**Core data handling**
- CSV and XLSX import into a normalized dataset.
- Part-level and measurement-level data structures.
- Multi-file loading.
- Basic data inspection and manipulation.
- Parametric summaries.
- Yield and bin analysis.
- CLI and Python API.
- Initial automated tests.

**STDF integration – prototype**
- STDF file import through the desktop GUI.
- Drag-and-drop STDF file import.
- Multiple STDF file selection.
- STDF conversion using `stdf-tamer` / `stdfconvert`.
- Parquet-based intermediate data handling.
- Extraction of test records, measurement results, limits and available DUT metadata.
- Initial inspection of real Advantest test data.

**Desktop GUI**
- PySide6-based desktop application.
- Interactive data table.
- Search across dataset columns.
- Filtering by test status.
- Fail, marginal pass, pass and unknown status visualization.
- Red, yellow, green and grey status highlighting.
- Configurable marginal band.
- Filtered-data export.
- Developer attribution.

**Interactive Plot Builder**
- Simple and Advanced plotting modes.
- Searchable Test_Name selection.
- Individual or multiple test selection.
- Multiple independent plot tabs.
- Interactive Plotly charts.
- Histogram.
- DUT measurement scatter plot.
- Box plot.
- Line plot.
- Bar chart.
- Generic scatter plot.
- Heatmap.
- Specification limit visualization.
- Marginal band visualization.
- Initial wafer-map implementation with coordinate validation.
- Wafer-map coloring by measurement result or pass/fail status when status data is available.

---

## Not Yet Production-Qualified

The following capabilities require additional implementation, validation or development:

- Native, fully validated STDF parsing.
- Complete support for V93000/SmarTest and J750/IG-XL STDF variations.
- Robust retest handling and DUT history.
- Multisite interleaving and test-head interpretation.
- Production-qualified wafer maps.
- Package and pin maps.
- Tester site and channel visualization.
- Multi-wafer and multi-lot comparison workflows.
- Advanced statistical analysis and SPC.
- Correlation and failure analysis.
- Production disposition qualification.
- Automated engineering reports.

STDF conversion currently uses an external conversion workflow. It should not yet be considered a fully validated, native ATEscope STDF adapter.

---

## Installation

Recommended environment: Python 3.13 on Windows.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Install the GUI and visualization dependencies if they are not already included in the project dependencies:

```powershell
python -m pip install PySide6 pyqtgraph plotly
```

STDF conversion dependencies:

```powershell
python -m pip install "stdf-tamer[fileformats]"
```

---

## Running ATEscope

### Desktop GUI

```powershell
python .\src\atescope\gui.py
```

The GUI provides dataset import, data exploration, filtering, exporting and interactive visualization.

### Command-line interface

```powershell
atescope inspect examples\wafer_A.csv examples\wafer_B.csv

atescope yield examples\wafer_A.csv examples\wafer_B.csv --by wafer_id

atescope bins examples\wafer_A.csv examples\wafer_B.csv --kind soft

atescope parametric examples\wafer_A.csv examples\wafer_B.csv --test RRAM_READ_CURRENT --by wafer_id

atescope export examples\wafer_A.csv examples\wafer_B.csv --output outputs\comparison.xlsx
```

---

## Data Input and Normalization

### Supported input workflows

| Format | Current status |
|---|---|
| CSV | Implemented |
| XLSX | Implemented |
| STDF | Prototype import and conversion workflow |
| Parquet | Intermediate data handling |

### CSV/XLSX input schema

Long-format input is recommended: one row per test execution, with DUT metadata repeated on each row.

Recognized aliases include:

- `lot_id` / `lot`
- `wafer_id` / `wafer`
- `part_id` / `dut`
- `site`
- `test_num`
- `test_name`
- `result` / `value`
- `passed` / `pass`
- `hard_bin` / `hbin`
- `soft_bin` / `sbin`

---

## Data Model

ATEscope uses two primary logical tables.

**Parts**
- One row per DUT.
- Lot and wafer identification.
- Site and test metadata.
- Pass/fail and bin information.

**Measurements**
- One row per test execution.
- Test number and test name.
- Measured result.
- Lower and upper specification limits.
- Reference to the DUT through `part_key`.

Yield excludes DUTs whose pass/fail status is unknown. The summary reports unknown DUTs separately.

Hard and soft bins remain separate.

---

## STDF Development Strategy

STDF is the interchange format. Tester-specific interpretation belongs in separate adapters and configuration layers.

The initial STDF workflow uses `stdf-tamer` for conversion into Parquet.

Before enabling a production-ready reader, validate:

- Record handling and record ordering.
- Test result scaling and units.
- Validity flags.
- Retests and repeated test executions.
- Multisite interleaving.
- Test-head and site definitions.
- Hard-bin and soft-bin definitions.
- DUT and wafer identification.
- Coordinate interpretation.
- Metadata differences between tester platforms.

Real files from both Advantest V93000/SmarTest and Teradyne J750/IG-XL must be used during validation.

---

## Visualization Strategy

ATEscope's Plot Builder is intended to support engineering analysis rather than only generic data plotting.

Planned visualization categories include:

**Parametric analysis**
- Measurement distributions.
- DUT measurement trends.
- Box plots and statistical comparisons.
- Specification limit and marginal-band analysis.

**Spatial analysis**
- Wafer maps using physical X/Y die coordinates.
- Package and pin maps.
- Tester site and channel maps.

**Production analysis**
- Multi-wafer comparison.
- Lot-to-lot comparison.
- Yield and bin distributions.
- Failure and marginal-pass analysis.

A wafer map requires valid physical die coordinates. Missing or invalid coordinates must not be interpreted as physical locations.

---

## Development and Testing

Run the automated test suite:

```powershell
python -m pytest
```

Development priorities:

1. Strengthen STDF normalization and validation.
2. Improve the Plot Builder and engineering visualization workflows.
3. Implement reliable retest and DUT-level analysis.
4. Add wafer, lot and production comparison.
5. Validate analysis results against known-good tester and DANA outputs.
6. Establish production qualification procedures.

---

## Engineering Disclaimer

ATEscope is an engineering analysis toolkit under active development.

Prototype results must not be used for production disposition without independent validation against known-good tester and DANA outputs.

**Developed by Moh Nikaeen**