"""
core.py : pont entre l'interface web et le simulateur (src/).

Rôle dans l'architecture de l'application
-----------------------------------------
    vues/*.py   -> QUOI afficher (mise en page, textes, widgets)
    figures.py  -> COMMENT dessiner (figures Plotly, aucun calcul physique)
    core.py     -> QUOI calculer (appels à src/, mis en cache)

Aucune physique n'est réécrite ici : on appelle simplement src/.

Mise en cache
-------------
Streamlit ré-exécute tout le script à chaque clic. Sans cache, chaque
mouvement de curseur relancerait la simulation. Les décorateurs :
  * @st.cache_resource : objet partagé créé une seule fois (la configuration) ;
  * @st.cache_data     : résultat mémorisé pour chaque combinaison d'arguments.
Rejouer une mission déjà vue (mêmes curseurs, même graine) est donc instantané,
ce qui est précieux pendant la soutenance. Les arguments sont des types
simples (float, str, int) pour que le cache les reconnaisse facilement.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import streamlit as st

from src import load_config
from src.config import Config
from src.drug import DrugModel
from src.eye import Eye
from src.montecarlo import evaluate
from src.robot import Robot, brownian_trajectories
from src.simulation import History, MissionResult, run_mission

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results"

# Paramètres balayables dans la page "Résultats" : clé de config, valeurs,
# facteur d'affichage, unité, échelle log. (Mêmes valeurs que exp5.)
SWEEPS = {
    "sigma_meas": ("sensor.sigma_meas", [50e-6, 200e-6, 500e-6, 1e-3, 1.5e-3, 2e-3], 1e6, "µm", True),
    "Ts": ("sensor.Ts", [0.5, 1.0, 2.0, 3.0, 5.0], 1.0, "s", False),
    "sigma_max": ("controller.sigma_max", [30e-6, 60e-6, 100e-6, 150e-6, 250e-6], 1e6, "µm", False),
}


# -----------------------------------------------------------------------------
# Configuration et objets de base
# -----------------------------------------------------------------------------
@st.cache_resource
def get_config() -> Config:
    """Configuration de référence (config.yaml), chargée une seule fois."""
    return load_config()


def get_eye(cfg: Config | None = None) -> Eye:
    cfg = cfg or get_config()
    return Eye(cfg.eye, cfg.robot.a)


def get_robot(cfg: Config | None = None) -> Robot:
    cfg = cfg or get_config()
    return Robot(cfg.robot, cfg.fluid, cfg.field)


def mission_config(sigma_um: float, Ts: float, rule: str, seed: int,
                   freq_ratio: float | None = None) -> Config:
    """Configuration d'une mission de démo à partir des réglages de l'interface."""
    cfg = get_config()
    overrides = {"sensor.sigma_meas": sigma_um * 1e-6, "sensor.Ts": Ts,
                 "controller.rule": rule, "sim.seed": int(seed)}
    if freq_ratio is not None:
        overrides["field.freq_ratio"] = freq_ratio
    return cfg.with_overrides(overrides)


# -----------------------------------------------------------------------------
# Mission unique (page "Démo")
# -----------------------------------------------------------------------------
@dataclass
class MissionView:
    """Tout ce dont la page de démo a besoin pour UNE mission."""

    cfg: Config
    result: MissionResult
    history: History
    drug: DrugModel
    c_map: np.ndarray | None        # carte de concentration finale (None si pas de libération)
    dose_target: float
    dose_off: float
    fraction_target: float


@st.cache_data(show_spinner="Simulation de la mission", max_entries=64)
def simulate_mission(sigma_um: float, Ts: float, rule: str, seed: int,
                     freq_ratio: float | None = None) -> MissionView:
    """Simule une mission (navigation + médicament) pour les réglages donnés."""
    cfg = mission_config(sigma_um, Ts, rule, seed, freq_ratio)
    res = run_mission(cfg, n_trials=1, record=True)
    drug = DrugModel(cfg.drug, get_eye(cfg))
    doses = drug.simulate(np.nan_to_num(res.x_release_true), res.released)
    return MissionView(
        cfg=cfg, result=res, history=res.history, drug=drug,
        c_map=doses.c_final_first,
        dose_target=float(doses.dose_target[0]),
        dose_off=float(doses.dose_retina_off[0]),
        fraction_target=float(doses.final_fraction_target[0]),
    )


# -----------------------------------------------------------------------------
# Physique (page "Modèles")
# -----------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def msd_curves(n_traj: int = 2000, seed: int = 0):
    """MSD simulée et théorique pour le robot de référence (a et eta fixés par config.yaml)."""
    D = get_robot().D
    dt, n_steps = 0.1, 100
    traj = brownian_trajectories(n_traj, n_steps, dt, D, np.random.default_rng(seed))
    t = np.arange(n_steps + 1) * dt
    msd = np.mean(np.sum(traj**2, axis=-1), axis=1)
    return t, msd, D, traj[:, :5, :]     # 5 trajectoires pour l'illustration


def robot_with(B: float | None = None) -> Robot:
    """Robot de référence avec éventuellement un champ B modifié.

    La taille du robot (a) et la viscosité (eta) sont figées : celles de config.yaml.
    """
    cfg = get_config()
    c = cfg.with_overrides({"field.B": B}) if B is not None else cfg
    return get_robot(c)


# -----------------------------------------------------------------------------
# Monte Carlo (page "Résultats")
# -----------------------------------------------------------------------------
def load_precomputed(param: str) -> dict | None:
    """Résultats écrits par experiments/exp5_declenchement.py, s'ils existent."""
    path = RESULTS_DIR / f"exp5_{param}.json"
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    # Un fichier issu d'un lancement "--no-drug" n'a pas les doses : on l'ignore.
    if not all("dose_cible" in row for rows in data.values() for row in rows):
        return None
    return data


@st.cache_data(show_spinner=False, max_entries=256)
def evaluate_point(param: str, value: float, n_trials: int, rule: str) -> dict:
    """Métriques Monte Carlo pour UN point de balayage (mis en cache point par point)."""
    cfg = get_config()
    key = SWEEPS[param][0]
    # Pour un paramètre autre que le bruit, on fixe un bruit élevé (comme exp5)
    # pour que la différence entre règles soit visible.
    extra = {} if param == "sigma_meas" else {"sensor.sigma_meas": 1.0e-3}
    c = cfg.with_overrides({key: value, **extra, "controller.rule": rule})
    return {"value": float(value), **evaluate(c, n_trials, with_drug=True)}


def run_sweep(param: str, n_trials: int, rules: tuple[str, ...]) -> dict:
    """Lance le balayage Monte Carlo en direct, avec une barre de progression.

    La barre est affichée ICI (hors cache) ; seul le calcul de chaque point
    est mis en cache, ce qui permet de reprendre un balayage interrompu.
    """
    values = SWEEPS[param][1]
    total = len(values) * len(rules)
    bar = st.progress(0.0, text="Monte Carlo en cours")
    out: dict[str, list[dict]] = {}
    done = 0
    for rule in rules:
        out[rule] = []
        for v in values:
            out[rule].append(evaluate_point(param, v, n_trials, rule))
            done += 1
            bar.progress(done / total, text=f"Règle {rule} : {done}/{total} points")
    bar.empty()
    return out
