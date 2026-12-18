"""
SkillPath AI – Lab 12 analysis script
Run: python lab12_analysis.py
Expects feedback_log.csv in the current folder (optional).
"""

import os
import math
import pandas as pd
import numpy as np


def adjusted_wald(successes, n, z=1.96):
    """95% adjusted Wald interval (Sauro)."""
    p = (successes + z ** 2 / 2) / (n + z ** 2)
    half = z * math.sqrt(p * (1 - p) / (n + z ** 2))
    return max(0.0, p - half), min(1.0, p + half)


# --------------------------------------------------
# 1. Usage signals from feedback_log.csv
# --------------------------------------------------
LOG_PATH = "feedback_log.csv"
if os.path.exists(LOG_PATH):
    log = pd.read_csv(LOG_PATH)

    print("=" * 60)
    print("USAGE SIGNALS (feedback_log.csv)")
    print("=" * 60)

    answers = log[log["kind"] == "answer"].copy()
    if len(answers) > 0 and "extra" in answers.columns:
        answers["sec"] = answers["extra"].astype(str).str.rstrip("s")
        answers["sec"] = pd.to_numeric(answers["sec"], errors="coerce")
        valid = answers.dropna(subset=["sec"])
        if len(valid) > 0:
            print(f"Questions: {len(valid)} | "
                  f"latency p50 {valid['sec'].median():.2f}s, "
                  f"p95 {valid['sec'].quantile(0.95):.2f}s")

    ratings = log[log["kind"] == "rating"]
    if len(ratings) > 0:
        up = (ratings["extra"].astype(str) == "up").sum()
        print(f"Thumbs up: {up}/{len(ratings)} ({up/len(ratings):.0%})")

    print(f"Errors: {(log['kind'] == 'error').sum()} | "
          f"actions confirmed/cancelled: "
          f"{(log['kind'] == 'action').sum()}/"
          f"{(log['kind'] == 'action_cancelled').sum()}")
else:
    print("feedback_log.csv not found — skipping usage signals.")


# --------------------------------------------------
# 2. SUS scores (actual results from testing)
# --------------------------------------------------
print("\n" + "=" * 60)
print("SUS SCORES (5 users)")
print("=" * 60)

sus_scores = pd.Series(
    [82.5, 80.0, 80.0, 80.0, 87.5],
    index=["User 1", "User 2", "User 3", "User 4", "User 5"],
)
print(sus_scores.to_string())
print(f"Mean SUS: {sus_scores.mean():.1f} | "
      f"Median: {sus_scores.median():.1f} | "
      f"Range: {sus_scores.min():.1f}–{sus_scores.max():.1f}")
print("Benchmark: 68 (above = usable)")


# --------------------------------------------------
# 3. Task success with 95% adjusted Wald intervals
# --------------------------------------------------
print("\n" + "=" * 60)
print("TASK SUCCESS (5 users × 3 tasks)")
print("=" * 60)

tasks = [
    ("T1 – Career Exploration", 5, 5),
    ("T2 – CV Analysis", 5, 5),
    ("T3 – Save Opportunity (Confirmation Gate)", 5, 5),
]

for name, successes, n in tasks:
    lo, hi = adjusted_wald(successes, n)
    print(f"{name}: {successes}/{n} ({successes/n:.0%}) "
          f"| 95% CI {lo:.0%}–{hi:.0%}")


# --------------------------------------------------
# 4. Prioritized issues (blockers first)
# --------------------------------------------------
print("\n" + "=" * 60)
print("PRIORITIZED ISSUES")
print("=" * 60)

issues = pd.DataFrame([
    {
        "Issue": "Slow response time (CV Analyzer ~40s, Career Assistant ~30s)",
        "Severity (0–4)": 2,
        "Users affected": 2,
    },
])

issues["Priority"] = issues["Severity (0–4)"] * issues["Users affected"]
issues["Blocker"] = issues["Severity (0–4)"] == 4

order = issues.sort_values(["Blocker", "Priority"], ascending=[False, False])
print(order.to_string(index=False))
print("\nNote: Severity-4 blockers (crashes, data loss, wrong actions) are fixed first.")


# --------------------------------------------------
# 5. Optional: quality chart across weeks
# --------------------------------------------------
try:
    import matplotlib.pyplot as plt

    hist = pd.DataFrame({
        "week": [9, 10, 11, 12],
        "facts_correct": [0.9375, None, None, None],
        "retrieval_recall": [None, 1.00, None, None],
        "agent_task_success": [None, None, 1.00, None],
        "task_completion_rate": [None, None, None, 1.00],
    })

    ax = hist.set_index("week")[
        ["facts_correct", "retrieval_recall", "agent_task_success", "task_completion_rate"]
    ].plot(marker="o", figsize=(8, 5))

    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Score")
    ax.set_xlabel("Week")
    ax.set_title("SkillPath AI – Quality over Weeks 9–12")
    ax.legend(loc="lower right")
    plt.tight_layout()
    plt.show()
except Exception as e:
    print(f"\nChart skipped: {e}")
