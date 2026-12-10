"""
config.py : chargement et manipulation des paramètres (config.yaml).

Rôle dans l'architecture
------------------------
C'est le SEUL module qui lit le fichier YAML. Tous les autres modules reçoivent
un objet `Config` (ou une de ses sous-parties) déjà typé et validé. Avantages :

- une faute de frappe dans config.yaml provoque une erreur claire au chargement,
  pas un bug silencieux au milieu d'une simulation ;
- les expériences Monte Carlo peuvent créer des variantes de la configuration
  sans toucher au fichier, avec `cfg.with_overrides({"sensor.sigma_meas": 1e-3})`.

Les dataclasses sont `frozen=True` (non modifiables) : une configuration ne
change jamais en cours de simulation, ce qui garantit la reproductibilité.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

import yaml

# Chemin par défaut : config.yaml à la racine du projet (un niveau au-dessus de src/)
DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[1] / "config.yaml"


# -----------------------------------------------------------------------------
# Une dataclass par module du simulateur (même découpage que config.yaml)
# -----------------------------------------------------------------------------
@dataclass(frozen=True)
class EyeConfig:
    R_eye: float
    r_target: float
    d_safe: float
    retina_half_angle_deg: float
    start_angle_deg: float
    start_depth: float
    aim_standoff: float


@dataclass(frozen=True)
class FluidConfig:
    eta: float
    rho: float
    T: float


@dataclass(frozen=True)
class RobotConfig:
    a: float
    brownian: bool
    actuation_diffusivity: float


@dataclass(frozen=True)
class FieldConfig:
    B: float
    magnetization: float
    magnetic_fraction: float
    pitch: float
    freq_ratio: float


@dataclass(frozen=True)
class SensorConfig:
    Ts: float
    sigma_meas: float
    sigma_init: float


@dataclass(frozen=True)
class ControllerConfig:
    rule: str
    r_trigger: float
    sigma_max: float
    slow_radius: float


@dataclass(frozen=True)
class DrugConfig:
    M0: float
    k_rel: float
    D_drug: float
    dx: float
    duration: float
    retina_band: float


@dataclass(frozen=True)
class SimConfig:
    dt: float
    t_max: float
    seed: int
    n_trials: int


@dataclass(frozen=True)
class Config:
    """Configuration complète : regroupe les sous-configurations."""

    eye: EyeConfig
    fluid: FluidConfig
    robot: RobotConfig
    field: FieldConfig
    sensor: SensorConfig
    controller: ControllerConfig
    drug: DrugConfig
    sim: SimConfig

    def with_overrides(self, overrides: dict[str, Any]) -> "Config":
        """Renvoie une NOUVELLE configuration où certains paramètres changent.

        Les clés utilisent la notation pointée "section.parametre".
        Exemple : cfg.with_overrides({"sensor.sigma_meas": 1e-3,
                                      "controller.rule": "A"})
        La configuration d'origine n'est pas modifiée.
        """
        sections: dict[str, dict[str, Any]] = {}
        for key, value in overrides.items():
            try:
                section, param = key.split(".")
            except ValueError as exc:
                raise KeyError(f"Clé '{key}' invalide : utiliser 'section.parametre'") from exc
            if not hasattr(self, section):
                raise KeyError(f"Section inconnue : '{section}'")
            sections.setdefault(section, {})[param] = value

        new_parts = {}
        for section, params in sections.items():
            old = getattr(self, section)
            valid = {f.name for f in fields(old)}
            unknown = set(params) - valid
            if unknown:
                raise KeyError(f"Paramètre(s) inconnu(s) dans '{section}' : {sorted(unknown)}")
            # On repasse par _build pour convertir les types (str -> float...)
            merged = {**dataclasses.asdict(old), **params}
            new_parts[section] = _build(type(old), merged, section)
        new_cfg = dataclasses.replace(self, **new_parts)
        _validate(new_cfg)
        return new_cfg


# -----------------------------------------------------------------------------
# Construction et validation
# -----------------------------------------------------------------------------
def _convert(value: Any, target_type: Any, where: str) -> Any:
    """Convertit une valeur YAML vers le type attendu par la dataclass.

    YAML lit "1e-3" (sans point) comme une chaîne : float() corrige ce piège.
    """
    # Avec `from __future__ import annotations`, les types sont des chaînes.
    type_name = target_type if isinstance(target_type, str) else target_type.__name__
    try:
        if type_name == "float":
            return float(value)
        if type_name == "int":
            return int(value)
        if type_name == "bool":
            if isinstance(value, str):
                return value.strip().lower() in {"true", "1", "yes", "oui"}
            return bool(value)
        if type_name == "str":
            return str(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Valeur invalide pour {where} : {value!r}") from exc
    return value


def _build(cls, raw: dict[str, Any], section: str):
    """Crée une dataclass `cls` à partir d'un dictionnaire, avec vérifications."""
    expected = {f.name: f.type for f in fields(cls)}
    missing = set(expected) - set(raw)
    unknown = set(raw) - set(expected)
    if missing:
        raise KeyError(f"Paramètre(s) manquant(s) dans '{section}' : {sorted(missing)}")
    if unknown:
        raise KeyError(f"Paramètre(s) inconnu(s) dans '{section}' : {sorted(unknown)}")
    values = {name: _convert(raw[name], typ, f"{section}.{name}") for name, typ in expected.items()}
    return cls(**values)


def _validate(cfg: Config) -> None:
    """Vérifie la cohérence physique des paramètres (erreurs fréquentes)."""
    e = cfg.eye
    if not 0 < e.r_target < e.R_eye:
        raise ValueError("Il faut 0 < r_target < R_eye")
    if cfg.controller.r_trigger > e.r_target:
        raise ValueError("r_trigger doit être <= r_target (sinon on libère hors cible)")
    if e.aim_standoff >= cfg.controller.r_trigger:
        raise ValueError("aim_standoff doit être < r_trigger, sinon le point visé "
                         "est hors de la zone de déclenchement")
    if cfg.controller.rule not in {"A", "B"}:
        raise ValueError("controller.rule doit valoir 'A' ou 'B'")
    if cfg.sensor.Ts < cfg.sim.dt:
        raise ValueError("La période du capteur Ts doit être >= au pas de temps dt")
    for name, value in [("fluid.eta", cfg.fluid.eta), ("robot.a", cfg.robot.a),
                        ("sim.dt", cfg.sim.dt), ("drug.dx", cfg.drug.dx)]:
        if value <= 0:
            raise ValueError(f"{name} doit être strictement positif")


def load_config(path: str | Path | None = None) -> Config:
    """Lit config.yaml et renvoie un objet Config validé."""
    path = Path(path) if path is not None else DEFAULT_CONFIG_PATH
    with open(path, encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)

    sections = {
        "eye": EyeConfig, "fluid": FluidConfig, "robot": RobotConfig,
        "field": FieldConfig, "sensor": SensorConfig,
        "controller": ControllerConfig, "drug": DrugConfig, "sim": SimConfig,
    }
    missing = set(sections) - set(raw)
    if missing:
        raise KeyError(f"Section(s) manquante(s) dans {path.name} : {sorted(missing)}")
    parts = {name: _build(cls, raw[name], name) for name, cls in sections.items()}
    cfg = Config(**parts)
    _validate(cfg)
    return cfg
