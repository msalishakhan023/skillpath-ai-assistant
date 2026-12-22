"""Run the frozen evaluation set through the product; log to MLflow.
Usage: python scripts/run_eval.py --out evals/metrics.json [--no-mlflow]
"""
import argparse
import json
import os
import subprocess
import sys
import time
import pandas as pd

sys.path.insert(0, os.getcwd())
from product import answer  # noqa: E402


def git_commit():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], text=True
        ).strip()
    except Exception:
        return "unknown"


def evaluate(path="evals/questions.csv"):
    qs = pd.read_csv(path, keep_default_na=False)
    rows = []
    for _, r in qs.iterrows():
        t0 = time.perf_counter()
        out = answer(r.question, [])
        secs = time.perf_counter() - t0
        text = out["answer"].lower()
        answerable = int(r.answerable) == 1
        if answerable:
            ok = str(r.must_include).lower() in text
        else:
            ok = ("could not find" in text) or ("not in the documents" in text)
        rows.append(
            {
                "question": r.question,
                "ok": ok,
                "seconds": secs,
                "answerable": answerable,
            }
        )
    df = pd.DataFrame(rows)
    ans_df = df[df["answerable"]]
    ref_df = df[~df["answerable"]]
    metrics = {
        "n": int(len(df)),
        "accuracy": round(float(df["ok"].mean()), 4) if len(df) else 0.0,
        "answerable_accuracy": round(float(ans_df["ok"].mean()), 4) if len(ans_df) else 0.0,
        "refusal_accuracy": round(float(ref_df["ok"].mean()), 4) if len(ref_df) else 0.0,
        "latency_p95_s": round(float(df["seconds"].quantile(0.95)), 3) if len(df) else 0.0,
    }
    return df, metrics


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="evals/metrics.json")
    ap.add_argument("--no-mlflow", action="store_true")
    a = ap.parse_args()

    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    df, metrics = evaluate()
    metrics["commit"] = git_commit()

    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    rows_path = a.out.replace(".json", "_rows.csv")
    df.to_csv(rows_path, index=False)
    print(json.dumps(metrics, indent=2))

    if not a.no_mlflow:
        import mlflow

        mlflow.set_tracking_uri("sqlite:///mlflow.db")
        mlflow.set_experiment("product-evals")
        with mlflow.start_run(run_name=metrics["commit"]):
            mlflow.log_params(
                {"model": os.getenv("MODEL", "unset"), "n_questions": metrics["n"]}
            )
            mlflow.log_metrics(
                {k: v for k, v in metrics.items() if isinstance(v, (int, float))}
            )
            mlflow.log_artifact(rows_path)