"""
Page 3 : démonstration en direct (≈ 5 min, plan.md §10 point 4).

Scénario de la soutenance, accessible en un clic (boutons "étapes") :
  1. bruit faible, règle A  -> libération correcte ;
  2. bruit fort,  règle A   -> libération hors cible (graine 5) ;
  3. bruit fort,  règle B   -> le robot attend que l'incertitude baisse ;
  4. carte de dose et bilan chiffré.
Le mode "Comparer A et B" rejoue la même graine avec les deux règles côte à côte.

Mécanique Streamlit : les réglages sont stockés dans st.session_state ; un
bouton d'étape modifie ces valeurs AVANT que les widgets soient redessinés
(fonction de rappel on_click), ce qui met les curseurs à jour.
"""

import numpy as np
import streamlit as st

from app import core, figures

cfg = core.get_config()
eye = core.get_eye()

SIGMA_CHOICES = [10, 20, 50, 100, 200, 500, 1000, 1500, 2000, 3000]   # µm
PRESETS = {
    "① Bruit faible · règle A": dict(sigma=50, rule="A", seed=5, compare=False),
    "② Bruit fort · règle A": dict(sigma=1500, rule="A", seed=5, compare=False),
    "③ Bruit fort · règle B": dict(sigma=1500, rule="B", seed=5, compare=False),
    "④ A vs B côte à côte": dict(sigma=1500, rule="A", seed=5, compare=True),
}

# --- Valeurs par défaut des réglages (une seule fois par session) ---------------
defaults = dict(sigma=50, Ts=float(cfg.sensor.Ts), rule="A", seed=5, compare=False,
                freq_ratio=float(cfg.field.freq_ratio), reveal=False)
for k, v in defaults.items():
    st.session_state.setdefault(k, v)


def apply_preset(name: str) -> None:
    """Rappel d'un bouton d'étape : règle les curseurs et cache le bilan."""
    p = PRESETS[name]
    st.session_state.update(sigma=p["sigma"], rule=p["rule"], seed=p["seed"],
                            compare=p["compare"], Ts=float(cfg.sensor.Ts),
                            freq_ratio=float(cfg.field.freq_ratio), reveal=False)


def new_seed() -> None:
    st.session_state.seed += 1
    st.session_state.reveal = False


# -----------------------------------------------------------------------------
# Barre de réglages
# -----------------------------------------------------------------------------
st.title("Démo en direct")

steps = st.columns(len(PRESETS))
for col, name in zip(steps, PRESETS):
    col.button(name, on_click=apply_preset, args=(name,), width="stretch")

c1, c2, c3, c4 = st.columns([2.2, 1.6, 1.0, 1.3], gap="medium")
with c1:
    st.select_slider("Bruit de mesure σ_meas (µm)", SIGMA_CHOICES, key="sigma")
with c2:
    st.slider("Période du capteur Ts (s)", 0.2, 3.0, step=0.1, key="Ts")
with c3:
    st.segmented_control("Règle", ["A", "B"], key="rule", required=True,
                         disabled=st.session_state.compare)
with c4:
    s1, s2 = st.columns([1.2, 1])
    s1.number_input("Graine", min_value=0, step=1, key="seed")
    s2.button("🎲 Nouvelle", on_click=new_seed, width="stretch")

o1, o2, o3 = st.columns([1.2, 1.2, 3])
o1.toggle("Comparer A et B", key="compare")
o2.toggle("Révéler le bilan", key="reveal")
with o3.expander("Réglages avancés"):
    st.slider("Fréquence commandée / f_so (> 1 = décrochage)", 0.5, 1.5, step=0.05,
              key="freq_ratio")

ss = st.session_state
fr = None if np.isclose(ss.freq_ratio, cfg.field.freq_ratio) else float(ss.freq_ratio)
st.divider()


