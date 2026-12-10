"""
figures.py : figures Plotly de l'interface web.

Pourquoi Plotly (et pas matplotlib comme dans src/plots.py) ?
  * les figures sont interactives dans le navigateur (zoom, survol des points) ;
  * l'animation de mission est jouée par le NAVIGATEUR (boutons lecture /
    pause + curseur de temps) : elle reste fluide pendant la présentation et
    ne sollicite pas Python image par image.

Règle : ce module ne fait AUCUN calcul physique. Il reçoit des résultats déjà
calculés (via core.py) et les met en forme. Mêmes conventions que src/plots.py :
positions en mm, noir = réel (x_true), bleu = estimé (x_hat), gris = mesures.
"""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.drug import DrugModel
from src.eye import Eye
from src.simulation import History

MM, UM = 1e3, 1e6

COLORS = {
    "true": "#111111", "hat": "#1f77b4", "meas": "#9a9a9a",
    "target": "#2ca02c", "retina": "#d62728", "gold": "#f5c400",
    "A": "#ff7f0e", "B": "#9467bd", "wall": "#555555",
}
FONT = dict(size=15)          # police lisible au vidéoprojecteur
CONF95 = 2.45                 # rayon du cercle de confiance 95 % en 2D, en sigma


# -----------------------------------------------------------------------------
# Briques géométriques
# -----------------------------------------------------------------------------
def _circle(cx: float, cy: float, r: float, n: int = 48) -> tuple[np.ndarray, np.ndarray]:
    """Points d'un cercle (pour tracer l'incertitude comme une courbe)."""
    a = np.linspace(0, 2 * np.pi, n)
    return cx + r * np.cos(a), cy + r * np.sin(a)


def _retina_arc(eye: Eye, n: int = 200) -> tuple[np.ndarray, np.ndarray]:
    """Arc de paroi couvert par la rétine (autour du pôle postérieur, angle 180°)."""
    half = eye.retina_half_angle
    a = np.linspace(np.pi - half, np.pi + half, n)
    return eye.R * MM * np.cos(a), eye.R * MM * np.sin(a)


def full_range(eye: Eye) -> tuple[list, list]:
    """Cadrage sur l'œil entier."""
    r = eye.R * MM * 1.08
    return [-r, r], [-r, r]


def zoom_range(eye: Eye) -> tuple[list, list]:
    """Cadrage sur la macula (même cadrage que src/plots.zoom_on_target)."""
    tp = eye.target_point * MM
    w = 4 * eye.r_target * MM
    return [tp[0] - 0.3 * w, tp[0] + w], [tp[1] - w / 1.6, tp[1] + w / 1.6]


def add_eye(fig: go.Figure, eye: Eye, row: int = 1, col: int = 1, legend: bool = True) -> None:
    """Ajoute le schéma de l'œil (paroi, rétine, cible, injection, point visé) à un sous-graphe."""
    R = eye.R * MM
    tp = eye.target_point * MM
    rt = eye.r_target * MM
    kw = dict(row=row, col=col)
    fig.add_shape(type="circle", x0=-R, y0=-R, x1=R, y1=R,
                  line=dict(color=COLORS["wall"], width=2), **kw)
    fig.add_shape(type="circle", x0=tp[0] - rt, y0=tp[1] - rt, x1=tp[0] + rt, y1=tp[1] + rt,
                  line=dict(color=COLORS["target"]), fillcolor="rgba(44,160,44,0.25)", **kw)
    x, y = _retina_arc(eye)
    fig.add_trace(go.Scatter(x=x, y=y, mode="lines", name="rétine", showlegend=legend,
                             line=dict(color="rgba(214,39,40,0.45)", width=7),
                             hoverinfo="skip", legendgroup="retina"), **kw)
    fig.add_trace(go.Scatter(x=[eye.start_point[0] * MM], y=[eye.start_point[1] * MM],
                             mode="markers", name="injection", showlegend=legend,
                             marker=dict(symbol="square", size=10, color="#333"),
                             legendgroup="inj"), **kw)
    fig.add_trace(go.Scatter(x=[eye.aim_point[0] * MM], y=[eye.aim_point[1] * MM],
                             mode="markers", name="point visé", showlegend=legend,
                             marker=dict(symbol="cross-thin", size=14,
                                         line=dict(width=3, color=COLORS["target"])),
                             legendgroup="aim"), **kw)


