"""
Page 2 : les modèles (≈ 4 min, plan.md §10 point 3). Un onglet par modèle,
chacun avec ses équations et une figure manipulable en direct.
"""

import numpy as np
import streamlit as st

from app import core, figures
from src.field import mean_rotation_frequency

cfg = core.get_config()
robot = core.get_robot()

st.title("Les modèles")
st.caption("Des modèles volontairement simples, chacun relié à un défi de l'article.")

tab_re, tab_mag, tab_kf, tab_rule, tab_drug = st.tabs([
    "① Bas Reynolds et Brownien",
    "② Guidage magnétique",
    "③ Localisation (Kalman)",
    "④ Règle de libération",
    "⑤ Médicament",
])

# -----------------------------------------------------------------------------
with tab_re:
    left, right = st.columns([1, 1.6], gap="large")
    with left:
        st.markdown("**À l'échelle du micromètre, la viscosité écrase l'inertie.**")
        st.latex(r"Re = \frac{\rho\, v\, a}{\eta} \ll 1 \quad\Rightarrow\quad v = \frac{F}{6\pi\eta a}")
        st.markdown("Pas d'inertie : si le champ est coupé, le robot s'arrête net. "
                    "Les chocs moléculaires le font diffuser :")
        st.latex(r"D = \frac{k_B T}{6\pi\eta a}, \qquad \mathrm{MSD}(t) = 4\,D\,t \;\;(2D)")
        st.info(f"Valeurs fixées pour toute la simulation : rayon du robot a = "
                f"{robot.a * 1e6:.0f} µm, viscosité du vitré η = {cfg.fluid.eta * 1e3:.0f} mPa·s.",
                icon="📌")
        t, msd, D, traj = core.msd_curves()
        m1, m2 = st.columns(2)
        m1.metric("Reynolds", f"{robot.reynolds():.1e}")
        m2.metric("D (m²/s)", f"{D:.1e}")
        st.caption("Le Brownien est minuscule : ce qui écarte vraiment le robot de sa route, "
                   "ce sont les imperfections d'actionnement (milieu hétérogène, champ imparfait).")
    with right:
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**MSD simulée vs théorie**")
            st.plotly_chart(figures.msd_figure(t, msd, D), width="stretch")
        with c2:
            st.markdown("**5 marches aléatoires (10 s)**")
            st.plotly_chart(figures.brownian_paths(traj), width="stretch")

# -----------------------------------------------------------------------------
with tab_mag:
    left, right = st.columns([1, 1.6], gap="large")
    with left:
        st.markdown("**Un champ tournant fait tourner l'aimant du robot, qui avance comme "
                    "un tire-bouchon.**")
        st.latex(r"\tau = m \times B, \qquad f_{so} = \frac{m\,B}{2\pi\,\xi_r}, \quad \xi_r = 8\pi\eta a^3")
        st.latex(r"f_{robot} = \begin{cases} f & f \le f_{so} \\ f - \sqrt{f^2 - f_{so}^2} & f > f_{so}\end{cases}")
        st.markdown("Au-delà de la **fréquence de décrochage** $f_{so}$, le couple magnétique "
                    "ne suffit plus : le robot glisse et sa vitesse chute (article §III-D).")
        B_mT = st.slider("Champ B (mT)", 1.0, 10.0, cfg.field.B * 1e3, 0.5)
        ratio = st.slider("Fréquence commandée / f_so", 0.2, 2.5, cfg.field.freq_ratio, 0.05)
        r = core.robot_with(B=B_mT * 1e-3)
        f_cmd = ratio * r.f_so
        v_cmd = r.pitch * float(mean_rotation_frequency(f_cmd, r.f_so))
        if ratio > 1:
            st.warning("Décrochage : le contrôleur croit aller à "
                       f"{r.pitch * f_cmd * 1e6:.0f} µm/s, le robot n'avance qu'à "
                       f"{v_cmd * 1e6:.0f} µm/s. Le filtre de Kalman doit se corriger "
                       "grâce aux mesures.")
    with right:
        f = np.linspace(0, 3 * core.robot_with(B=10e-3).f_so, 400)
        curves = []
        B_values = sorted({2e-3, 5e-3, 10e-3, B_mT * 1e-3} - {5e-3}) + [5e-3]
        for B in B_values:
            rb = core.robot_with(B=B)
            label = f"B = {B * 1e3:.1f} mT" + (" (choisi)" if np.isclose(B, B_mT * 1e-3) else "")
            curves.append((label, f, rb.pitch * mean_rotation_frequency(f, rb.f_so), rb.f_so))
        st.plotly_chart(figures.stepout_figure(curves, operating_point=(f_cmd, v_cmd), height=460),
                        width="stretch")
    m1, m2, m3 = st.columns(3)
    m1.metric("f_so", f"{r.f_so:.1f} Hz")
    m2.metric("vitesse max", f"{r.v_max * 1e6:.0f} µm/s")
    m3.metric("vitesse obtenue", f"{v_cmd * 1e6:.0f} µm/s",
              delta=f"{(v_cmd / (r.pitch * f_cmd) - 1) * 100:.0f} % vs prévu" if ratio > 1 else None)

