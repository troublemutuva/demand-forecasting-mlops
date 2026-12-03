"""Data-drift monitoring using the Population Stability Index (PSI).

PSI < 0.1 stable | 0.1-0.25 moderate shift | > 0.25 significant drift.
"""
from collections import deque

import numpy as np

EPS = 1e-4


def make_reference(values, n_bins: int = 10) -> dict:
    """Quantile bins + expected proportions from training data."""
    values = np.asarray(values, dtype=float)
    edges = np.unique(np.quantile(values, np.linspace(0, 1, n_bins + 1)))
    inner = edges[1:-1]
    counts = np.bincount(np.searchsorted(inner, values, side="right"), minlength=len(inner) + 1)
    props = counts / counts.sum()
    return {"inner_edges": inner.tolist(), "proportions": props.tolist()}


def psi(reference: dict, values) -> float:
    values = np.asarray(values, dtype=float)
    inner = np.asarray(reference["inner_edges"])
    expected = np.clip(np.asarray(reference["proportions"]), EPS, None)
    counts = np.bincount(np.searchsorted(inner, values, side="right"), minlength=len(expected))
    actual = np.clip(counts / max(counts.sum(), 1), EPS, None)
    return float(np.sum((actual - expected) * np.log(actual / expected)))


class DriftMonitor:
    """Keeps a rolling window of live inputs and computes PSI per feature."""

    def __init__(self, references: dict, window: int = 500, min_samples: int = 50):
        self.references = references
        self.min_samples = min_samples
        self.buffers = {f: deque(maxlen=window) for f in references}

    def update(self, row: dict) -> dict:
        for f, buf in self.buffers.items():
            buf.append(float(row[f]))
        return self.scores()

    def scores(self) -> dict:
        out = {}
        for f, buf in self.buffers.items():
            if len(buf) >= self.min_samples:
                out[f] = psi(self.references[f], list(buf))
        return out