def _set_axes(fig: go.Figure, row: int, col: int, xr: list, yr: list, n_cols: int) -> None:
    """Axes en mm, même échelle en x et en y (sinon l'œil serait déformé)."""
    axis_id = "" if (row - 1) * n_cols + col == 1 else str((row - 1) * n_cols + col)
    fig.update_xaxes(range=xr, title_text="x (mm)   fond ←  → avant", row=row, col=col,
                     showgrid=False, zeroline=False)
    fig.update_yaxes(range=yr, title_text="y (mm)", row=row, col=col, showgrid=False,
                     zeroline=False, scaleanchor=f"x{axis_id}", scaleratio=1)


# -----------------------------------------------------------------------------
# Page "Contexte" : schéma annoté
# -----------------------------------------------------------------------------
def eye_schema(eye: Eye, height: int = 520) -> go.Figure:
    """Schéma du scénario : où est injecté le robot, où est la cible, où est la rétine."""
    fig = make_subplots(rows=1, cols=1)
    add_eye(fig, eye)
    fig.add_trace(go.Scatter(x=[eye.start_point[0] * MM, eye.aim_point[0] * MM],
                             y=[eye.start_point[1] * MM, eye.aim_point[1] * MM],
                             mode="lines", name="trajet idéal",
                             line=dict(color=COLORS["hat"], dash="dot", width=2)))
    R = eye.R * MM
    notes = [
        (eye.target_point * MM, "macula (cible)", 60, -40),
        (eye.start_point * MM, "injection", -40, -35),
        (np.array([R * np.cos(2.2), R * np.sin(2.2)]), "rétine", -40, -30),
        (np.array([R, 0]), "avant de l'œil<br>(cristallin)", -70, 0),
    ]
    for (x, y), text, ax, ay in notes:
        fig.add_annotation(x=x, y=y, text=text, ax=ax, ay=ay, showarrow=True, arrowhead=2,
                           font=dict(size=14))
    xr, yr = full_range(eye)
    _set_axes(fig, 1, 1, xr, yr, 1)
    fig.update_layout(height=height, template="plotly_white", font=FONT,
                      margin=dict(l=10, r=10, t=30, b=10),
                      legend=dict(orientation="h", y=-0.12))
    return fig


