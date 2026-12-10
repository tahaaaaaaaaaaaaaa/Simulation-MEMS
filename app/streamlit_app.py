"""
streamlit_app.py : point d'entrée de l'interface web de présentation.

Lancement (depuis la racine du projet) :
    streamlit run app/streamlit_app.py
puis ouvrir http://localhost:8501 dans le navigateur (s'ouvre tout seul).

Architecture de l'application
-----------------------------
    app/streamlit_app.py  -> configuration de la page + navigation (ce fichier)
    app/vues/*.py         -> une page par partie de la soutenance (plan.md §10)
    app/figures.py        -> figures Plotly (mise en forme uniquement)
    app/core.py           -> calculs mis en cache (appelle src/, ne réécrit rien)

L'ordre des pages suit le déroulé de la présentation :
    1. Contexte et scénario   2. Modèles   3. Démo en direct
    4. Résultats Monte Carlo  5. Limites et suite
"""

from __future__ import annotations

import sys
from pathlib import Path

# Rend importables les paquets `src` (simulateur) et `app` (interface),
# quel que soit le dossier depuis lequel on lance streamlit.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402
from streamlit.runtime.scriptrunner import get_script_run_ctx  # noqa: E402

# Lancé avec "python app/streamlit_app.py" (ou le bouton ▶ de VS Code), le
# script tournerait en "bare mode" : pas de page web, seulement des
# avertissements "missing ScriptRunContext". On se relance alors
# automatiquement avec "streamlit run", la bonne commande.
if __name__ == "__main__" and get_script_run_ctx(suppress_warning=True) is None:
    import subprocess
    sys.exit(subprocess.call([sys.executable, "-m", "streamlit", "run", __file__, *sys.argv[1:]]))

st.set_page_config(
    page_title="Microrobot dans l'œil",
    page_icon="👁️",
    layout="wide",                 # pleine largeur : idéal au vidéoprojecteur
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        body, [data-testid="stAppViewContainer"] {
            font-family: "Segoe UI", "Trebuchet MS", sans-serif;
    }
        [data-testid="stAppViewContainer"] h1 {
            font-family: Georgia, "Times New Roman", serif;
            font-weight: 700;
            letter-spacing: -0.025em;
        }
        [data-testid="stAppViewContainer"] h2,
        [data-testid="stAppViewContainer"] h3 {
            font-family: "Trebuchet MS", "Segoe UI", sans-serif;
            font-weight: 700;
            letter-spacing: -0.01em;
        }
        [data-testid="stAppViewContainer"] p,
        [data-testid="stAppViewContainer"] li,
        [data-testid="stAppViewContainer"] label {
            font-family: "Segoe UI", "Trebuchet MS", sans-serif;
        }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #0B1F33 0%, #123A31 100%);
        }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"],
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"],
    [data-testid="stSidebar"] a {
        color: #F1F5F2;
    }
    [data-testid="stSidebar"] a[aria-current="page"] {
        background-color: #287A52;
        border-radius: 8px;
    }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h3 {
        color: #58B77A;
        font-family: Georgia, "Times New Roman", serif;
        font-weight: 700;
    }
    [data-testid="stSidebarNav"] span,
    [data-testid="stSidebarNav"] a {
        white-space: normal;
        overflow: visible;
        text-overflow: clip;
        overflow-wrap: anywhere;
    }
    [data-testid="stAppViewContainer"] h1,
    [data-testid="stAppViewContainer"] h2,
    [data-testid="stAppViewContainer"] h3 {
        color: #102A43;
    }
    [data-testid="stMetric"] {
        background-color: #E5ECE8;
        border: 1px solid #D1DDD6;
        border-radius: 12px;
        padding: 12px;
    }
    [data-testid="stMetricValue"],
    [data-testid="stMetricLabel"] {
        white-space: normal;
        overflow: visible;
        text-overflow: clip;
        overflow-wrap: anywhere;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

VUES = Path(__file__).parent / "vues"

pages = [
    st.Page(VUES / "contexte.py", title="1. Contexte et scénario", default=True),
    st.Page(VUES / "modeles.py", title="2. Modèles"),
    st.Page(VUES / "demo.py", title="3. Démo en direct",),
    st.Page(VUES / "resultats.py", title="4. Résultats Monte Carlo"),
    st.Page(VUES / "limites.py", title="5. Limites et chemins d'amelioration"),
]
nav = st.navigation(pages)

with st.sidebar:
    st.markdown("### Microrobot médical dans l'œil")
    st.caption("Simulation : mesurer → décider → agir")

nav.run()

st.divider()
st.caption(
    "Référence : Sitti et al., *Biomedical Applications of Untethered Mobile "
    "Milli/Microrobots*, Proc. IEEE, 2015."
)
