"""
field.py : champ magnétique tournant, couple magnétique, fréquence de décrochage.

Physique (plan.md, section 6.3 ; article section III-D "Mobilité")
------------------------------------------------------------------
Le robot porte un petit aimant de moment magnétique m (A·m²). Un champ
uniforme B (T) exerce sur lui un couple

        tau = m x B        (en 2D : tau = m·B·sin(angle entre m et B))

qui tend à aligner m sur B. On fait TOURNER le champ à la fréquence f :
le robot tourne avec lui et, grâce à sa forme hélicoïdale, avance (comme un
tire-bouchon). À bas Reynolds il n'y a pas d'inertie : le couple magnétique
est à chaque instant équilibré par le couple visqueux xi_r·(vitesse angulaire).

En notant psi le retard de phase entre le champ et le robot :

        d(psi)/dt = omega - omega_so · sin(psi),   omega_so = m·B / xi_r

(équation d'Adler). Deux régimes :
  * omega < omega_so : psi se stabilise, le robot tourne EXACTEMENT à f
    (régime synchrone) ;
  * omega > omega_so : le couple maximal (m·B) ne suffit plus, le robot
    "décroche" (step-out) : il glisse, recule par à-coups, et sa vitesse
    moyenne de rotation CHUTE :  f_moy = f - sqrt(f² - f_so²).

La vitesse de nage est donc maximale à la fréquence de décrochage
f_so = m·B / (2·pi·xi_r) : c'est le comportement "roll-off" cité dans l'article.
"""

from __future__ import annotations

import numpy as np


def magnetic_torque(m_vec: np.ndarray, B_vec: np.ndarray) -> np.ndarray:
    """Couple magnétique 2D tau = m x B (composante z), en N·m.

    m_vec, B_vec : tableaux (..., 2). Renvoie un tableau (...).
    """
    return m_vec[..., 0] * B_vec[..., 1] - m_vec[..., 1] * B_vec[..., 0]


def step_out_frequency(m: float, B: float, xi_r: float) -> float:
    """Fréquence de décrochage f_so = m·B / (2·pi·xi_r), en Hz.

    m    : moment magnétique (A·m²)
    B    : amplitude du champ (T)
    xi_r : coefficient de traînée en rotation (N·m·s), voir robot.py
    """
    return m * B / (2.0 * np.pi * xi_r)


def mean_rotation_frequency(f: np.ndarray | float, f_so: float) -> np.ndarray:
    """Fréquence moyenne de rotation du robot pour un champ tournant à f (Hz).

    Solution analytique de l'équation d'Adler :
        f_moy = f                     si f <= f_so  (synchrone)
        f_moy = f - sqrt(f² - f_so²)  si f >  f_so  (décroché)
    """
    f = np.asarray(f, dtype=float)
    slip = np.sqrt(np.maximum(f**2 - f_so**2, 0.0))
    return np.where(np.abs(f) <= f_so, f, f - np.sign(f) * slip)


def simulate_rotation(f: np.ndarray, f_so: float, n_periods: float = 40.0,
                      steps_per_period: int = 200) -> np.ndarray:
    """Intègre numériquement l'équation d'Adler pour vérifier la formule analytique.

    Pour chaque fréquence de champ f (tableau), on intègre le retard de phase
    psi(t) par Euler explicite et on mesure la vitesse moyenne de rotation du
    robot : omega_robot = omega - d(psi)/dt.

    Renvoie la fréquence moyenne de rotation du robot (Hz), même forme que f.
    Utilisé par experiments/exp2_stepout.py et tests/test_field.py.
    """
    f = np.atleast_1d(np.asarray(f, dtype=float))
    omega = 2.0 * np.pi * f
    omega_so = 2.0 * np.pi * f_so
    # Pas de temps commun : assez fin pour la fréquence la plus rapide
    # (champ ou décrochage).
    f_fast = max(np.max(np.abs(f)), f_so)
    dt = 1.0 / (f_fast * steps_per_period)
    # Durée : n_periods périodes de la fréquence la plus lente (bornée par
    # 5 % de f_so pour ne pas intégrer indéfiniment quand f -> 0).
    nonzero = np.abs(f[f != 0])
    f_slow = max(nonzero.min() if nonzero.size else f_so, 0.05 * f_so)
    t_end = n_periods / f_slow
    n_steps = int(np.ceil(t_end / dt))

    psi = np.zeros_like(f)
    # On ignore le premier quart du temps (régime transitoire) pour la moyenne.
    n_skip = n_steps // 4
    psi_at_skip = psi.copy()
    for k in range(n_steps):
        psi = psi + dt * (omega - omega_so * np.sin(psi))
        if k == n_skip - 1:
            psi_at_skip = psi.copy()
    # Retard de phase accumulé pendant la phase "établie"
    dpsi_dt = (psi - psi_at_skip) / ((n_steps - n_skip) * dt)
    return (omega - dpsi_dt) / (2.0 * np.pi)


class RotatingField:
    """Champ tournant d'amplitude B, supposé parfaitement contrôlable (hypothèse n°3).

    Le contrôleur choisit à chaque pas la DIRECTION d'avance (orientation de
    l'axe de rotation) et la FRÉQUENCE f. On ne modélise pas les bobines.
    """

    def __init__(self, B: float):
        self.B = B

    def vector(self, f: float, t: float) -> np.ndarray:
        """Vecteur champ (2D) à l'instant t pour une rotation à la fréquence f."""
        phase = 2.0 * np.pi * f * t
        return self.B * np.array([np.cos(phase), np.sin(phase)])
