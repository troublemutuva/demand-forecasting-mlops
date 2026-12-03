import numpy as np

from ibl_forecast.monitoring import DriftMonitor, make_reference, psi


def test_psi_low_for_same_distribution():
    rng = np.random.default_rng(0)
    ref = make_reference(rng.normal(100, 10, 5000))
    assert psi(ref, rng.normal(100, 10, 2000)) < 0.1


def test_psi_high_for_shifted_distribution():
    rng = np.random.default_rng(0)
    ref = make_reference(rng.normal(100, 10, 5000))
    assert psi(ref, rng.normal(140, 10, 2000)) > 0.25


def test_drift_monitor_needs_min_samples():
    rng = np.random.default_rng(0)
    mon = DriftMonitor({"x": make_reference(rng.normal(0, 1, 1000))}, min_samples=10)
    for _ in range(9):
        assert mon.update({"x": 0.0}) == {}
    assert "x" in mon.update({"x": 0.0})
