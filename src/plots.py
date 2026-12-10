"""
plots.py : toutes les figures et l'animation du projet.

Principe : chaque fonction DESSINE dans un axe matplotlib (`ax`) qu'on lui
passe. Elle ne crée pas de figure et n'appelle jamais plt.show(). Ainsi les
mêmes fonctions servent aux expériences (figures enregistrées en PNG), à la
démo interactive (figure avec curseurs) et au plan B (GIF pré-calculé).

Convention d'affichage : positions en millimètres, vitesses en µm/s.
Couleurs fixes pour ne jamais confondre :
    vérité x_true -> noir, estimation x_hat -> bleu, mesures -> gris clair.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation
from matplotlib.colors import LogNorm
from matplotlib.patches import Circle, Wedge

from .drug import DrugModel
from .eye import Eye
from .simulation import History

MM = 1e3      # m -> mm
UM = 1e6      # m -> µm

COLOR_TRUE = "black"
COLOR_HAT = "tab:blue"
COLOR_MEAS = "0.6"
COLOR_TARGET = "tab:green"
COLOR_RETINA = "tab:red"
COLOR_RULE = {"A": "tab:orange", "B": "tab:purple"}


# -----------------------------------------------------------------------------
# Géométrie
# -----------------------------------------------------------------------------
def draw_eye(ax, eye: Eye, show_labels: bool = True) -> None:
    """Dessine la cavité, la rétine, la zone cible, le point d'injection et le but."""
    R = eye.R * MM
    ax.add_patch(Circle((0, 0), R, fill=False, lw=1.5, color="0.3"))
    # Rétine : arc de paroi autour du pôle postérieur (angle 180° dans le repère usuel).
    half = np.rad2deg(eye.retina_half_angle)
    ax.add_patch(Wedge((0, 0), R, 180 - half, 180 + half, width=0.25,
                       color=COLOR_RETINA, alpha=0.35, label="rétine" if show_labels else None))
    # Zone cible (macula)
    tp = eye.target_point * MM
    ax.add_patch(Circle(tp, eye.r_target * MM, color=COLOR_TARGET, alpha=0.3,
                        label="zone cible" if show_labels else None))
    ax.plot(*eye.start_point * MM, "s", color="0.2", ms=6,
            label="injection" if show_labels else None)
    ax.plot(*eye.aim_point * MM, "+", color=COLOR_TARGET, ms=10, mew=2)
    ax.set_aspect("equal")
    ax.set_xlim(-R * 1.08, R * 1.08)
    ax.set_ylim(-R * 1.08, R * 1.08)
    ax.set_xlabel("x (mm)  [fond de l'œil ←   → avant]")
    ax.set_ylabel("y (mm)")


def plot_trajectory(ax, eye: Eye, hist: History, trial: int = 0,
                    t_release: float | None = None, zoom: bool = False,
                    legend: bool = True) -> None:
    """Trajectoire réelle, estimée et mesures d'un essai, sur le schéma de l'œil."""
    draw_eye(ax, eye)
    ax.plot(*(hist.x_true[:, trial].T * MM), color=COLOR_TRUE, lw=1.2, label="position réelle x_true")
    ax.plot(*(hist.x_hat[:, trial].T * MM), color=COLOR_HAT, lw=1.0, ls="--",
            label="estimation x_hat")
    if len(hist.z):
        ax.plot(*(hist.z[:, trial].T * MM), ".", color=COLOR_MEAS, ms=3, label="mesures z")
    if t_release is not None and np.isfinite(t_release):
        i = int(np.searchsorted(hist.t, t_release))
        i = min(i, len(hist.t) - 1)
        ax.plot(*(hist.x_true[i, trial] * MM), "*", color="gold", mec="k", ms=14,
                label="libération (réelle)")
    if zoom:
        zoom_on_target(ax, eye)
    if legend:
        ax.legend(loc="upper right", fontsize=8)


# -----------------------------------------------------------------------------
# Expériences de physique
# -----------------------------------------------------------------------------
def plot_msd(ax, t: np.ndarray, msd_sim: np.ndarray, D: float, label: str = "") -> None:
    """MSD simulée (points) et théorie 4·D·t (trait), en µm²."""
    line, = ax.plot(t, msd_sim * UM**2, "o", ms=3, label=f"simulation {label}")
    ax.plot(t, 4 * D * t * UM**2, "-", color=line.get_color(), lw=1, label=f"4Dt {label}")
    ax.set_xlabel("temps (s)")
    ax.set_ylabel("MSD (µm²)")