# -----------------------------------------------------------------------------
with tab_kf:
    left, right = st.columns([1, 1.6], gap="large")
    with left:
        st.markdown("**Le capteur ne donne qu'une position bruitée, une fois toutes les Ts "
                    "secondes. Le filtre de Kalman fusionne la commande connue et les mesures.**")
        st.markdown("*Prédiction* (à chaque pas, l'incertitude grandit) :")
        st.latex(r"\hat x^- = \hat x + u\,\Delta t, \qquad P^- = P + Q")
        st.markdown("*Mise à jour* (à chaque mesure $z$, l'incertitude diminue) :")
        st.latex(r"K = P^-(P^- + R)^{-1}, \quad \hat x = \hat x^- + K(z - \hat x^-)")
        sigma_um = st.select_slider("Bruit de mesure σ (µm)", [20, 50, 100, 300, 500, 1000, 1500, 2000],
                                    value=1000, key="kf_sigma")
        Ts = st.slider("Période du capteur Ts (s)", 0.2, 3.0, cfg.sensor.Ts, 0.1, key="kf_Ts")
    with right:
        mv = core.simulate_mission(float(sigma_um), float(Ts), "B", cfg.sim.seed)
        st.plotly_chart(figures.estimation_error(mv.history, mv.result.t_release[0], height=420),
                        width="stretch")
        rmse = mv.result.rmse[0] * 1e6
        c1, c2 = st.columns(2)
        c1.metric("erreur moyenne du filtre", f"{rmse:.0f} µm")
        c2.metric("erreur d'une mesure brute", f"≈ {np.sqrt(2) * sigma_um:.0f} µm")
        st.caption("Cohérence vérifiée : sur 100 essais, le NEES moyen vaut ≈ 2 (valeur idéale), "
                   "donc l'enveloppe du filtre décrit bien l'erreur réelle.")

# -----------------------------------------------------------------------------
with tab_rule:
    st.markdown("**Quand libérer ?** Le contrôleur ne connaît que $\\hat x$ et $P$.")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.markdown("##### Règle A : naïve")
        st.latex(r"\|\hat x - x_{cible}\| < r_{trigger}")
        st.markdown("Libère dès que l'**estimation** est proche de la cible, même si elle est "
                    "très incertaine.")
    with c2:
        st.markdown("##### Règle B : conditionnelle")
        st.latex(r"\|\hat x - x_{cible}\| < r_{trigger} \;\;\textbf{et}\;\; \sqrt{\lambda_{max}(P)} < \sigma_{max}")
        st.markdown("Attend que l'incertitude soit assez faible. Le robot, presque arrêté, "
                    "accumule des mesures et $P$ diminue.")

# -----------------------------------------------------------------------------
with tab_drug:
    c1, c2 = st.columns([1, 1.2], gap="large")
    with c1:
        st.markdown("**Libération du premier ordre puis diffusion dans le vitré.**")
        st.latex(r"M(t) = M_0\left(1 - e^{-k_{rel}(t - t_{trig})}\right)")
        st.latex(r"\frac{\partial c}{\partial t} = D_{drug}\,\nabla^2 c + \text{source}")
        st.markdown(
            f"""
- Différences finies 2D, paroi imperméable : **masse exactement conservée** (testé).
- $k_{{rel}}$ = {cfg.drug.k_rel} s⁻¹ (τ = {1 / cfg.drug.k_rel:.0f} s), $D_{{drug}}$ = {cfg.drug.D_drug:.0e} m²/s,
  suivi pendant {cfg.drug.duration / 60:.0f} min.
- **Dose cible** : masse × temps dans le disque cible.
- **Dose hors cible** : masse × temps dans une bande de {cfg.drug.retina_band * 1e3:.1f} mm le long
  de la rétine, hors cible.
"""
        )
    with c2:
        mv = core.simulate_mission(50.0, float(cfg.sensor.Ts), "B", cfg.sim.seed)
        if mv.c_map is not None:
            st.markdown("**Exemple : libération au point visé (bruit faible)**")
            st.plotly_chart(figures.concentration_map(mv.drug, mv.c_map, core.get_eye(), height=420),
                            width="stretch")
