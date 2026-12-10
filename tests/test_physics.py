"""Tests physiques : Brownien, bas Reynolds, ligne droite, paroi (tests 1 et 2)."""

import numpy as np

from src.eye import Eye
from src.robot import Robot, brownian_trajectories, diffusion_coefficient


def test_msd_matches_4Dt():
    """Test physique 1 : MSD brownienne = 4·D·t en 2D (écart < 5 %)."""
    rng = np.random.default_rng(0)
    D, dt, n_steps = 1e-12, 0.1, 50
    traj = brownian_trajectories(5000, n_steps, dt, D, rng)
    msd = np.mean(np.sum(traj[-1] ** 2, axis=-1))
    assert abs(msd / (4 * D * n_steps * dt) - 1) < 0.05


def test_stokes_einstein_scaling():
    """D est inversement proportionnel au rayon et à la viscosité."""
    D1 = diffusion_coefficient(310, 1e-3, 1e-6)
    assert np.isclose(diffusion_coefficient(310, 1e-3, 2e-6), D1 / 2)
    assert np.isclose(diffusion_coefficient(310, 2e-3, 1e-6), D1 / 2)


def test_low_reynolds(cfg):
    """Le nombre de Reynolds doit être << 1 (justifie l'absence d'inertie)."""
    robot = Robot(cfg.robot, cfg.fluid, cfg.field)
    assert robot.reynolds() < 1e-3


def test_straight_line_without_noise(cfg):
    """Test physique 2 : sans bruit ni Brownien, ligne droite à la vitesse attendue."""
    c = cfg.with_overrides({"robot.brownian": False, "robot.actuation_diffusivity": 0.0})
    robot = Robot(c.robot, c.fluid, c.field)
    rng = np.random.default_rng(0)
    x = np.zeros((1, 2))
    v = np.array([[float(robot.actual_speed(robot.f_nominal)), 0.0]])
    for _ in range(100):
        x = robot.step(x, v, 0.1, rng)
    expected = robot.pitch * robot.f_nominal * 10.0     # vitesse x durée (10 s)
    assert np.isclose(x[0, 0], expected)
    assert x[0, 1] == 0.0


def test_wall_keeps_robot_inside(cfg):
    """Après le rebond, aucun robot n'est hors de la cavité."""
    eye = Eye(cfg.eye, robot_radius=cfg.robot.a)
    x = np.array([[eye.R * 1.01, 0.0], [0.0, -eye.R * 1.2], [1e-3, 1e-3]])
    y = eye.enforce_wall(x)
    assert np.all(np.linalg.norm(y, axis=-1) <= eye.R - eye.robot_radius + 1e-15)
    assert np.allclose(y[2], x[2])   # un point intérieur ne bouge pas


def test_geometry_zones(cfg):
    eye = Eye(cfg.eye)
    assert eye.in_target_zone(eye.aim_point[None])[0]
    assert not eye.in_target_zone(eye.start_point[None])[0]
    # Un point près de la paroi, en haut de l'œil, fait face à la rétine hors cible
    p = np.array([[0.0, eye.R - 0.1e-3]])
    assert eye.unsafe_contact(p)[0]
    # Le point d'injection (avant de l'œil) n'est pas en face de la rétine
    assert not eye.faces_retina_off_target(eye.start_point[None])[0]
