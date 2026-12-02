import pandas as pd

def _pass_series(series):
    return series.astype("string").str.strip().str.lower().map({
        "1": True, "true": True, "pass": True, "passed": True,
        "0": False, "false": False, "fail": False, "failed": False,
    })

def yield_summary(data, by=None):
    parts = data.parts.copy()
    if parts.empty:
        return pd.DataFrame(columns=["group", "total", "passed", "failed", "unknown", "yield_pct"])
    parts["_pass"] = _pass_series(parts["passed"])
    if by and by in parts.columns:
        groups = parts.groupby(by, dropna=False)
    else:
        groups = [("All", parts)]
    rows = []
    for key, group in groups:
        known = int(group["_pass"].notna().sum())
        passed = int((group["_pass"] == True).sum())
        failed = int((group["_pass"] == False).sum())
        rows.append({
            "group": key, "total": len(group), "passed": passed, "failed": failed,
            "unknown": len(group) - known,
            "yield_pct": round(passed / known * 100, 4) if known else None,
        })
    return pd.DataFrame(rows)

def bin_summary(data, kind="soft"):
    col = {"soft": "soft_bin", "hard": "hard_bin"}.get(kind.lower())
    if col is None:
        raise ValueError("kind must be 'soft' or 'hard'")
    return data.parts.groupby(col, dropna=False).size().rename("dut_count").reset_index().rename(columns={col: "bin"})

def parametric_summary(data, test, by=None):
    measurements = data.measurements[data.measurements["test_name"].astype(str) == str(test)].copy()
    if measurements.empty:
        return pd.DataFrame(columns=["group", "count", "mean", "std", "min", "median", "max"])
    if by and by in data.parts.columns:
        measurements = measurements.merge(data.parts[["part_key", by]], on="part_key", how="left")
        groups = measurements.groupby(by, dropna=False)["result"]
    else:
        groups = [("All", measurements["result"])]
    rows = []
    for key, values in groups:
        values = pd.to_numeric(values, errors="coerce").dropna()
        rows.append({
            "group": key, "count": len(values), "mean": values.mean(),
            "std": values.std(), "min": values.min(), "median": values.median(),
            "max": values.max(),
        })
    return pd.DataFrame(rows)
