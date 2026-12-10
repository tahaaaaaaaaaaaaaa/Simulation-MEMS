"""
sensor.py : capteur de position bruité et lent.

Modèle (plan.md, section 6.4 ; article section III-F "Localisation")
--------------------------------------------------------------------
Les systèmes d'imagerie médicale (fluoroscopie, OCT, IRM, ultrasons...) ne
donnent la position du robot que :
  * à cadence faible : une mesure toutes les Ts secondes (ex. 1 à 2 images/s
    pour la fluoroscopie, d'après l'article) ;
  * avec un bruit : z_k = x_true + bruit gaussien d'écart-type sigma_meas,
    indépendant sur chaque axe et d'une mesure à l'autre (hypothèse n°5).

Entre deux mesures, le contrôleur est "aveugle" : il doit se fier à la
prédiction du filtre de Kalman.
"""

from __future__ import annotations

import numpy as np

from .config import SensorConfig


class Sensor:
    """Capteur de position 2D à cadence fixe Ts et bruit gaussien sigma_meas."""

    def __init__(self, cfg: SensorConfig, dt: float, rng: np.random.Generator):
        self.sigma = cfg.sigma_meas
        self.Ts = cfg.Ts
        self.rng = rng
        # Nombre de pas de simulation entre deux mesures (au moins 1).
        self.steps_between = max(1, int(round(cfg.Ts / dt)))
        # Matrice de covariance du bruit de mesure, utilisée par le filtre.
        # Un plancher minuscule évite une matrice singulière si sigma = 0.
        self.R = max(self.sigma, 1e-12) ** 2 * np.eye(2)

    def is_measurement_step(self, k: int) -> bool:
        """Vrai si une mesure est disponible à la fin du pas numéro k."""
        return (k + 1) % self.steps_between == 0

    def measure(self, x_true: np.ndarray) -> np.ndarray:
        """Renvoie une mesure bruitée z = x_true + N(0, sigma²) pour chaque essai."""
        return x_true + self.sigma * self.rng.standard_normal(x_true.shape)
