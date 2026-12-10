"""
montecarlo.py : balayages Monte Carlo et statistiques associées (phase 6).

Partagé par les scripts d'expériences (experiments/) ET l'interface web
(app/) : un seul code de calcul, donc des résultats identiques partout.

Principe d'un balayage : pour chaque valeur d'un paramètre (ex. le bruit
de mesure), on lance n_trials missions indépendantes et on agrège les
métriques de plan.md section 8 (taux de succès, doses, contacts, temps).
"""

from __future__ import annotations

from typing import Callable

import numpy as np

from .config import Config
from .simulation import run_full, run_mission


def binomial_error(p: np.ndarray, n: int) -> np.ndarray:
    """Erreur standard d'une proportion estimée sur n essais : sqrt(p(1-p)/n)."""
    p = np.asarray(p, dtype=float)
    return np.sqrt(np.clip(p * (1 - p), 0, None) / n)


def std_error(values: np.ndarray) -> float:
    """Erreur standard de la moyenne (en ignorant les nan)."""
    v = np.asarray(values, dtype=float)
    v = v[np.isfinite(v)]
    return float(v.std(ddof=1) / np.sqrt(len(v))) if len(v) > 1 else float("nan")


def evaluate(cfg: Config, n_trials: int, with_drug: bool = True) -> dict:
    """Lance n_trials missions pour UNE configuration et renvoie les métriques agrégées."""
    rng = np.random.default_rng(cfg.sim.seed)
    if with_drug:
        mission, doses = run_full(cfg, n_trials, rng=rng)
    else:
        mission, doses = run_mission(cfg, n_trials, rng=rng), None
    row = {**mission.summary(),
           "t_mission_se": std_error(mission.t_release),
           "dist_se_mm": std_error(mission.dist_release) * 1e3}
    if doses is not None:
        rel = mission.released
        row["dose_cible"] = float(doses.dose_target[rel].mean()) if rel.any() else float("nan")
        row["dose_cible_se"] = std_error(doses.dose_target[rel])
        row["dose_hors_cible"] = float(doses.dose_retina_off[rel].mean()) if rel.any() else float("nan")
        row["dose_hors_cible_se"] = std_error(doses.dose_retina_off[rel])
    return {k: float(v) for k, v in row.items()}


def sweep(cfg: Config, param: str, values, n_trials: int, with_drug: bool = False,
          extra_overrides: dict | None = None,
          progress: Callable[[int, int, dict], None] | None = None) -> list[dict]:
    """Balayage Monte Carlo : pour chaque valeur du paramètre, n_trials missions.

    param    : clé pointée, ex. "sensor.sigma_meas"
    progress : fonction optionnelle appelée après chaque point avec
               (indice, nombre total, métriques) ; sert à afficher une barre
               de progression (console ou interface web).
    Chaque point utilise la MÊME graine (cfg.sim.seed) : les différences entre
    points viennent du paramètre, pas du hasard (comparaison appariée).
    """
    rows = []
    values = list(values)
    for i, v in enumerate(values):
        c = cfg.with_overrides({param: v, **(extra_overrides or {})})
        row = {"value": float(v), **evaluate(c, n_trials, with_drug)}
        rows.append(row)
        if progress is not None:
            progress(i, len(values), row)
    return rows
