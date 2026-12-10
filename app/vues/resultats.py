"""
Page 4 : résultats Monte Carlo (≈ 3 min, plan.md §10 point 5).

Deux sources possibles :
  * pré-calculés : fichiers results/exp5_<param>.json écrits par
    experiments/exp5_declenchement.py (instantané, idéal pendant la soutenance) ;
  * en direct : recalcul dans l'application (quelques dizaines de secondes,
    puis mis en cache).
"""

import pandas as pd
import streamlit as st

from app import core, figures

st.title("Résultats Monte Carlo : règle A vs règle B")

LABELS = {
    "sigma_meas": "bruit de mesure σ_meas",
    "Ts": "période du capteur Ts",
    "sigma_max": "seuil d'incertitude σ_max (règle B)",
}

c1, c2, c3 = st.columns([1.6, 1.4, 1.2])
param = c1.selectbox("Paramètre balayé", list(core.SWEEPS), format_func=LABELS.get)
pre = core.load_precomputed(param)
sources = (["pré-calculés"] if pre else []) + ["calcul en direct"]
source = c2.segmented_control("Source", sources, default=sources[0], required=True)
n_trials = c3.select_slider("Essais par point", [50, 100, 200], value=100,
                            disabled=(source == "pré-calculés"))

key, values, scale, unit, xlog = core.SWEEPS[param]
rules = ("B",) if param == "sigma_max" else ("A", "B")

if source == "pré-calculés":
    results = {r: pre[r] for r in rules if r in pre}
    n_shown = int(pre[rules[0]][0]["n_trials"])
    st.caption(f"Résultats de experiments/exp5_declenchement.py : {n_shown} essais par point.")
else:
    if param != "sigma_meas":
        st.caption("Bruit de mesure fixé à 1 mm pour que la différence entre règles soit visible.")
    if st.button(f"▶ Lancer le balayage ({len(values) * len(rules)} points × {n_trials} essais)"):
        st.session_state[f"sweep_{param}_{n_trials}"] = core.run_sweep(param, n_trials, rules)
    results = st.session_state.get(f"sweep_{param}_{n_trials}")
    n_shown = n_trials
    if results is None:
        st.info("Cliquez sur le bouton pour lancer le calcul (mis en cache ensuite).", icon="⏳")
        st.stop()

st.plotly_chart(figures.sweep_figure(results, scale, unit, LABELS[param], n_shown, xlog),
                width="stretch")

# --- Tableau récapitulatif ------------------------------------------------------
rows = []
for rule, rs in results.items():
    for r in rs:
        rows.append({
            "règle": rule,
            f"{param} ({unit})": round(r["value"] * scale, 3),
            "succès (%)": round(100 * r["taux_succes"], 1),
            "temps (s)": round(r["temps_mission_moyen_s"], 0),
            "distance finale (mm)": round(r["distance_finale_moy_mm"], 2),
            "essais avec contact (%)": round(100 * r["essais_avec_contact"], 1),
            "dose cible": round(r.get("dose_cible", float("nan")), 0),
            "dose hors cible": round(r.get("dose_hors_cible", float("nan")), 1),
        })
with st.expander("Tableau des valeurs"):
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

if param == "sigma_meas" and set(results) == {"A", "B"}:
    a, b = results["A"][-1], results["B"][-1]
    st.success(
        f"**À retenir.** Au bruit le plus fort ({values[-1] * scale:.0f} {unit}), la règle A ne "
        f"réussit que {100 * a['taux_succes']:.0f} % des libérations, contre "
        f"{100 * b['taux_succes']:.0f} % pour la règle B, et sa dose hors cible est "
        f"{a['dose_hors_cible'] / b['dose_hors_cible']:.1f} fois plus élevée. Prix à payer : "
        f"une mission {b['temps_mission_moyen_s'] / a['temps_mission_moyen_s']:.1f} fois plus "
        "longue, le temps que l'incertitude diminue.",
        icon="📌",
    )
