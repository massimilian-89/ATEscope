from dataclasses import dataclass
import pandas as pd

@dataclass
class ATEData:
    parts: pd.DataFrame
    measurements: pd.DataFrame
    source_files: list[str]

    def info(self) -> dict:
        return {
            "source_files": self.source_files,
            "dut_count": int(self.parts["part_key"].nunique()) if not self.parts.empty else 0,
            "measurement_count": int(len(self.measurements)),
            "test_count": int(self.measurements["test_name"].nunique()) if not self.measurements.empty else 0,
            "tests": sorted(self.measurements["test_name"].dropna().astype(str).unique().tolist()),
        }
