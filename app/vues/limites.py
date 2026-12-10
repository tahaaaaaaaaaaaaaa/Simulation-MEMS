"""
Page 5 : limites et suite (≈ 2 min, plan.md §10 point 6).
Contenu textuel repris du plan (sections 3 et 7).
"""

import streamlit as st

from app import core

cfg = core.get_config()

st.title("Limites et suite")

c1, c2 = st.columns(2, gap="large")
with c1:
    st.subheader("Hypothèses assumées")
    st.markdown(
        f"""
1. Vitré = **fluide newtonien** ({cfg.fluid.eta * 1e3:.0f} mPa·s) ; en réalité, un gel viscoélastique.
2. Robot **sphérique**, dynamique suramortie : $v = F / 6\\pi\\eta a$.
3. Champ magnétique **parfaitement contrôlable** (pas de modèle de bobines).
4. **Pas de mouvements de l'œil** (saccades).
5. Capteur : bruit **gaussien indépendant**, cadence fixe.
6. Libération du **premier ordre** + diffusion simple, en **2D**.
7. Bruit d'actionnement : modèle phénoménologique, réglé et non mesuré.
"""
    )
with c2:
    st.subheader("Pour aller plus loin")
    st.markdown(
        """
- **Retard de mesure** : temps de traitement de l'image.
- **Perturbations** : saccades oculaires, cible qui bouge.
- **Filtre position + vitesse** : estimer aussi une dérive inconnue.
- **Fusion multimodale** de deux capteurs (article §III-F).
- **Vitré viscoélastique** et passage en **3D**.
- **Essaim** de robots avec seuil de densité (quorum sensing, §III-G).
"""
    )

