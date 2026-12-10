"""
controller.py : commande du robot vers la cible et règle de déclenchement.

MESSAGE CENTRAL DU PROJET (plan.md, section 1)
----------------------------------------------
Le contrôleur ne voit JAMAIS la position réelle x_true. Toutes ses décisions
(direction, vitesse, libération) sont prises à partir de l'estimation x_hat
et de son incertitude P, fournies par le filtre de Kalman.

Commande (plan.md, section 6.5)
-------------------------------
Le champ est orienté de x_hat vers le point visé (aim_point, légèrement en
retrait de la rétine). La fréquence (donc la vitesse) est proportionnelle à
la distance restante, saturée à la fréquence nominale :
        f = f_nominal · min(1, distance / slow_radius)
Le robot ralentit donc en approchant, ce qui limite le dépassement.
Après la libération, le champ est coupé (le robot reste sur place).

Règles de déclenchement
-----------------------
  * Règle A (naïve)        : libérer si |x_hat - cible| < r_trigger
  * Règle B (conditionnelle): libérer si |x_hat - cible| < r_trigger
                              ET incertitude sqrt(lambda_max(P)) < sigma_max
La règle B accepte d'attendre (le robot est presque à l'arrêt, les mesures
s'accumulent et P diminue) plutôt que de libérer sur une estimation douteuse.
Lien avec l'article (III-A) : compromis faux positifs / faux négatifs, comme
les "portes logiques" multi-marqueurs qui conditionnent la libération.
"""

from __future__ import annotations

import numpy as np

from .config import ControllerConfig
from .eye import Eye
from .kalman import max_eigval_sym2x2
from .robot import Robot


class Controller:
    """Calcule la commande (direction + fréquence) et décide de la libération."""

    def __init__(self, cfg: ControllerConfig, eye: Eye, robot: Robot):
        self.cfg = cfg
        self.eye = eye
        self.robot = robot
        self.rule = cfg.rule

    # ------------------------------------------------------------- commande
    def command(self, x_hat: np.ndarray, released: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Calcule la commande à partir de l'ESTIMATION x_hat (N, 2).

        Renvoie :
          direction : vecteurs unitaires (N, 2), direction d'avance demandée
          f_cmd     : fréquences du champ tournant (N,), en Hz (0 = champ coupé)
        """
        to_aim = self.eye.aim_point - x_hat
        dist = np.linalg.norm(to_aim, axis=-1)
        direction = to_aim / np.maximum(dist, 1e-15)[:, None]
        # Loi proportionnelle saturée : pleine vitesse loin, ralentissement près du but.
        f_cmd = self.robot.f_nominal * np.minimum(1.0, dist / self.cfg.slow_radius)
        # Robot ayant déjà libéré : champ coupé, il reste sur place.
        f_cmd = np.where(released, 0.0, f_cmd)
        return direction, f_cmd

    # ------------------------------------------------- règle de déclenchement
    def should_release(self, x_hat: np.ndarray, P: np.ndarray) -> np.ndarray:
        """Applique la règle A ou B. Renvoie un booléen par essai (N,)."""
        close_enough = self.eye.distance_to_target(x_hat) < self.cfg.r_trigger
        if self.rule == "A":
            return close_enough
        # Règle B : on exige en plus une incertitude suffisamment faible.
        sigma = np.sqrt(max_eigval_sym2x2(P))
        return close_enough & (sigma < self.cfg.sigma_max)
