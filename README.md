# ATEscope

### ATE Data Analysis & Engineering Toolkit

**Understand your test data. Discover what matters.**

ATEscope is a customizable Python-based framework designed for semiconductor test engineers to analyze, visualize, compare, and report Automatic Test Equipment (ATE) data.

The project aims to provide a unified environment for semiconductor test data analysis, combining reusable analysis functions, flexible data processing, and interactive visualization.

The long-term vision is to create an extensible engineering toolkit that can serve as a flexible alternative to traditional ATE data analysis tools.

---

## Key Features

🚧 **Under Development**

- **Multi-format Data Support**
  - STDF (Standard Test Data Format)
  - CSV
  - Excel (XLSX)

- **Test Data Analysis**
  - Yield and pass/fail analysis
  - Hard bin and soft bin analysis
  - Parametric test analysis
  - Statistical summaries
  - Test result distributions

- **Multi-Wafer & Lot Analysis**
  - Compare multiple wafers
  - Analyze multiple production lots
  - Identify test variations
  - Compare parametric distributions

- **Data Visualization**
  - Histograms
  - Box plots
  - Wafer maps
  - Test result trends
  - Parametric distributions

- **Customization**
  - User-defined analysis functions
  - Reusable analysis modules
  - Configurable workflows
  - Extensible architecture

- **Reporting**
  - Excel exports
  - CSV exports
  - Automated analysis reports

---

## Project Architecture

```text
ATEscope/
│
├── src/
│   └── atescope/
│       ├── io/
│       │   ├── stdf_reader.py
│       │   ├── csv_reader.py
│       │   └── excel_reader.py
│       │
│       ├── core/
│       │   ├── dataset.py
│       │   └── configuration.py
│       │
│       ├── analysis/
│       │   ├── yield_analysis.py
│       │   ├── bin_analysis.py
│       │   ├── parametric.py
│       │   └── statistics.py
│       │
│       ├── visualization/
│       │   ├── histogram.py
│       │   ├── wafermap.py
│       │   └── trends.py
│       │
│       ├── reporting/
│       │   └── excel.py
│       │
│       └── cli.py
│
├── tests/
├── examples/
├── docs/
├── pyproject.toml
└── README.md
```

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/ATEscope.git
cd ATEscope
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it:

**Windows:**

```powershell
.venv\Scripts\Activate.ps1
```

**Linux / macOS:**

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

---

## Usage

ATEscope is intended to support both command-line workflows and direct Python integration.

### Command-line interface

Planned commands:

```bash
atescope inspect wafer_001.stdf

atescope yield wafer_001.stdf

atescope bins wafer_001.stdf

atescope parametric wafer_001.stdf --test 1234
```

### Python API

Example workflow:

```python
from atescope import STDF

# Load test data
data = STDF.load("wafer_001.stdf")

# Inspect file information
print(data.info())

# Retrieve available tests
print(data.tests())

# Calculate yield
print(data.yield_summary())
```

*Note: The interface above describes the intended API and will evolve during development.*

---

## Development Roadmap

| Version | Planned functionality |
|---|---|
| v0.1 | Project foundation and data model |
| v0.2 | CSV and Excel readers |
| v0.3 | STDF reader |
| v0.4 | Yield, bin and parametric analysis |
| v0.5 | Multi-wafer and lot comparison |
| v0.6 | Visualization and wafer maps |
| v0.7 | Custom analysis plugins |
| v0.8 | Automated reporting |
| v1.0 | Stable team release with GUI |

---

## Design Principles

ATEscope is being developed around five principles:

1. **Modularity:** Every analysis capability should be independently reusable.
2. **Customization:** Engineers should be able to implement their own analysis methods.
3. **Consistency:** Different data formats should produce a unified data model.
4. **Scalability:** The architecture should support large datasets and multiple wafers.
5. **Accessibility:** Both Python developers and engineers without programming experience should be able to use the toolkit.

---

## Technology Stack

- Python
- Pandas
- NumPy
- Matplotlib
- Plotly
- Pytest
- OpenPyXL

---

## Contributing

ATEscope is intended to grow as a collaborative engineering project.

Contributions may include:

- New data format readers
- Custom test analysis algorithms
- Visualization modules
- Statistical analysis methods
- Bug fixes and performance improvements
- Documentation and examples

---

## License

License: To be determined.

---

**ATEscope — Built for test engineers, by test engineers.**