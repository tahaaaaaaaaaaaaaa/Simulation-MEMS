"""Tests du chargement de la configuration."""

import pytest


def test_overrides_create_new_config(cfg):
    new = cfg.with_overrides({"sensor.sigma_meas": 1e-3, "controller.rule": "A"})
    assert new.sensor.sigma_meas == 1e-3
    assert new.controller.rule == "A"
    # L'original n'est pas modifié (configuration immuable)
    assert cfg.sensor.sigma_meas != 1e-3


def test_unknown_key_is_rejected(cfg):
    with pytest.raises(KeyError):
        cfg.with_overrides({"sensor.sigma_mes": 1e-3})   # faute de frappe


def test_incoherent_values_are_rejected(cfg):
    with pytest.raises(ValueError):
        cfg.with_overrides({"controller.r_trigger": 2 * cfg.eye.r_target})
