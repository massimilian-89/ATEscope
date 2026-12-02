import pandas as pd
from atescope.dataset import ATEData
from atescope.analysis import yield_summary, parametric_summary

def test_yield_known_only():
    data = ATEData(
        parts=pd.DataFrame({"part_key":["a","b","c"], "passed":["pass","fail",None]}),
        measurements=pd.DataFrame(), source_files=[]
    )
    row = yield_summary(data).iloc[0]
    assert row["total"] == 3
    assert row["passed"] == 1
    assert row["failed"] == 1
    assert row["unknown"] == 1
    assert row["yield_pct"] == 50.0

def test_parametric_mean():
    data = ATEData(
        parts=pd.DataFrame({"part_key":["a","b"], "wafer_id":["W1","W1"]}),
        measurements=pd.DataFrame({"part_key":["a","b"], "test_name":["T1","T1"], "result":[1.0,3.0]}),
        source_files=[]
    )
    assert parametric_summary(data, "T1").iloc[0]["mean"] == 2.0
