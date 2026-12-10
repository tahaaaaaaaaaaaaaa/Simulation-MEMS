"""Tests du modèle de médicament (test de conservation, plan.md section 9)."""

import numpy as np

from src.drug import DrugModel
from src.eye import Eye


def test_mass_is_conserved(cfg):
    eye = Eye(cfg.eye, cfg.robot.a)
    c = cfg.with_overrides({"drug.duration": 600.0})
    drug = DrugModel(c.drug, eye)
    # Deux libérations : une au point visé, une collée à la paroi (cas limite)
    pos = np.array([eye.aim_point, [-(eye.R - 1e-5), 0.5e-3]])
    res = drug.simulate(pos, np.array([True, True]))
    assert np.allclose(res.final_mass, res.released_mass, rtol=1e-9)


def test_no_release_means_no_dose(cfg):
    eye = Eye(cfg.eye, cfg.robot.a)
    drug = DrugModel(cfg.drug, eye)
    res = drug.simulate(np.array([eye.aim_point, eye.aim_point]), np.array([False, True]))
    assert res.dose_target[0] == 0.0 and res.dose_target[1] > 0.0


def test_release_at_aim_point_is_selective(cfg):
    """Une libération au point visé donne bien plus de dose cible que hors cible."""
    eye = Eye(cfg.eye, cfg.robot.a)
    drug = DrugModel(cfg.drug, eye)
    res = drug.simulate(eye.aim_point[None], np.array([True]))
    assert res.dose_target[0] > 10 * res.dose_retina_off[0]


def test_release_kinetics(cfg):
    """Après un temps 1/k_rel, 63 % de la masse est libérée."""
    drug = DrugModel(cfg.drug, Eye(cfg.eye))
    tau = 1.0 / cfg.drug.k_rel
    assert np.isclose(drug.released_mass(tau), cfg.drug.M0 * (1 - np.exp(-1)))
