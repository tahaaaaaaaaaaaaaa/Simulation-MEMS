"""
Page 1 : contexte et scénario (≈ 4 min de présentation, plan.md §10 points 1 et 2).

Contenu : la problématique, la chaîne mesurer → décider → agir, le schéma de
l'œil, le lien avec la DMLA humide et avec les défis de l'article.
"""

import streamlit as st

from app import core, figures

cfg = core.get_config()
eye = core.get_eye()
robot = core.get_robot()

st.title("Un microrobot pour délivrer un médicament au fond de l'œil")
st.markdown(
    "#### Quels défis techniques pour un robot de quelques micromètres, guidé par un champ "
    "magnétique, qui doit libérer un médicament sur la macula ?"
)

col_txt, col_fig = st.columns([1, 1.15], gap="large")

with col_txt:
    st.subheader("La chaîne simulée")
    # Graphviz est rendu dans le navigateur : aucune dépendance Python nécessaire.
    st.graphviz_chart(
        """
        digraph {
            rankdir=LR; bgcolor="transparent";
            node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=13];
            M [label="MESURER\\nimagerie bruitée\\n+ filtre de Kalman", fillcolor="#dbeafe"];
            D [label="DÉCIDER\\ncommande + règle\\nde libération", fillcolor="#ede9fe"];
            A [label="AGIR\\nchamp magnétique\\n+ médicament", fillcolor="#dcfce7"];
            M -> D [label=" x̂, P"]; D -> A [label=" champ"]; A -> M [label=" robot réel", style=dashed];
        }
        """,
        width="stretch",
    )
    st.info(
        "**Message central :** le contrôleur n'agit que sur la position **estimée**, "
        "jamais sur la position réelle. Si la mesure est trop bruitée, la libération "
        "peut se faire au mauvais endroit.",
        icon="💡",
    )

    st.subheader("Scénario")
    st.markdown(
        f"""
| Élément | Choix |
|---|---|
| Milieu | Vitré : coupe 2D d'une cavité de rayon **{cfg.eye.R_eye * 1e3:.0f} mm**, fluide visqueux sans flux |
| Départ | Injection à l'avant de l'œil |
| Cible | Macula : disque de rayon **{cfg.eye.r_target * 1e3:.1f} mm** au fond de l'œil |
| Mission | Atteindre la cible, puis libérer **si la position est fiable** |
| Sécurité | Ne pas approcher la rétine hors cible (marge {cfg.eye.d_safe * 1e3:.1f} mm) |
"""
    )

with col_fig:
    st.plotly_chart(figures.eye_schema(eye), width="stretch")

st.divider()
c1, c2 = st.columns(2, gap="large")
with c1:
    st.subheader("Contexte clinique : inspiré de la DMLA humide")
    st.markdown(
        """
- **Aujourd'hui :** injections intravitréennes répétées d'anti-VEGF ; le médicament
  diffuse dans tout le vitré et une partie se perd hors de la zone utile.
- **Avec un microrobot :** libérer le médicament **près de la macula**, avec une dose plus
  concentrée et moins de pertes (thérapie ciblée, article §II-C).
- **Risque :** la rétine est fragile → marge de sécurité et compteur de contacts.

*Scénario inspiré de la DMLA humide, et non une application cliniquement validée.*
"""
    )
with c2:
    st.subheader("Défis de l'article simulés")
    st.markdown(
        """
| Défi (Sitti et al. 2015) | Ce que l'on simule |
|---|---|
| Mobilité (III-D) | Bas Reynolds, Brownien, décrochage magnétique |
| Localisation (III-F) | Capteur lent et bruité, filtre de Kalman |
| Conception (III-A) | Règle de libération conditionnelle |
| Thérapie ciblée (II-C) | Libération + diffusion, dose cible / hors cible |
| Sécurité (III-H) | Contacts avec la rétine, distance minimale |
"""
    )

st.caption(
    f"Robot de référence : rayon {robot.a * 1e6:.0f} µm, vitesse max {robot.v_max * 1e6:.0f} µm/s, "
    f"fréquence de décrochage {robot.f_so:.1f} Hz, nombre de Reynolds {robot.reynolds():.1e}."
)
