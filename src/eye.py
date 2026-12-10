"""
eye.py : géométrie de l'œil (coupe 2D du vitré), cible, rétine, paroi.

Modèle (plan.md, sections 2 et 3)
---------------------------------
- Le vitré est un disque de rayon R_eye centré sur l'origine.
- Repère : l'axe x est l'axe optique. L'avant de l'œil (cornée, cristallin)
  est du côté x > 0, le fond de l'œil (rétine, macula) du côté x < 0.
- La cible est la macula : le point de la paroi au pôle postérieur (-R, 0),
  entourée d'une zone cible de rayon r_target.
- La rétine tapisse la paroi jusqu'à `retina_half_angle_deg` du pôle
  postérieur. Au-delà (vers l'avant) la paroi n'est pas de la rétine.

Toutes les fonctions sont VECTORISÉES : elles acceptent un tableau de positions
de forme (N, 2) (N essais Monte Carlo simultanés) et renvoient un tableau (N,).

Lien avec l'article : défis Sécurité (III-H) et Thérapie ciblée (II-C).
"""

from __future__ import annotations

import numpy as np

from .config import EyeConfig


def _unit(angle_from_pole_rad: float) -> np.ndarray:
    """Vecteur unitaire pointant vers la paroi, à un angle donné du pôle postérieur.

    Angle 0 -> pôle postérieur (-1, 0) ; angle pi -> pôle antérieur (+1, 0).
    """
    return np.array([-np.cos(angle_from_pole_rad), np.sin(angle_from_pole_rad)])


class Eye:
    """Géométrie de la cavité et tests associés (cible, rétine, contact, rebond)."""

    def __init__(self, cfg: EyeConfig, robot_radius: float = 0.0):
        self.cfg = cfg
        self.R = cfg.R_eye
        self.r_target = cfg.r_target
        self.d_safe = cfg.d_safe
        # Le centre du robot ne peut pas s'approcher de la paroi à moins de son rayon.
        self.robot_radius = robot_radius
        self.retina_half_angle = np.deg2rad(cfg.retina_half_angle_deg)

        # --- Points remarquables -------------------------------------------
        # Cible : la macula, sur la paroi au pôle postérieur.
        self.target_point = self.R * _unit(0.0)               # (-R, 0)
        # Normale rentrante au niveau de la cible (de la paroi vers le centre).
        self.target_normal = -_unit(0.0)                       # (+1, 0)
        # Point visé par le contrôleur : légèrement en retrait de la rétine
        # (aim_standoff) pour ne pas venir heurter la paroi.
        self.aim_point = self.target_point + cfg.aim_standoff * self.target_normal
        # Point d'injection : à l'avant de l'œil, à start_depth sous la paroi.
        start_dir = _unit(np.deg2rad(cfg.start_angle_deg))
        self.start_point = (self.R - cfg.start_depth) * start_dir

    # ------------------------------------------------------------------ mesures
    def distance_to_wall(self, x: np.ndarray) -> np.ndarray:
        """Distance (m) entre chaque position et la paroi : R - |x|."""
        return self.R - np.linalg.norm(x, axis=-1)

    def distance_to_target(self, x: np.ndarray) -> np.ndarray:
        """Distance (m) entre chaque position et le centre de la cible."""
        return np.linalg.norm(x - self.target_point, axis=-1)

    def angle_from_pole(self, x: np.ndarray) -> np.ndarray:
        """Angle (rad) entre la direction de x et le pôle postérieur.

        0 = en face de la macula, pi = à l'avant de l'œil.
        """
        x = np.atleast_2d(x)
        return np.arctan2(np.abs(x[..., 1]), -x[..., 0])

    # ------------------------------------------------------------------- zones
    def in_target_zone(self, x: np.ndarray) -> np.ndarray:
        """Vrai si la position est dans le disque cible (rayon r_target)."""
        return self.distance_to_target(x) < self.r_target

    def faces_retina_off_target(self, x: np.ndarray) -> np.ndarray:
        """Vrai si le point de paroi le plus proche est de la rétine HORS cible.

        On projette radialement x sur la paroi ; ce point de paroi doit être
        dans la zone rétinienne mais à plus de r_target de la cible.
        C'est la zone à protéger (contrainte de sécurité, plan.md section 2).
        """
        x = np.atleast_2d(x)
        norm = np.linalg.norm(x, axis=-1, keepdims=True)
        wall_point = self.R * x / np.maximum(norm, 1e-15)
        on_retina = self.angle_from_pole(x) <= self.retina_half_angle
        off_target = np.linalg.norm(wall_point - self.target_point, axis=-1) > self.r_target
        return on_retina & off_target

    def distance_to_retina_off_target(self, x: np.ndarray) -> np.ndarray:
        """Distance à la rétine hors cible (inf si le robot n'est pas en face)."""
        d = self.distance_to_wall(x)
        return np.where(self.faces_retina_off_target(x), d, np.inf)

    def unsafe_contact(self, x: np.ndarray) -> np.ndarray:
        """Vrai si le robot est à moins de d_safe de la rétine hors zone cible."""
        return self.distance_to_retina_off_target(x) < self.d_safe

    # ------------------------------------------------------------------ rebond
    def enforce_wall(self, x: np.ndarray) -> np.ndarray:
        """Empêche le robot de sortir de la cavité (rebond sur la paroi).

        Si le centre du robot dépasse le rayon autorisé r_max = R - a, on le
        réfléchit radialement : r -> 2·r_max - r (réflexion "miroir" de la
        marche aléatoire, classique pour un domaine borné).
        """
        r_max = self.R - self.robot_radius
        r = np.linalg.norm(x, axis=-1, keepdims=True)
        outside = r > r_max
        if not np.any(outside):
            return x
        r_new = np.where(outside, 2.0 * r_max - r, r)
        # Garde-fou : un très grand pas pourrait renvoyer de l'autre côté du centre.
        r_new = np.clip(r_new, 0.0, r_max)
        return x * (r_new / np.maximum(r, 1e-15))
