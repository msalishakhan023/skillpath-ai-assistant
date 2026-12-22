"""Compare this week's inputs with a reference period."""
import numpy as np
from scipy.stats import ks_2samp


def psi(reference, current, bins=10):
    """Population Stability Index over quantile bins of the reference."""
    reference = np.asarray(reference, dtype=float)
    current = np.asarray(current, dtype=float)
    edges = np.quantile(reference, np.linspace(0, 1, bins + 1))
    edges[0], edges[-1] = -np.inf, np.inf
    r = np.histogram(reference, edges)[0] / len(reference)
    c = np.histogram(current, edges)[0] / len(current)
    r, c = np.clip(r, 1e-4, None), np.clip(c, 1e-4, None)
    return float(np.sum((c - r) * np.log(c / r)))


def drift_report(name, reference, current):
    p = psi(reference, current)
    ks = ks_2samp(reference, current)
    level = "stable" if p < 0.1 else "watch" if p < 0.25 else "ALERT"
    return {
        "feature": name,
        "psi": round(p, 3),
        "ks_stat": round(float(ks.statistic), 3),
        "ks_p": round(float(ks.pvalue), 4),
        "level": level,
    }