# ADR 001: SQLite Tracking Backend for MLflow 3.x
Status: accepted, 2026-12-23
Context: MLflow 3.x blocks legacy file-store tracking in maintenance mode.
Decision: Use sqlite:///mlflow.db for experiment tracking and keep baseline metrics in evals/baseline.json.
Consequences: Reproducible local/CI tracking with one DB file; large artifacts stay out of Git.
