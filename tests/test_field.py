"""Tests du modèle de décrochage magnétique."""

import numpy as np

from src.field import magnetic_torque, mean_rotation_frequency, simulate_rotation


def test_torque_cross_product():
    m = np.array([1.0, 0.0])
    assert magnetic_torque(m, np.array([0.0, 2.0])) == 2.0   # perpendiculaires : couple max
    assert magnetic_torque(m, np.array([3.0, 0.0])) == 0.0   # alignés : couple nul


def test_synchronous_below_step_out():
    f = np.array([1.0, 5.0, 9.9])
    assert np.allclose(mean_rotation_frequency(f, 10.0), f)


def test_speed_drops_above_step_out():
    f_so = 10.0
    f = np.linspace(0.1, 40, 400)
    v = mean_rotation_frequency(f, f_so)
    assert abs(f[np.argmax(v)] - f_so) < 0.2      # maximum au décrochage
    assert v[-1] < 0.3 * f_so                     # forte chute au-delà


def test_numeric_matches_analytic():
    f_so = 10.0
    f = np.array([3.0, 15.0, 30.0])
    assert np.allclose(simulate_rotation(f, f_so), mean_rotation_frequency(f, f_so), rtol=0.02)
