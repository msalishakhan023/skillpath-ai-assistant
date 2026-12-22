import json
from pathlib import Path
import pandas as pd
from monitoring.drift import drift_report
from monitoring.logs import log_event


def test_questions_csv_schema():
    df = pd.read_csv("evals/questions.csv", keep_default_na=False)
    assert {"question", "must_include", "answerable"}.issubset(df.columns)
    assert len(df) >= 5


def test_baseline_metrics_exist():
    data = json.loads(Path("evals/baseline.json").read_text(encoding="utf-8"))
    for key in ("n", "accuracy", "answerable_accuracy", "refusal_accuracy", "latency_p95_s"):
        assert key in data


def test_monitoring_helpers():
    rec = log_event("smoke_test", status="ok")
    assert rec["event"] == "smoke_test"
    report = drift_report("len", [10, 12, 11, 13, 14, 15], [10, 12, 11, 13, 14, 15])
    assert report["level"] in {"stable", "watch", "ALERT"}