def plot_stepout(ax, f: np.ndarray, v_analytic: np.ndarray, f_so: float,
                 f_num: np.ndarray | None = None, v_numeric: np.ndarray | None = None,
                 label: str = "") -> None:
    """Vitesse de nage en fonction de la fréquence du champ (courbe de décrochage).

    Trait : formule analytique ; points (optionnels) : intégration numérique
    aux fréquences f_num ; pointillé vertical : fréquence de décrochage f_so.
    """
    line, = ax.plot(f, v_analytic * UM, "-", label=label)
    if v_numeric is not None and f_num is not None:
        ax.plot(f_num, v_numeric * UM, "o", ms=3, color=line.get_color())
    ax.axvline(f_so, color=line.get_color(), ls=":", lw=1)
    ax.set_xlabel("fréquence du champ tournant (Hz)")
    ax.set_ylabel("vitesse moyenne (µm/s)")


def plot_estimation(ax, hist: History, trial: int = 0, t_release: float | None = None) -> None:
    """Erreur d'estimation dans le temps, comparée à l'incertitude du filtre et aux mesures."""
    err = np.linalg.norm(hist.x_hat[:, trial] - hist.x_true[:, trial], axis=-1)
    ax.plot(hist.t, err * UM, color=COLOR_HAT, lw=1, label="erreur |x_hat - x_true|")
    # Pour une erreur 2D, |e| < 2.45 sigma dans 95 % des cas (loi du chi² à 2 ddl).
    ax.fill_between(hist.t, 0, 2.45 * hist.sigma[:, trial] * UM, color=COLOR_HAT, alpha=0.15,
                    label="enveloppe 95 % du filtre")
    if len(hist.z):
        idx = np.clip(np.searchsorted(hist.t, hist.t_meas), 0, len(hist.t) - 1)
        meas_err = np.linalg.norm(hist.z[:, trial] - hist.x_true[idx, trial], axis=-1)
        ax.plot(hist.t_meas, meas_err * UM, ".", color=COLOR_MEAS, ms=3, label="erreur mesure brute")
    if t_release is not None and np.isfinite(t_release):
        ax.axvline(t_release, color="gold", lw=2, label="libération")
    ax.set_xlabel("temps (s)")
    ax.set_ylabel("erreur (µm)")
    ax.legend(fontsize=8, loc="upper right")


def plot_concentration(ax, drug: DrugModel, c_map: np.ndarray, eye: Eye,
                       zoom: bool = True, colorbar: bool = True):
    """Carte de concentration finale (échelle log), avec la cible et la rétine."""
    data = np.where(c_map > 0, c_map, np.nan)
    vmax = np.nanmax(data) if np.isfinite(np.nanmax(data)) else 1.0
    im = ax.imshow(data, origin="lower", extent=np.array(drug.extent) * MM,
                   norm=LogNorm(vmin=vmax * 1e-4, vmax=vmax), cmap="magma")
    draw_eye(ax, eye, show_labels=False)
    if zoom:
        zoom_on_target(ax, eye)
    if colorbar:
        plt.colorbar(im, ax=ax, label="concentration (fraction de M0 / m²)")
    ax.set_title("Médicament après diffusion")
    return im


def plot_sweep(ax, x: np.ndarray, y: np.ndarray, yerr: np.ndarray | None = None,
               label: str = "", color: str | None = None, xlog: bool = False) -> None:
    """Courbe de balayage Monte Carlo avec barres d'erreur."""
    ax.errorbar(x, y, yerr=yerr, marker="o", ms=4, capsize=3, label=label, color=color)
    if xlog:
        ax.set_xscale("log")
        # Bornes explicites : sinon l'échelle log s'étend parfois très loin.
        x = np.asarray(x, dtype=float)
        ax.set_xlim(x.min() / 1.4, x.max() * 1.4)
    ax.grid(alpha=0.3)


# -----------------------------------------------------------------------------
# Animation
# -----------------------------------------------------------------------------
def zoom_on_target(ax, eye: Eye) -> None:
    """Cadre l'axe sur la zone cible (macula)."""
    tp = eye.target_point * MM
    w = 4 * eye.r_target * MM
    ax.set_xlim(tp[0] - 0.3 * w, tp[0] + w)
    ax.set_ylim(tp[1] - w / 1.6, tp[1] + w / 1.6)


