"""
Simulateur d'un microrobot médical guidé magnétiquement dans l'œil.

Le simulateur enchaîne trois blocs (plan.md, section 1) :

    MESURER  -> sensor.py (mesure bruitée) + kalman.py (estimation de x_hat)
    DÉCIDER  -> controller.py (commande + règle de déclenchement)
    AGIR     -> robot.py / field.py (mouvement) + drug.py (libération, dose)

Le tout est orchestré par simulation.py ; eye.py fournit la géométrie,
plots.py les figures, config.py les paramètres.

Convention de nommage IMPORTANTE (plan.md, section 12) :
    x_true : position réelle du robot   (connue seulement du simulateur)
    x_hat  : position estimée           (la seule que voit le contrôleur)
Ces deux variables ne doivent jamais être confondues.

Unités : SI partout (m, s, kg, T, Pa·s, K).
"""

from .config import Config, load_config  # noqa: F401  (raccourci : from src import load_config)
