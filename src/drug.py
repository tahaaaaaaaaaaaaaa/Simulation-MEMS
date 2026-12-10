"""
drug.py : libération du médicament, diffusion dans le vitré, calcul des doses.

Modèle (plan.md, section 6.6 ; article section II-C "Thérapie ciblée")
----------------------------------------------------------------------
1. Libération du premier ordre à partir de l'instant de déclenchement :
        M_libérée(t) = M0 · (1 - exp(-k_rel · t))
   (temps caractéristique 1/k_rel).

2. Diffusion 2D dans la cavité (équation de la chaleur) :
        dc/dt = D_drug · laplacien(c) + source
   résolue par différences finies explicites sur une grille carrée de pas dx.
   Seules les cellules dont le centre est dans le disque appartiennent au
   domaine. Les échanges ne se font qu'entre deux cellules du domaine : la
   paroi est imperméable (flux nul) et la masse totale est EXACTEMENT
   conservée (test de validation, plan.md section 9).
   Stabilité du schéma explicite : dt <= dx² / (4·D_drug).

3. Doses (intégrale dans le temps de la masse présente dans une zone) :
   * dose cible      : dans le disque cible (rayon r_target autour de la macula) ;
   * dose hors cible : dans une bande de largeur retina_band le long de la
     rétine, HORS du disque cible (là où le médicament est inutile, voire nocif).
   M0 étant normalisée à 1, une dose s'exprime en "fraction de la masse x s".

Vectorisé sur les essais (traités par paquets pour limiter la mémoire).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .config import DrugConfig
from .eye import Eye


@dataclass
class DoseResult:
    """Résultats de la phase "agir" pour N essais."""

    dose_target: np.ndarray        # (N,) dose dans la zone cible (fraction·s)
    dose_retina_off: np.ndarray    # (N,) dose près de la rétine hors cible (fraction·s)
    final_fraction_target: np.ndarray  # (N,) fraction de M0 dans la cible à la fin
    final_mass: np.ndarray         # (N,) masse totale à la fin (doit valoir M_libérée)
    released_mass: float           # masse libérée à la fin (identique pour tous)
    c_final_first: np.ndarray | None = None  # carte finale du 1er essai ayant libéré

    @property
    def selectivity(self) -> np.ndarray:
        """Rapport dose cible / dose hors cible (grand = bien ciblé)."""
        return self.dose_target / np.maximum(self.dose_retina_off, 1e-30)


class DrugModel:
    """Grille de diffusion couvrant l'œil, et calcul des doses."""

    def __init__(self, cfg: DrugConfig, eye: Eye):
        self.cfg = cfg
        self.eye = eye
        R = eye.R
        dx = cfg.dx

        # --- Grille : centres des cellules couvrant le carré [-R, R]² -------
        n = int(np.ceil(2 * R / dx))
        self.x_centers = -R + dx * (np.arange(n) + 0.5)
        self.extent = (-R, -R + n * dx, -R, -R + n * dx)  # pour imshow
        X, Y = np.meshgrid(self.x_centers, self.x_centers)  # Y = lignes, X = colonnes
        pts = np.stack([X, Y], axis=-1)

        # --- Masques des zones -------------------------------------------------
        self.inside = np.hypot(X, Y) < R
        self.target_mask = self.inside & (eye.distance_to_target(pts.reshape(-1, 2))
                                          .reshape(X.shape) < eye.r_target)
        near_wall = self.inside & (R - np.hypot(X, Y) < cfg.retina_band)
        on_retina = eye.angle_from_pole(pts.reshape(-1, 2)).reshape(X.shape) <= eye.retina_half_angle
        self.retina_off_mask = near_wall & on_retina & ~self.target_mask

        # --- Pas de temps stable ----------------------------------------------
        dt_stable = dx**2 / (4.0 * cfg.D_drug)
        # On prend 80 % de la limite, et pas plus que 1/5 du temps de libération
        # pour bien résoudre la cinétique.
        self.dt = min(0.8 * dt_stable, 0.2 / cfg.k_rel)
        self.n_steps = int(np.ceil(cfg.duration / self.dt))

    # --------------------------------------------------------------------------
    def released_mass(self, t: float | np.ndarray) -> np.ndarray:
        """Masse libérée à l'instant t après le déclenchement : M0·(1 - exp(-k·t))."""
        return self.cfg.M0 * (1.0 - np.exp(-self.cfg.k_rel * np.asarray(t)))

    def _laplacian(self, c: np.ndarray, pair_x: np.ndarray, pair_y: np.ndarray) -> np.ndarray:
        """Laplacien discret à flux nul sur la paroi, pour une pile (N, ny, nx).

        On calcule le flux entre chaque paire de cellules voisines (pair_x,
        pair_y = vrai si les deux cellules sont dans le domaine) ; il est
        ajouté à l'une et retiré à l'autre : la somme totale est inchangée.
        """
        lap = np.zeros_like(c)
        flux_x = (c[..., :, 1:] - c[..., :, :-1]) * pair_x
        lap[..., :, :-1] += flux_x
        lap[..., :, 1:] -= flux_x
        flux_y = (c[..., 1:, :] - c[..., :-1, :]) * pair_y
        lap[..., :-1, :] += flux_y
        lap[..., 1:, :] -= flux_y
        return lap / self.cfg.dx**2

    def _window(self, positions: np.ndarray) -> tuple[slice, slice]:
        """Fenêtre de calcul (lignes, colonnes) entourant toutes les libérations.

        Le médicament ne diffuse que sur une longueur L = sqrt(2·D·durée)
        (~0,6 mm avec les valeurs par défaut). Simuler tout l'œil serait du
        gaspillage : on se limite à une fenêtre de marge 6·L autour des
        points de libération. Le bord de la fenêtre est traité comme une paroi
        imperméable : la masse reste exactement conservée, et la quantité qui
        atteindrait ce bord est négligeable (queue de gaussienne à 6 L).
        """
        L = np.sqrt(2.0 * self.cfg.D_drug * self.cfg.duration)
        margin = 6.0 * L + 2.0 * self.cfg.dx
        lo = positions.min(axis=0) - margin
        hi = positions.max(axis=0) + margin
        n = len(self.x_centers)
        to_idx = lambda v: int(np.clip(np.floor((v + self.eye.R) / self.cfg.dx), 0, n))
        cols = slice(to_idx(lo[0]), max(to_idx(hi[0]) + 1, to_idx(lo[0]) + 1))
        rows = slice(to_idx(lo[1]), max(to_idx(hi[1]) + 1, to_idx(lo[1]) + 1))
        return rows, cols

    def _cell_index(self, positions: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Indices (ligne, colonne) de la cellule du domaine la plus proche de chaque position."""
        dx = self.cfg.dx
        col = np.clip(((positions[:, 0] + self.eye.R) / dx).astype(int), 0, len(self.x_centers) - 1)
        row = np.clip(((positions[:, 1] + self.eye.R) / dx).astype(int), 0, len(self.x_centers) - 1)
        # Si la cellule tombe hors du domaine (robot collé à la paroi), on
        # recule d'une cellule vers le centre jusqu'à entrer dans le domaine.
        for i in np.where(~self.inside[row, col])[0]:
            p = positions[i].copy()
            while not self.inside[row[i], col[i]]:
                p *= 1.0 - dx / self.eye.R
                col[i] = int((p[0] + self.eye.R) / dx)
                row[i] = int((p[1] + self.eye.R) / dx)
        return row, col

    # --------------------------------------------------------------------------
    def simulate(self, release_positions: np.ndarray, released: np.ndarray,
                 batch_size: int = 50, keep_first_map: bool = True) -> DoseResult:
        """Simule la libération et la diffusion pour N essais.

        release_positions : positions RÉELLES du robot au moment de la libération (N, 2)
        released          : booléen (N,), False si le robot n'a jamais libéré
                            (mission échouée) : sa dose est alors nulle.
        """
        n = release_positions.shape[0]
        out_target = np.zeros(n)
        out_off = np.zeros(n)
        out_frac = np.zeros(n)
        out_mass = np.zeros(n)
        c_first = None
        cell_area = self.cfg.dx**2

        idx = np.where(released)[0]
        if len(idx) == 0:
            return DoseResult(out_target, out_off, out_frac, out_mass,
                              float(self.released_mass(self.n_steps * self.dt)), None)

        # Fenêtre de calcul commune à tous les essais (voir _window)
        wr, wc = self._window(release_positions[idx])
        inside = self.inside[wr, wc]
        target_mask = self.target_mask[wr, wc]
        off_mask = self.retina_off_mask[wr, wc]
        # Paires de cellules voisines toutes deux dans le domaine (flux autorisé)
        pair_x = inside[:, 1:] & inside[:, :-1]
        pair_y = inside[1:, :] & inside[:-1, :]

        for start in range(0, len(idx), batch_size):
            batch = idx[start:start + batch_size]
            rows, cols = self._cell_index(release_positions[batch])
            rows, cols = rows - wr.start, cols - wc.start   # indices dans la fenêtre
            b = len(batch)
            c = np.zeros((b, *inside.shape))   # concentration (masse / m²)
            dose_t = np.zeros(b)
            dose_o = np.zeros(b)
            for k in range(self.n_steps):
                t0, t1 = k * self.dt, (k + 1) * self.dt
                # 1) Source : masse libérée pendant ce pas, déposée dans la cellule du robot.
                dm = self.released_mass(t1) - self.released_mass(t0)
                c[np.arange(b), rows, cols] += dm / cell_area
                # 2) Diffusion (Euler explicite).
                c += self.cfg.D_drug * self.dt * self._laplacian(c, pair_x, pair_y)
                # 3) Accumulation des doses (masse dans la zone x durée du pas).
                dose_t += c[:, target_mask].sum(axis=1) * cell_area * self.dt
                dose_o += c[:, off_mask].sum(axis=1) * cell_area * self.dt
            out_target[batch] = dose_t
            out_off[batch] = dose_o
            out_frac[batch] = c[:, target_mask].sum(axis=1) * cell_area / self.cfg.M0
            out_mass[batch] = c.sum(axis=(1, 2)) * cell_area
            if keep_first_map and c_first is None:
                # On replace la fenêtre dans la grille complète pour l'affichage.
                full = np.zeros(self.inside.shape)
                full[wr, wc] = c[0]
                c_first = np.where(self.inside, full, np.nan)

        return DoseResult(
            dose_target=out_target,
            dose_retina_off=out_off,
            final_fraction_target=out_frac,
            final_mass=out_mass,
            released_mass=float(self.released_mass(self.n_steps * self.dt)),
            c_final_first=c_first,
        )
