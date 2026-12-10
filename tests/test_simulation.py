"""Tests de la boucle complète : reproductibilité et règles de déclenchement."""

import numpy as np

from src.simulation import run_mission


def test_reproducibility(cfg):
    """Test de reproductibilité : mêmes graines => mêmes résultats."""
    a = run_mission(cfg, n_trials=10)
    b = run_mission(cfg, n_trials=10)
    assert np.array_equal(a.x_release_true, b.x_release_true, equal_nan=True)
    assert np.array_equal(a.t_release, b.t_release, equal_nan=True)


def test_ideal_guidance_reaches_target(cfg):
    """Critère de la phase 3 : > 95 % d'arrivée en guidage idéal."""
    res = run_mission(cfg, n_trials=50, oracle=True)
    assert res.success.mean() > 0.95


def test_rule_B_beats_rule_A_with_high_noise(cfg):
    """Avec un bruit élevé, la règle B libère plus souvent dans la cible que la règle A."""
    noisy = {"sensor.sigma_meas": 2e-3}
    a = run_mission(cfg.with_overrides({**noisy, "controller.rule": "A"}), n_trials=100)
    b = run_mission(cfg.with_overrides({**noisy, "controller.rule": "B"}), n_trials=100)
    assert b.success.mean() > a.success.mean()
    # ... au prix d'une mission plus longue (compromis à discuter à l'oral)
    assert np.nanmean(b.t_release) > np.nanmean(a.t_release)


def test_record_history_shapes(cfg):
    res = run_mission(cfg, n_trials=2, record=True)
    h = res.history
    assert h.x_true.shape == h.x_hat.shape == (len(h.t), 2, 2)
    assert h.z.shape[1:] == (2, 2)
