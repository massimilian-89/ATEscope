#!/usr/bin/env python3
"""
ATEscope STDF probe
-------------------
Converts one STDF file to Parquet with stdf-tamer, then creates a compact
diagnostic report so the Parquet structure can be reviewed before ATEscope
implements its production reader.

Usage:
    python stdf_probe.py "C:\\path\\to\\input.stdf"
    python stdf_probe.py "C:\\path\\to\\input.stdf" --outdir ".\\stdf_probe_output"
    python stdf_probe.py "C:\\path\\to\\input.stdf" --sample-rows 30

Requirements (inside the active ATEscope virtual environment):
    python -m pip install "stdf-tamer[fileformats]" pandas pyarrow
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path
from datetime import datetime

import pandas as pd
import pyarrow.parquet as pq


def write_report(input_file: Path, output_dir: Path, sample_rows: int) -> list[Path]:
    parquet_files = sorted(output_dir.rglob("*.parquet"))
    report_path = output_dir / "stdf_report.txt"
    sample_path = output_dir / "stdf_sample.csv"

    lines: list[str] = []
    def add(value=""):
        lines.append(str(value))

    add("ATEscope STDF Diagnostic Report")
    add("=" * 40)
    add(f"Generated: {datetime.now().astimezone().isoformat(timespec='seconds')}")
    add(f"Input file: {input_file}")
    add(f"Input size: {input_file.stat().st_size:,} bytes")
    add(f"Parquet files found: {len(parquet_files)}")
    add()

    if not parquet_files:
        add("ERROR: No .parquet files were found in the output directory.")
        report_path.write_text("\n".join(lines), encoding="utf-8")
        return []

    for file_index, parquet_path in enumerate(parquet_files, start=1):
        pf = pq.ParquetFile(parquet_path)
        table = pf.read()
        df = table.to_pandas()

        add(f"PARQUET FILE {file_index}")
        add("-" * 40)
        add(f"File: {parquet_path}")
        add(f"Size: {parquet_path.stat().st_size:,} bytes")
        add(f"Rows: {pf.metadata.num_rows:,}")
        add(f"Columns: {pf.metadata.num_columns}")
        add()
        add("SCHEMA")
        add(str(table.schema))
        add()
        add("NULL COUNTS")
        nulls = df.isna().sum().sort_values(ascending=False)
        for col, count in nulls.items():
            add(f"{col}: {count:,} ({count / max(len(df), 1):.2%})")
        add()
        add("COLUMN SUMMARY")
        for col in df.columns:
            series = df[col]
            add(
                f"{col}: dtype={series.dtype}; "
                f"non_null={series.notna().sum():,}; "
                f"unique={series.nunique(dropna=True):,}"
            )
        add()

        # STDF-Tamer's observed column names, when present.
        test_col = "Test_Name" if "Test_Name" in df.columns else None
        test_num_col = "Test_Nr" if "Test_Nr" in df.columns else None
        part_col = "part_id" if "part_id" in df.columns else None
        result_col = "res" if "res" in df.columns else None

        add("TEST SUMMARY")
        if test_col:
            grouped = df.groupby(test_col, dropna=False)
            add(f"Distinct test names: {df[test_col].nunique(dropna=True):,}")
            for name, group in grouped:
                test_number = ""
                if test_num_col:
                    nums = group[test_num_col].dropna().unique().tolist()
                    test_number = f"; Test_Nr={nums[:5]}"
                result_stats = ""
                if result_col:
                    vals = pd.to_numeric(group[result_col], errors="coerce").dropna()
                    if not vals.empty:
                        result_stats = (
                            f"; result_count={len(vals):,}; min={vals.min():g}; "
                            f"max={vals.max():g}; mean={vals.mean():g}"
                        )
                add(f"- {name!s}: rows={len(group):,}{test_number}{result_stats}")
        else:
            add("No Test_Name column found.")
        add()

        add("DUT / SITE SUMMARY")
        if part_col:
            add(f"Distinct part_id values: {df[part_col].nunique(dropna=True):,}")
            if test_col:
                per_part = df.groupby(part_col, dropna=False)[test_col].count()
                add(
                    "Test rows per part_id: "
                    f"min={per_part.min():g}, median={per_part.median():g}, "
                    f"max={per_part.max():g}"
                )
        else:
            add("No part_id column found.")

        for col in ("head", "site", "X_coord", "Y_coord", "lot_id", "test_cod",
                    "job_nam", "node_nam", "tst_temp"):
            if col in df.columns:
                values = df[col].dropna().unique().tolist()
                preview = values[:20]
                add(f"{col}: distinct={df[col].nunique(dropna=True):,}; sample={preview}")
        add()

        add("LIMIT CHECK (PARAMETRIC ROWS ONLY)")
        if all(c in df.columns for c in (result_col, "LLim", "ULim")) and result_col:
            res = pd.to_numeric(df[result_col], errors="coerce")
            low = pd.to_numeric(df["LLim"], errors="coerce")
            high = pd.to_numeric(df["ULim"], errors="coerce")
            has_any_limit = low.notna() | high.notna()
            has_result = res.notna()
            applicable = has_any_limit & has_result
            within = ((low.isna()) | (res >= low)) & ((high.isna()) | (res <= high))
            outside_count = int((applicable & ~within).sum())
            checked_count = int(applicable.sum())
            add(f"Rows with numeric result and at least one stored limit: {checked_count:,}")
            add(f"Rows outside stored limits: {outside_count:,}")
            add("Note: this is a parametric row-level check, not a DUT pass/fail calculation.")
        else:
            add("Required columns res, LLim, ULim were not all present.")
        add()

        # Save a small sample for optional inspection. It may contain lot or
        # operator metadata; the user should review it before sharing.
        if file_index == 1:
            df.head(sample_rows).to_csv(sample_path, index=False)

    report_path.write_text("\n".join(lines), encoding="utf-8")
    return parquet_files


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Convert one STDF file with stdf-tamer and inspect its Parquet output."
    )
    parser.add_argument("input", help="Path to one .stdf or .std file")
    parser.add_argument(
        "--outdir",
        default="stdf_probe_output",
        help="Output directory (default: ./stdf_probe_output)",
    )
    parser.add_argument(
        "--sample-rows",
        type=int,
        default=25,
        help="Number of sample rows to export (default: 25)",
    )
    args = parser.parse_args()

    input_file = Path(args.input).expanduser().resolve()
    output_dir = Path(args.outdir).expanduser().resolve()

    if not input_file.is_file():
        print(f"ERROR: Input file does not exist: {input_file}", file=sys.stderr)
        return 2
    if input_file.suffix.lower() not in (".stdf", ".std"):
        print("WARNING: Input extension is not .stdf or .std; continuing anyway.")

    converter = shutil.which("stdfconvert")
    if converter is None:
        print(
            "ERROR: stdfconvert was not found. Activate the ATEscope .venv and "
            'install with: python -m pip install "stdf-tamer[fileformats]"',
            file=sys.stderr,
        )
        return 3

    output_dir.mkdir(parents=True, exist_ok=True)
    command = [converter, str(input_file), str(output_dir), "parquet"]
    print("Running:", subprocess.list2cmdline(command))
    completed = subprocess.run(command, text=True, capture_output=True)

    print("\n--- stdfconvert stdout ---")
    print(completed.stdout.strip() or "(no output)")
    if completed.stderr.strip():
        print("\n--- stdfconvert stderr ---")
        print(completed.stderr.strip())

    if completed.returncode != 0:
        print(f"\nERROR: stdfconvert exited with code {completed.returncode}.")
        return completed.returncode

    try:
        parquet_files = write_report(input_file, output_dir, max(1, args.sample_rows))
    except Exception as exc:
        print(f"ERROR while inspecting Parquet output: {exc}", file=sys.stderr)
        return 4

    report_path = output_dir / "stdf_report.txt"
    sample_path = output_dir / "stdf_sample.csv"
    print("\n--- ATEscope probe result ---")
    print(f"Parquet files: {len(parquet_files)}")
    print(f"Report: {report_path}")
    if sample_path.exists():
        print(f"Sample: {sample_path}")
    if not parquet_files:
        print("No Parquet output was found. Check the converter output above.")
        return 5

    print("\nFirst Parquet schema:")
    print(pq.read_schema(parquet_files[0]))
    print("\nDone. Review the sample CSV for sensitive lot/operator information before sharing.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
