# Simulation d'un microrobot médical dans l'œil

Simulation en Python d'un microrobot guidé par champ magnétique qui doit délivrer un médicament sur la macula (scénario inspiré de la DMLA humide). Le plan complet du projet est dans [plan.md](plan.md).

Le simulateur enchaîne trois blocs : **mesurer → décider → agir**.

> **Message central :** le contrôleur n'agit que sur la position **estimée** `x_hat`, jamais sur la position réelle `x_true`. Un bruit de mesure élevé dégrade la précision de la libération.

## Installation

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/Mac : source .venv/bin/activate)
pip install -r requirements.txt
```

## Interface web de présentation

```bash
streamlit run app/streamlit_app.py
```

Le navigateur s'ouvre sur http://localhost:8501 (mettre la page en plein écran avec F11). Les 5 pages suivent le déroulé de la soutenance (plan.md, section 10) :

| Page | Contenu |
|---|---|
| 1. Contexte et scénario | Chaîne mesurer → décider → agir, schéma de l'œil, DMLA, défis de l'article |
| 2. Modèles | Un onglet par modèle, avec équations et curseurs (champ B, bruit du capteur...) ; taille du robot et viscosité figées |
| 3. Démo en direct | Boutons ① ② ③ ④ du scénario, animation jouée dans le navigateur, comparaison A / B sur la même graine, bilan révélé à la demande |
| 4. Résultats Monte Carlo | Balayages pré-calculés (instantanés) ou recalculés en direct |
| 5. Limites et suite | Hypothèses, perspectives |

Les missions déjà simulées sont mises en cache : rejouer une étape pendant la présentation est instantané. Les résultats pré-calculés de la page 4 viennent de `python experiments/exp5_declenchement.py` (le relancer avec `--param Ts` ou `--param sigma_max` pour pré-calculer les autres balayages).

## Utilisation en ligne de commande

| Commande | Rôle |
|---|---|
| `pytest` | Tests automatiques (plan de validation, section 9) |
| `python experiments/exp1_brownian.py` | Exp. 1 : MSD brownienne = 4Dt, Reynolds |
| `python experiments/exp2_stepout.py` | Exp. 2 : vitesse vs fréquence (décrochage) |
| `python experiments/exp3_guidage.py` | Exp. 3 : guidage idéal vs estimé |
| `python experiments/exp4_kalman.py` | Exp. 4 : précision et cohérence du filtre de Kalman |
| `python experiments/exp5_declenchement.py` | Exp. 5 : règle A vs B, Monte Carlo (`--param sigma_meas / Ts / sigma_max`) |
| `streamlit run app/streamlit_app.py` | **Interface web de présentation** |
| `python demo/demo_live.py` | Démo de secours en fenêtre matplotlib (sans navigateur) |
| `python demo/generer_plan_b.py` | Figures et animations de secours |

Options communes aux expériences : `--quick` (version rapide), `--show` (afficher les figures), `--trials N`, `--config fichier.yaml`. Les figures sont enregistrées dans `results/figures/`.

### Scénario de la démo en direct

1. Bruit faible (50 µm), règle A, puis **Nouvelle mission** : la libération se fait dans la cible.
2. Bruit fort (~1500 µm), règle A, graine 5 (`python demo/demo_live.py --sigma 1500 --rule A --seed 5`) : la libération se fait **hors** de la cible.
3. Passer en règle B, puis **Rejouer (même graine)** : le robot attend que l'incertitude baisse, puis libère dans la cible.
4. Commenter la carte de dose (cible vs hors cible) et le bilan affiché.

## Architecture

Chaque module a **une seule responsabilité** et reçoit ses paramètres de `config.yaml` (via `src/config.py`) : aucune valeur physique n'est écrite en dur dans le code.

```
config.yaml            tous les paramètres, statut [A]/[V]/[S]/[M]
src/
  config.py            lecture + validation de config.yaml, variantes (with_overrides)
  eye.py               géométrie : cavité, cible, rétine, contacts, rebond
  field.py             couple m×B, fréquence de décrochage, équation d'Adler
  robot.py             Stokes, Brownien, propulsion, bruit d'actionnement
  sensor.py            mesures bruitées toutes les Ts secondes
  kalman.py            filtre de Kalman 2D vectorisé
  controller.py        commande vers la cible + règles de déclenchement A / B
  drug.py              libération 1er ordre + diffusion 2D, doses
  simulation.py        boucle principale (N essais en parallèle)
  montecarlo.py        balayages Monte Carlo (partagés par experiments/ et app/)
  plots.py             figures et animation matplotlib (n'appelle jamais plt.show)
experiments/           un script par expérience (sections 7 et 8 du plan)
app/                   interface web Streamlit
  streamlit_app.py     point d'entrée : configuration + navigation
  vues/                une page par partie de la soutenance
  figures.py           figures Plotly (mise en forme uniquement)
  core.py              calculs mis en cache (appelle src/, ne réécrit rien)
demo/                  démo matplotlib + plan B (resultats_precalcules/)
tests/                 tests pytest (physique, Kalman, conservation, reproductibilité)
docs/                  sources des paramètres, références
```

Flux de données dans un pas de temps (`src/simulation.py`) :

```
             x_hat, P                    direction, f
 kalman.py ───────────► controller.py ──────────────► robot.py ──► x_true
     ▲                       │ libérer ?                (field.py : décrochage)
     │  z (toutes les Ts)    ▼                              │
 sensor.py ◄──────────── drug.py (après la mission)  ◄──────┘
```

Conventions :
- **Unités SI** partout ; les figures affichent des mm et des µm.
- `x_true` (vérité, connue du seul simulateur) et `x_hat` (estimation) ne sont jamais mélangés.
- Tout est **vectorisé** sur N essais (tableaux `(N, 2)`), ce qui rend le Monte Carlo rapide (200 essais ≈ 1 s).
- Graine aléatoire fixée dans `config.yaml` : mêmes paramètres = mêmes résultats.

## Écarts par rapport au plan, et choix de modélisation

- **`src/config.py`** a été ajouté : seul module qui lit le YAML. Il valide les paramètres et crée les variantes de configuration pour les balayages.
- **Bruit d'actionnement** (`robot.actuation_diffusivity`) : pour un robot de 10 µm, le Brownien est minuscule (~0,04 µm/s). Sans autre source d'aléa, la localisation ne servirait à rien. Ce bruit représente un milieu hétérogène et un champ imparfait ; il est proportionnel à la vitesse, et le filtre de Kalman le connaît (matrice Q).
- **Rayon de déclenchement** `r_trigger` (0,7 mm) plus petit que la zone cible `r_target` (1 mm). Avec un seuil égal à `r_target`, le robot libérerait exactement au bord de la zone, et une erreur minime suffirait à rater la cible. Le seuil `sigma_max` de la règle B vaut un tiers de la marge (3σ = 0,3 mm).
- **Décrochage dans la boucle** : le contrôleur suppose le régime synchrone ; si `field.freq_ratio > 1`, le robot va moins vite que prévu et le filtre doit se corriger avec les mesures (expérience 3).
- **Diffusion** calculée sur une fenêtre autour des points de libération (le médicament diffuse d'environ 0,6 mm en 30 min). La masse reste exactement conservée (testé).

## Résultats de référence (200 essais par point)

| σ_meas | Succès règle A | Succès règle B | Temps règle B | Dose hors cible A / B |
|---|---|---|---|---|
| 50 µm | 100 % | 100 % | 197 s | 28,8 / 28,8 |
| 500 µm | 99 % | 100 % | 212 s | 33,8 / 35,0 |
| 1 mm | 92 % | 100 % | 280 s | 40,1 / 36,7 |
| 2 mm | 79 % | 100 % | 571 s | 57,8 / 37,0 |

La règle B garde 100 % de succès et limite la dose hors cible, au prix d'une mission plus longue : c'est le compromis à discuter à l'oral.