# -----------------------------------------------------------------------------
# Bilan d'une mission
# -----------------------------------------------------------------------------
def show_bilan(mv: core.MissionView, compact: bool = False) -> None:
    """Résultat de la mission : verdict, métriques, et (si non compact) dose et erreur."""
    res = mv.result
    if res.success[0]:
        st.success(f"**Libération DANS la cible**, à {res.dist_release[0] * 1e3:.2f} mm du centre "
                   f"(zone : {cfg.eye.r_target * 1e3:.1f} mm)", icon="✅")
    elif res.released[0]:
        st.error(f"**Libération HORS de la cible**, à {res.dist_release[0] * 1e3:.2f} mm du centre "
                 f"(zone : {cfg.eye.r_target * 1e3:.1f} mm)", icon="❌")
    else:
        st.error("**Pas de libération** : délai maximal dépassé", icon="⏱️")

    err = np.linalg.norm(res.x_release_hat[0] - res.x_release_true[0]) * 1e6
    m = st.columns(3 if compact else 6)
    vals = [
        ("temps de mission", f"{res.t_release[0]:.0f} s"),
        ("erreur à la libération", f"{err:.0f} µm"),
        ("incertitude du filtre", f"{res.sigma_release[0] * 1e6:.0f} µm"),
        ("dose cible", f"{mv.dose_target:.0f}"),
        ("dose hors cible", f"{mv.dose_off:.1f}"),
        ("fraction dans la cible", f"{mv.fraction_target * 100:.0f} %"),
    ]
    for i, (label, value) in enumerate(vals):
        m[i % len(m)].metric(label, value)

    if not compact:
        g1, g2 = st.columns(2, gap="large")
        with g1:
            st.markdown("**Erreur d'estimation au cours de la mission**")
            st.plotly_chart(figures.estimation_error(mv.history, res.t_release[0]),
                            width="stretch")
        with g2:
            st.markdown(f"**Médicament {cfg.drug.duration / 60:.0f} min après la libération**")
            if mv.c_map is not None:
                st.plotly_chart(figures.concentration_map(mv.drug, mv.c_map, eye, height=330),
                                width="stretch")


# -----------------------------------------------------------------------------
# Affichage : une mission, ou comparaison A / B
# -----------------------------------------------------------------------------
if not ss.compare:
    mv = core.simulate_mission(float(ss.sigma), float(ss.Ts), ss.rule, int(ss.seed), fr)
    title = (f"Règle {ss.rule} · σ_meas = {ss.sigma} µm · Ts = {ss.Ts:.1f} s · graine {ss.seed}"
             + (f" · f = {ss.freq_ratio:.2f} f_so" if fr else ""))
    st.markdown(f"##### {title}")
    st.plotly_chart(figures.mission_animation(eye, mv.history, mv.result.t_release[0],
                                              height=600),
                    width="stretch", theme=None)
    st.caption("▶ Lecture pour lancer l'animation · noir = robot réel · bleu = estimation et "
               "incertitude 95 % · gris = 15 dernières mesures · ★ = libération")
    if ss.reveal:
        show_bilan(mv)
    else:
        st.info("Activez **Révéler le bilan** après l'animation pour afficher le verdict, "
                "la carte de dose et l'erreur d'estimation.", icon="👀")
else:
    cols = st.columns(2, gap="large")
    for col, rule in zip(cols, ["A", "B"]):
        with col:
            mv = core.simulate_mission(float(ss.sigma), float(ss.Ts), rule, int(ss.seed), fr)
            label = "naïve" if rule == "A" else "conditionnelle"
            st.subheader(f"Règle {rule} ({label})")
            st.plotly_chart(figures.mission_animation(eye, mv.history, mv.result.t_release[0],
                                                      views=("zoom",), height=520),
                            width="stretch", theme=None, key=f"anim_{rule}")
            if ss.reveal:
                show_bilan(mv, compact=True)
    if not ss.reveal:
        st.info("Même graine aléatoire = même bruit pour les deux règles : seule la décision "
                "de libération change. Activez **Révéler le bilan** pour comparer.", icon="👀")
