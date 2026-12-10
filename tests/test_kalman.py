"""Tests du filtre de Kalman (plan.md, section 9)."""

import numpy as np

from src.kalman import KalmanFilter2D, inv2x2, max_eigval_sym2x2
from src.simulation import run_mission


def test_2x2_helpers():
    rng = np.random.default_rng(0)
    A = rng.normal(size=(20, 2, 2))
    M = A @ np.transpose(A, (0, 2, 1)) + np.eye(2)   # symétriques définies positives
    assert np.allclose(inv2x2(M), np.linalg.inv(M))
    assert np.allclose(max_eigval_sym2x2(M), np.linalg.eigvalsh(M)[:, -1])


def test_perfect_measurement_gives_truth():
    """Sans bruit de mesure, l'estimation colle à la vérité après une mise à jour."""
    kf = KalmanFilter2D(np.zeros((3, 2)), sigma0=1e-3)
    truth = np.array([[1e-3, 0.0], [0.0, 2e-3], [-1e-3, 1e-3]])
    kf.update(truth, R=1e-24 * np.eye(2))
    assert np.allclose(kf.x_hat, truth, atol=1e-12)


def test_uncertainty_grows_then_shrinks():
    kf = KalmanFilter2D(np.zeros((1, 2)), sigma0=1e-4)
    s0 = kf.uncertainty()[0]
    kf.predict(np.zeros((1, 2)), 1.0, np.array([1e-8]))
    s1 = kf.uncertainty()[0]
    assert s1 > s0                                # sans mesure : l'incertitude croît
    kf.update(np.zeros((1, 2)), 1e-8 * np.eye(2))
    assert kf.uncertainty()[0] < s1               # une mesure la réduit


def test_kalman_beats_raw_measurement(cfg):
    """Avec bruit, la RMSE du filtre est inférieure au bruit brut (|e| ~ sqrt(2)·sigma)."""
    sigma = 1e-3
    res = run_mission(cfg.with_overrides({"sensor.sigma_meas": sigma}), n_trials=30)
    assert res.rmse.mean() < np.sqrt(2) * sigma


def test_covariance_is_consistent(cfg):
    """NEES moyen proche de 2 : P décrit correctement l'erreur réelle."""
    res = run_mission(cfg.with_overrides({"sensor.sigma_meas": 5e-4}), n_trials=50)
    assert 1.6 < res.summary()["nees_moyen"] < 2.4
