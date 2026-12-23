# ADR 002: Baseline Quality Gate in GitHub Actions CI
Status: accepted, 2026-12-23
Context: Regressions in refusal accuracy or latency can slip into main.
Decision: Run pytest, evaluation, and check_regression.py against evals/baseline.json on every PR/push.
Consequences: Blocks bad merges automatically; requires intentional baseline updates when questions change.
