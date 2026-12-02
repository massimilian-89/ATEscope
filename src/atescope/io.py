from pathlib import Path
import pandas as pd
from .dataset import ATEData

ALIASES = {
    "lot_id": ("lot_id", "lot", "lotid"),
    "wafer_id": ("wafer_id", "wafer", "waferid"),
    "part_id": ("part_id", "device_id", "dut", "unit"),
    "site": ("site", "site_num", "sitenum"),
    "test_num": ("test_num", "test_number", "testno"),
    "test_name": ("test_name", "name", "test"),
    "result": ("result", "value", "measurement"),
    "passed": ("passed", "pass", "pass_fail"),
    "hard_bin": ("hard_bin", "hbin"),
    "soft_bin": ("soft_bin", "sbin"),
}

def _read_file(path: Path) -> pd.DataFrame:
    ext = path.suffix.lower()
    if ext == ".csv":
        return pd.read_csv(path)
    if ext in {".xlsx", ".xlsm"}:
        return pd.read_excel(path)
    if ext in {".stdf", ".std"}:
        raise NotImplementedError(
            "STDF support is not enabled yet. Please provide representative V93000 "
            "and J750 STDF samples so record parsing can be validated."
        )
    raise ValueError(f"Unsupported input format '{ext}' for {path}")

def _normalize(frame: pd.DataFrame, path: Path, file_index: int):
    frame = frame.copy()
    by_lower = {str(col).strip().lower(): col for col in frame.columns}
    renames = {}
    for canonical, aliases in ALIASES.items():
        for alias in aliases:
            if alias in by_lower:
                renames[by_lower[alias]] = canonical
                break
    frame = frame.rename(columns=renames)

    if "part_id" not in frame.columns:
        raise ValueError(f"{path.name}: missing a DUT identifier column (e.g. part_id)")
    if "test_name" not in frame.columns and "test_num" not in frame.columns:
        raise ValueError(f"{path.name}: expected test_name or test_num")
    if "test_name" not in frame.columns:
        frame["test_name"] = frame["test_num"].astype("string")
    if "result" not in frame.columns:
        frame["result"] = pd.NA

    for col in ("lot_id", "wafer_id", "site", "test_num", "passed", "hard_bin", "soft_bin"):
        if col not in frame.columns:
            frame[col] = pd.NA

    frame["source_file"] = path.name
    frame["part_key"] = f"file{file_index}:" + frame["part_id"].astype(str)

    part_cols = ["part_key", "part_id", "lot_id", "wafer_id", "site",
                 "passed", "hard_bin", "soft_bin", "source_file"]
    parts = frame[part_cols].drop_duplicates("part_key").reset_index(drop=True)

    meas_cols = ["part_key", "test_num", "test_name", "result", "source_file"]
    measurements = frame[meas_cols].copy()
    measurements["result"] = pd.to_numeric(measurements["result"], errors="coerce")
    return parts, measurements

def load_many(paths) -> ATEData:
    parts_all, measurements_all, sources = [], [], []
    for i, raw_path in enumerate(paths):
        path = Path(raw_path)
        if not path.is_file():
            raise FileNotFoundError(path)
        frame = _read_file(path)
        parts, measurements = _normalize(frame, path, i)
        parts_all.append(parts)
        measurements_all.append(measurements)
        sources.append(str(path))
    if not sources:
        raise ValueError("No input files supplied")
    return ATEData(
        parts=pd.concat(parts_all, ignore_index=True),
        measurements=pd.concat(measurements_all, ignore_index=True),
        source_files=sources,
    )
