# ATEscope

**ATE Data Analysis & Engineering Toolkit**

ATEscope is a customizable Python toolkit for semiconductor ATE data. The goal is to provide a common data model and reusable analysis workflows across STDF, CSV and Excel inputs, with support for single-wafer inspection and multi-wafer/lot comparison.

## Status: v0.1 foundation

Implemented:
- CSV and XLSX import into a normalized dataset
- Part-level and measurement-level tables
- Basic inspection, yield, bin and parametric summaries
- Multi-file loading
- CLI and Python API
- Initial tests

Not yet enabled:
- STDF parsing. The adapter is intentionally pending validation against real V93000/SmarTest and J750/IG-XL files.
- Wafer maps, GUI, advanced retest handling and production qualification.

## Install

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

## Quick start

```powershell
atescope inspect examples\wafer_A.csv examples\wafer_B.csv
atescope yield examples\wafer_A.csv examples\wafer_B.csv --by wafer_id
atescope bins examples\wafer_A.csv examples\wafer_B.csv --kind soft
atescope parametric examples\wafer_A.csv examples\wafer_B.csv --test RRAM_READ_CURRENT --by wafer_id
atescope export examples\wafer_A.csv examples\wafer_B.csv --output outputs\comparison.xlsx
```

## CSV/XLSX input schema

Long-format input is recommended: one row per test execution, with DUT metadata repeated on each row.

Recognized aliases include `lot_id`/`lot`, `wafer_id`/`wafer`, `part_id`/`dut`, `site`, `test_num`, `test_name`, `result`/`value`, `passed`/`pass`, `hard_bin`/`hbin`, and `soft_bin`/`sbin`.

## Data model

- `parts`: one row per DUT, with lot/wafer/site/pass-bin metadata.
- `measurements`: one row per test execution, linked to a DUT using `part_key`.

Yield excludes DUTs whose pass/fail status is unknown; the summary reports those separately. Hard and soft bins remain separate.

## STDF strategy

STDF is the interchange format; tester-specific interpretation belongs in separate adapters/configuration. Before enabling the reader, validate record handling, scaling, validity flags, retests, multisite interleaving, bin definitions and metadata against real files from both tester families.

## Development

```powershell
python -m pytest
```

Do not use unqualified prototype results for production disposition. Validate calculations against known-good tester/DANA outputs first.