# -----------------------------------------------------------------------------
# Page "Démo" : animation d'une mission
# -----------------------------------------------------------------------------
def mission_animation(eye: Eye, hist: History, t_release: float, views=("full", "zoom"),
                      n_frames: int = 150, frame_ms: int = 40, height: int = 560) -> go.Figure:
    """Animation jouée dans le navigateur : robot réel, estimation, incertitude, mesures.

    views : ("full",), ("zoom",) ou ("full", "zoom") -> un sous-graphe par vue.
    Le cercle bleu a un rayon de 2,45 sigma : région de confiance à 95 %.
    """
    n_cols = len(views)
    names = {"full": "Vue d'ensemble", "zoom": "Zoom sur la macula"}
    fig = make_subplots(rows=1, cols=n_cols, subplot_titles=[names[v] for v in views],
                        horizontal_spacing=0.08)

    # 1) Éléments fixes (schéma de l'œil) dans chaque vue
    for j, v in enumerate(views, start=1):
        add_eye(fig, eye, col=j, legend=(j == 1))
        xr, yr = full_range(eye) if v == "full" else zoom_range(eye)
        _set_axes(fig, 1, j, xr, yr, n_cols)

    # 2) Indices des images (sous-échantillonnage) et données utiles
    T = len(hist.t)
    idx = list(range(0, T, max(1, T // n_frames)))
    if idx[-1] != T - 1:
        idx.append(T - 1)
    xt = hist.x_true[:, 0] * MM
    xh = hist.x_hat[:, 0] * MM
    sig = hist.sigma[:, 0] * MM
    has_release = t_release is not None and np.isfinite(t_release)
    # Texte d'état en bas à droite de la première vue : zone vide de l'œil
    # (le robot arrive par le haut à droite et la cible est à gauche).
    xr0, yr0 = full_range(eye) if views[0] == "full" else zoom_range(eye)
    text_pos = (xr0[1] - 0.03 * (xr0[1] - xr0[0]), yr0[0] + 0.03 * (yr0[1] - yr0[0]))

    def dynamic_traces(k: int, legend: bool) -> list[go.Scatter]:
        """Les traces qui bougent, pour l'instant d'indice k (une vue)."""
        trail = [i for i in idx if i <= k]
        n_meas = int(np.searchsorted(hist.t_meas, hist.t[k], side="right"))
        z = hist.z[max(0, n_meas - 15):n_meas, 0] * MM
        cx, cy = _circle(xh[k, 0], xh[k, 1], CONF95 * sig[k])
        released = has_release and hist.t[k] >= t_release
        return [
            go.Scatter(x=xt[trail, 0], y=xt[trail, 1], mode="lines", name="trajet réel",
                       line=dict(color=COLORS["true"], width=1.5), showlegend=False,
                       hoverinfo="skip"),
            go.Scatter(x=xh[trail, 0], y=xh[trail, 1], mode="lines", name="trajet estimé",
                       line=dict(color=COLORS["hat"], width=1.5, dash="dash"),
                       showlegend=False, hoverinfo="skip"),
            go.Scatter(x=z[:, 0] if len(z) else [None], y=z[:, 1] if len(z) else [None],
                       mode="markers", name="mesures z", showlegend=legend,
                       marker=dict(color=COLORS["meas"], size=6), legendgroup="z"),
            go.Scatter(x=cx, y=cy, mode="lines", name="incertitude 95 %", showlegend=legend,
                       line=dict(color=COLORS["hat"], width=1.5), legendgroup="unc",
                       hoverinfo="skip"),
            go.Scatter(x=[xh[k, 0]], y=[xh[k, 1]], mode="markers", name="estimation x_hat",
                       showlegend=legend, marker=dict(color=COLORS["hat"], size=11),
                       legendgroup="hat"),
            go.Scatter(x=[xt[k, 0]], y=[xt[k, 1]], mode="markers", name="robot réel x_true",
                       showlegend=legend, marker=dict(color=COLORS["true"], size=11),
                       legendgroup="true"),
            go.Scatter(x=[xt[k, 0]] if released else [None], y=[xt[k, 1]] if released else [None],
                       mode="markers", name="libération", showlegend=legend,
                       marker=dict(symbol="star", size=22, color=COLORS["gold"],
                                   line=dict(color="black", width=1)), legendgroup="rel"),
        ]

    def status_trace(k: int) -> go.Scatter:
        """Texte d'état (temps, erreur, incertitude) affiché dans la première vue."""
        err = np.linalg.norm(hist.x_hat[k, 0] - hist.x_true[k, 0]) * UM
        released = has_release and hist.t[k] >= t_release
        txt = (f"t = {hist.t[k]:.0f} s<br>erreur = {err:.0f} µm<br>σ = {sig[k] * 1e3:.0f} µm"
               + ("<br><b>LIBÉRATION</b>" if released else ""))
        return go.Scatter(x=[text_pos[0]], y=[text_pos[1]], mode="text", text=[txt],
                          textposition="top left", showlegend=False, hoverinfo="skip",
                          textfont=dict(size=14, family="monospace"))

    # 3) Traces dynamiques initiales ; on note leurs indices pour les "frames"
    dyn_indices = []
    for j in range(1, n_cols + 1):
        for tr in dynamic_traces(idx[0], legend=(j == 1)):
            fig.add_trace(tr, row=1, col=j)
            dyn_indices.append(len(fig.data) - 1)
    fig.add_trace(status_trace(idx[0]), row=1, col=1)
    dyn_indices.append(len(fig.data) - 1)

    # 4) Une "frame" par instant : nouvelles données des traces dynamiques
    frames = []
    for k in idx:
        data = []
        for j in range(1, n_cols + 1):
            data += dynamic_traces(k, legend=(j == 1))
        data.append(status_trace(k))
        frames.append(go.Frame(data=data, traces=dyn_indices, name=str(k)))
    fig.frames = frames

    # 5) Boutons lecture / pause et curseur de temps
    play = dict(label="▶ Lecture", method="animate",
                args=[None, dict(frame=dict(duration=frame_ms, redraw=False),
                                 transition=dict(duration=0), fromcurrent=True, mode="immediate")])
    pause = dict(label="⏸ Pause", method="animate",
                 args=[[None], dict(frame=dict(duration=0, redraw=False), mode="immediate")])
    slider = dict(
        active=0, x=0.16, len=0.84, y=-0.02, pad=dict(t=40),
        currentvalue=dict(prefix="t = ", suffix=" s", font=dict(size=14, color="#333")),
        # Les ~150 étiquettes se chevaucheraient : on les rend invisibles,
        # le temps courant reste affiché au-dessus du curseur (currentvalue).
        font=dict(color="rgba(0,0,0,0)"), ticklen=0,
        steps=[dict(method="animate", label=f"{hist.t[k]:.0f}",
                    args=[[str(k)], dict(frame=dict(duration=0, redraw=False), mode="immediate")])
               for k in idx],
    )
    fig.update_layout(
        height=height, template="plotly_white", font=FONT,
        # Légende en haut, au-dessus des titres des vues (marge haute réservée)
        margin=dict(l=10, r=10, t=110 if n_cols == 1 else 90, b=10),
        legend=dict(orientation="h", x=0, y=1.08, yanchor="bottom", font=dict(size=12)),
        updatemenus=[dict(type="buttons", direction="left", x=0.0, y=-0.02, xanchor="left",
                          yanchor="top", pad=dict(t=40), buttons=[play, pause])],
        sliders=[slider],
    )
    return fig


def estimation_error(hist: History, t_release: float, height: int = 330) -> go.Figure:
    """Erreur d'estimation dans le temps, enveloppe 95 % du filtre, erreur des mesures brutes."""
    err = np.linalg.norm(hist.x_hat[:, 0] - hist.x_true[:, 0], axis=-1) * UM
    env = CONF95 * hist.sigma[:, 0] * UM
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=hist.t, y=env, mode="lines", line=dict(width=0),
                             fill="tozeroy", fillcolor="rgba(31,119,180,0.15)",
                             name="enveloppe 95 % du filtre"))
    if len(hist.z):
        i = np.clip(np.searchsorted(hist.t, hist.t_meas), 0, len(hist.t) - 1)
        meas_err = np.linalg.norm(hist.z[:, 0] - hist.x_true[i, 0], axis=-1) * UM
        fig.add_trace(go.Scatter(x=hist.t_meas, y=meas_err, mode="markers",
                                 marker=dict(color=COLORS["meas"], size=4),
                                 name="erreur d'une mesure brute"))
    fig.add_trace(go.Scatter(x=hist.t, y=err, mode="lines", line=dict(color=COLORS["hat"]),
                             name="erreur du filtre |x_hat − x_true|"))
    if t_release is not None and np.isfinite(t_release):
        fig.add_vline(x=t_release, line=dict(color=COLORS["gold"], width=3),
                      annotation_text="libération")
    top = max(np.percentile(err, 99), np.max(env)) * 1.8
    fig.update_layout(height=height, template="plotly_white", font=dict(size=13),
                      xaxis_title="temps (s)", yaxis_title="erreur (µm)",
                      yaxis_range=[0, top], margin=dict(l=10, r=10, t=30, b=10),
                      legend=dict(orientation="h", y=1.18, font=dict(size=11)))
    return fig


def concentration_map(drug: DrugModel, c_map: np.ndarray, eye: Eye, height: int = 380) -> go.Figure:
    """Carte de concentration finale du médicament (échelle log), zoomée sur la macula."""
    with np.errstate(divide="ignore", invalid="ignore"):
        logc = np.log10(np.where(c_map > 0, c_map, np.nan))
    vmax = np.nanmax(logc)
    x = drug.x_centers * MM
    fig = make_subplots(rows=1, cols=1)   # grille 1x1 : requise par add_eye (row/col)
    fig.add_trace(go.Heatmap(x=x, y=x, z=logc, zmin=vmax - 4, zmax=vmax, colorscale="Jet",
                             colorbar=dict(title="log₁₀ c"), hoverinfo="skip"))
    add_eye(fig, eye, legend=False)
    xr, yr = zoom_range(eye)
    _set_axes(fig, 1, 1, xr, yr, 1)
    fig.update_layout(height=height, template="plotly_white", font=dict(size=13),
                      margin=dict(l=10, r=10, t=10, b=10), showlegend=False)
    return fig


# -----------------------------------------------------------------------------
# Page "Modèles"
# -----------------------------------------------------------------------------
def msd_figure(t: np.ndarray, msd: np.ndarray, D: float, height: int = 360) -> go.Figure:
    """MSD simulée vs théorie 4·D·t."""
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=t, y=4 * D * t * UM**2, mode="lines", name="théorie 4·D·t",
                             line=dict(color="black", dash="dash")))
    fig.add_trace(go.Scatter(x=t[::4], y=msd[::4] * UM**2, mode="markers", name="simulation",
                             marker=dict(color=COLORS["hat"], size=7)))
    fig.update_layout(height=height, template="plotly_white", font=dict(size=13),
                      xaxis_title="temps (s)", yaxis_title="MSD (µm²)",
                      margin=dict(l=10, r=10, t=10, b=10), legend=dict(x=0.02, y=0.98))
    return fig


