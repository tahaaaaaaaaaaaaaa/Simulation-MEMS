"""
robot.py : dynamique suramortie du robot, agitation brownienne, décrochage.

Physique à bas Reynolds (plan.md, sections 6.1 à 6.3 ; Purcell 1977)
--------------------------------------------------------------------
À l'échelle du micromètre, la viscosité domine complètement l'inertie
(nombre de Reynolds Re = rho·v·a/eta ~ 1e-5). Conséquences :

1. Pas d'inertie : la vitesse est PROPORTIONNELLE à la force, à chaque
   instant (dynamique "suramortie") :  v = F / xi,  xi = 6·pi·eta·a  (Stokes).
   Si on coupe le champ, le robot s'arrête instantanément.

2. Agitation brownienne : les chocs des molécules du fluide font diffuser le
   robot avec le coefficient de Stokes-Einstein  D = k_B·T / (6·pi·eta·a).
   Sur un pas dt, le déplacement aléatoire sur chaque axe vaut
   sqrt(2·D·dt)·N(0,1).

3. Propulsion magnétique : le robot avance de `pitch` à chaque tour de
   rotation. Sa vitesse est donc v = pitch · f_moy, où f_moy est la fréquence
   de rotation effective donnée par le modèle de décrochage (field.py).

Bruit d'actionnement (choix de modélisation [M])
------------------------------------------------
Pour un robot de 10 µm dans un fluide visqueux, le Brownien est minuscule
(quelques dizaines de nanomètres par seconde). En pratique, ce qui écarte le
robot de sa trajectoire prévue, ce sont les imperfections : milieu
hétérogène (le vitré est un gel fibreux), champ imparfait, forme du robot...
On les représente par une diffusion supplémentaire D_act, proportionnelle au
carré de la vitesse commandée (pas de propulsion => pas de bruit de
propulsion). C'est ce bruit qui rend la localisation indispensable.

Le même calcul de variance (`process_noise_var`) sert au robot ET au filtre
de Kalman : le filtre connaît donc exactement le modèle de bruit (cas idéal).
"""

from __future__ import annotations

import numpy as np

from .config import FieldConfig, FluidConfig, RobotConfig
from .field import mean_rotation_frequency, step_out_frequency

K_B = 1.380649e-23  # constante de Boltzmann (J/K)


# -----------------------------------------------------------------------------
# Formules physiques élémentaires (fonctions pures, faciles à tester)
# -----------------------------------------------------------------------------
def stokes_drag(eta: float, a: float) -> float:
    """Coefficient de traînée en translation d'une sphère : xi = 6·pi·eta·a (N·s/m)."""
    return 6.0 * np.pi * eta * a


def rotational_drag(eta: float, a: float) -> float:
    """Coefficient de traînée en rotation d'une sphère : xi_r = 8·pi·eta·a³ (N·m·s)."""
    return 8.0 * np.pi * eta * a**3


def diffusion_coefficient(T: float, eta: float, a: float) -> float:
    """Coefficient de diffusion brownienne (Stokes-Einstein), en m²/s."""
    return K_B * T / stokes_drag(eta, a)


def reynolds_number(rho: float, v: float, a: float, eta: float) -> float:
    """Nombre de Reynolds Re = rho·v·a / eta (sans dimension).

    Re << 1 justifie d'ignorer l'inertie (plan.md, section 6.1).
    """
    return rho * v * a / eta


def brownian_trajectories(n: int, n_steps: int, dt: float, D: float,
                          rng: np.random.Generator) -> np.ndarray:
    """Marches aléatoires 2D libres (sans paroi ni commande), départ en (0, 0).

    Renvoie un tableau (n_steps + 1, n, 2). Sert à vérifier MSD(t) = 4·D·t.
    """
    steps = np.sqrt(2.0 * D * dt) * rng.standard_normal((n_steps, n, 2))
    traj = np.concatenate([np.zeros((1, n, 2)), np.cumsum(steps, axis=0)], axis=0)
    return traj


# -----------------------------------------------------------------------------
# Le robot
# -----------------------------------------------------------------------------
class Robot:
    """Microrobot sphérique magnétique, propulsé par un champ tournant."""

    def __init__(self, robot_cfg: RobotConfig, fluid_cfg: FluidConfig, field_cfg: FieldConfig):
        self.a = robot_cfg.a
        self.brownian = robot_cfg.brownian
        self.D_act = robot_cfg.actuation_diffusivity
        self.pitch = field_cfg.pitch
        self.freq_ratio = field_cfg.freq_ratio

        # --- Traînées et diffusion -----------------------------------------
        self.xi = stokes_drag(fluid_cfg.eta, self.a)
        self.xi_r = rotational_drag(fluid_cfg.eta, self.a)
        self.D = diffusion_coefficient(fluid_cfg.T, fluid_cfg.eta, self.a) if self.brownian else 0.0

        # --- Magnétisme ----------------------------------------------------
        # Moment magnétique = aimantation x volume de matériau magnétique.
        volume = 4.0 / 3.0 * np.pi * self.a**3
        self.m = field_cfg.magnetization * field_cfg.magnetic_fraction * volume
        self.B = field_cfg.B
        self.f_so = step_out_frequency(self.m, self.B, self.xi_r)

        # Vitesse maximale en régime synchrone (atteinte à f = f_so) : elle sert
        # d'échelle pour le bruit d'actionnement.
        self.v_max = self.pitch * self.f_so
        # Fréquence nominale utilisée par le contrôleur à pleine vitesse.
        self.f_nominal = self.freq_ratio * self.f_so

        self.rho = fluid_cfg.rho
        self.eta = fluid_cfg.eta

    # ---------------------------------------------------------- propulsion
    def predicted_speed(self, f: np.ndarray) -> np.ndarray:
        """Vitesse que CROIT obtenir le contrôleur : il suppose le régime synchrone."""
        return self.pitch * np.asarray(f)

    def actual_speed(self, f: np.ndarray) -> np.ndarray:
        """Vitesse RÉELLE : tient compte du décrochage si f > f_so (field.py)."""
        return self.pitch * mean_rotation_frequency(f, self.f_so)

    def reynolds(self, v: float | None = None) -> float:
        """Nombre de Reynolds à la vitesse v (par défaut la vitesse maximale)."""
        return reynolds_number(self.rho, self.v_max if v is None else v, self.a, self.eta)

    # ------------------------------------------------------- bruit et pas
    def process_noise_var(self, speed: np.ndarray, dt: float) -> np.ndarray:
        """Variance (m², par axe) du déplacement aléatoire sur un pas dt.

        = Brownien (2·D·dt) + actionnement (2·D_act·dt·(v/v_max)²).
        speed : vitesse commandée, tableau (N,). Renvoie un tableau (N,).
        Partagée avec le filtre de Kalman (matrice Q).
        """
        speed = np.asarray(speed, dtype=float)
        return 2.0 * self.D * dt + 2.0 * self.D_act * dt * (speed / self.v_max) ** 2

    def step(self, x_true: np.ndarray, velocity: np.ndarray, dt: float,
             rng: np.random.Generator) -> np.ndarray:
        """Fait avancer la position RÉELLE d'un pas de temps (schéma d'Euler-Maruyama).

        x_true   : positions réelles (N, 2)
        velocity : vitesses réelles de propulsion (N, 2)
        Le rebond sur la paroi est appliqué ensuite par Eye.enforce_wall.
        """
        speed = np.linalg.norm(velocity, axis=-1)
        std = np.sqrt(self.process_noise_var(speed, dt))[:, None]
        noise = std * rng.standard_normal(x_true.shape)
        return x_true + velocity * dt + noise