def animate_mission(fig, axes, eye: Eye, hist: History, trial: int = 0,
                    t_release: float | None = None, n_frames: int = 200,
                    interval_ms: int = 30, on_finish=None) -> FuncAnimation:
    """Anime une mission : robot réel (noir), estimation (bleu) + cercle d'incertitude.

    axes      : un axe, ou une liste d'axes animés en parallèle (ex. vue
                d'ensemble + zoom sur la cible). Le texte d'état est affiché
                dans le premier. Les axes doivent déjà contenir le dessin de
                l'œil (draw_eye) et leur cadrage.
    on_finish : fonction appelée (sans argument) à la dernière image, par
                exemple pour afficher la carte de dose dans la démo.

    Le cercle bleu a un rayon de 2,45 sigma (région de confiance à 95 %).
    On sous-échantillonne pour obtenir environ n_frames images.
    """
    axes = list(axes) if isinstance(axes, (list, tuple, np.ndarray)) else [axes]
    stride = max(1, len(hist.t) // n_frames)
    frames = list(range(0, len(hist.t), stride))
    if frames[-1] != len(hist.t) - 1:
        frames.append(len(hist.t) - 1)
    has_release = t_release is not None and np.isfinite(t_release)

    # Un jeu d'"artistes" (objets graphiques mis à jour) par axe
    artists = []
    for ax in axes:
        a = {
            "trail_true": ax.plot([], [], color=COLOR_TRUE, lw=1)[0],
            "trail_hat": ax.plot([], [], color=COLOR_HAT, lw=1, ls="--")[0],
            "dot_true": ax.plot([], [], "o", color=COLOR_TRUE, ms=6, label="robot réel")[0],
            "dot_hat": ax.plot([], [], "o", color=COLOR_HAT, ms=5, label="estimation")[0],
            "meas": ax.plot([], [], ".", color=COLOR_MEAS, ms=4, label="mesures")[0],
            "unc": ax.add_patch(Circle((0, 0), 0, fill=False, color=COLOR_HAT, lw=1)),
            "star": ax.plot([], [], "*", color="gold", mec="k", ms=16)[0],
        }
        artists.append(a)
    axes[0].legend(loc="upper right", fontsize=8)
    text = axes[0].text(0.02, 0.97, "", transform=axes[0].transAxes, va="top", fontsize=9,
                        family="monospace", bbox=dict(fc="white", alpha=0.85, ec="0.8"))

    def update(i):
        xt = hist.x_true[: i + 1, trial] * MM
        xh = hist.x_hat[: i + 1, trial] * MM
        n_meas = np.searchsorted(hist.t_meas, hist.t[i], side="right")
        z = hist.z[max(0, n_meas - 15):n_meas, trial] * MM     # 15 dernières mesures
        released = has_release and hist.t[i] >= t_release
        for a in artists:
            a["trail_true"].set_data(xt[:, 0], xt[:, 1])
            a["trail_hat"].set_data(xh[:, 0], xh[:, 1])
            a["dot_true"].set_data([xt[-1, 0]], [xt[-1, 1]])
            a["dot_hat"].set_data([xh[-1, 0]], [xh[-1, 1]])
            a["unc"].center = (xh[-1, 0], xh[-1, 1])
            a["unc"].set_radius(2.45 * hist.sigma[i, trial] * MM)
            if len(z):
                a["meas"].set_data(z[:, 0], z[:, 1])
            if released:
                a["star"].set_data([xt[-1, 0]], [xt[-1, 1]])
        err = np.linalg.norm(hist.x_hat[i, trial] - hist.x_true[i, trial]) * UM
        text.set_text(f"t      = {hist.t[i]:6.1f} s\n"
                      f"erreur = {err:6.0f} µm\n"
                      f"sigma  = {hist.sigma[i, trial] * UM:6.0f} µm"
                      + ("\nLIBÉRATION !" if released else ""))
        if i == frames[-1] and on_finish is not None:
            on_finish()
        return []

    return FuncAnimation(fig, update, frames=frames, interval=interval_ms, blit=False, repeat=False)


# -----------------------------------------------------------------------------
def save_figure(fig, path: str | Path, dpi: int = 150) -> Path:
    """Enregistre une figure (crée le dossier si besoin) et renvoie le chemin."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=dpi, bbox_inches="tight")
    return path