def brownian_paths(traj: np.ndarray, height: int = 360) -> go.Figure:
    """Quelques marches aléatoires (en µm) partant de l'origine."""
    fig = go.Figure()
    for i in range(traj.shape[1]):
        fig.add_trace(go.Scatter(x=traj[:, i, 0] * UM, y=traj[:, i, 1] * UM, mode="lines",
                                 showlegend=False, line=dict(width=1.2)))
    fig.update_layout(height=height, template="plotly_white", font=dict(size=13),
                      xaxis_title="x (µm)", yaxis_title="y (µm)",
                      yaxis=dict(scaleanchor="x", scaleratio=1),
                      margin=dict(l=10, r=10, t=10, b=10))
    return fig


def stepout_figure(curves: list[tuple[str, np.ndarray, np.ndarray, float]],
                   operating_point: tuple[float, float] | None = None,
                   height: int = 400) -> go.Figure:
    """Courbes vitesse vs fréquence. curves : (étiquette, f en Hz, v en m/s, f_so)."""
    fig = go.Figure()
    palette = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728"]
    for (label, f, v, f_so), color in zip(curves, palette):
        is_reference = label.startswith("B = 5.0 mT")
        if is_reference:
            color = "#287A52"
        fig.add_trace(go.Scatter(x=f, y=v * UM, mode="lines", name=label,
                                 line=dict(color=color, width=4 if is_reference else 3)))
        fig.add_vline(x=f_so, line=dict(color=color, dash="dot"))
    if operating_point is not None:
        fig.add_trace(go.Scatter(x=[operating_point[0]], y=[operating_point[1] * UM],
                                 mode="markers", name="fréquence commandée",
                                 marker=dict(size=14, symbol="diamond", color="black")))
    fig.update_layout(height=height, template="plotly_white", font=dict(size=13),
                      xaxis_title="fréquence du champ tournant (Hz)",
                      yaxis_title="vitesse moyenne (µm/s)",
                      margin=dict(l=10, r=10, t=10, b=10), legend=dict(x=0.65, y=0.98))
    return fig


# -----------------------------------------------------------------------------
# Page "Résultats" : balayages Monte Carlo
# -----------------------------------------------------------------------------
def sweep_figure(results: dict[str, list[dict]], scale: float, unit: str, param: str,
                 n_trials: int, xlog: bool, height: int = 420) -> go.Figure:
    """Une colonne par métrique, une courbe par règle, barres = ±1 erreur standard."""
    panels = [
        ("taux_succes", "taux de succès", "rate"),
        ("temps_mission_moyen_s", "temps de mission (s)", "t_mission_se"),
        ("dose_cible", "dose cible", "dose_cible_se"),
        ("dose_hors_cible", "dose hors cible", "dose_hors_cible_se"),
    ]
    fig = make_subplots(rows=1, cols=len(panels), subplot_titles=[p[1] for p in panels],
                        horizontal_spacing=0.07)
    for rule, rows in results.items():
        x = np.array([r["value"] for r in rows]) * scale
        for j, (metric, _, err_key) in enumerate(panels, start=1):
            y = np.array([r.get(metric, np.nan) for r in rows], dtype=float)
            if err_key == "rate":
                e = np.sqrt(np.clip(y * (1 - y), 0, None) / n_trials)
            else:
                e = np.array([r.get(err_key, np.nan) for r in rows], dtype=float)
            fig.add_trace(go.Scatter(x=x, y=y, error_y=dict(type="data", array=e, visible=True),
                                     mode="lines+markers", name=f"règle {rule}",
                                     legendgroup=rule, showlegend=(j == 1),
                                     line=dict(color=COLORS[rule], width=3),
                                     marker=dict(size=8)), row=1, col=j)
    fig.update_xaxes(type="log" if xlog else "linear", title_text=f"{param} ({unit})")
    fig.update_yaxes(range=[-0.05, 1.05], row=1, col=1)
    fig.update_layout(height=height, template="plotly_white", font=dict(size=13),
                      margin=dict(l=10, r=10, t=50, b=10),
                      legend=dict(orientation="h", y=1.2, font=dict(size=14)))
    return fig
