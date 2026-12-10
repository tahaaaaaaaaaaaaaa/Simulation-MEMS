# Plan de projet : simulation d'un microrobot médical dans l'œil

> Projet de simulation en Python, présenté et manipulé en direct devant l'encadrant et les collègues.
> Référence principale : Sitti et al., « Biomedical Applications of Untethered Mobile Milli/Microrobots », *Proceedings of the IEEE*, vol. 103, no. 2, février 2015.
> Les durées sont indicatives, en séances de travail d'environ 2 à 3 h. Les dates sont à renseigner dans la section 11.

---

## 1. Objectif

Simuler, avec des modèles volontairement simples, les défis techniques d'un microrobot médical guidé par champ magnétique, chargé de délivrer un médicament sur une cible précise dans l'œil.

Le simulateur enchaîne trois blocs : **mesurer → décider → agir**.

1. **Mesurer** : localiser le robot à partir de mesures bruitées (filtre de Kalman).
2. **Décider** : piloter le robot vers la cible et décider quand libérer (règle de déclenchement).
3. **Agir** : libérer le médicament et mesurer la dose reçue par la cible et en dehors.

Message central de la démonstration : **le contrôleur n'agit que sur la position estimée, jamais sur la position réelle.** Un bruit de mesure élevé dégrade la précision de la libération.

### Objectifs pédagogiques (pour la soutenance)
- Montrer qu'on comprend la physique à bas Reynolds (pas d'inertie, traînée de Stokes, agitation brownienne).
- Montrer la limite du guidage magnétique (fréquence de décrochage).
- Montrer l'effet de l'incertitude de localisation sur la sécurité et l'efficacité thérapeutique.
- Relier chaque module à un défi identifié dans l'article de référence.

---

## 2. Scénario

| Élément | Choix |
|---|---|
| Milieu | Cavité sphérique (le vitré), fluide visqueux sans flux |
| Géométrie de départ | Coupe 2D (disque), extension 3D possible en fin de projet |
| Point de départ | Robot injecté à l'avant de la cavité |
| Cible | Zone de la paroi rétinienne au fond de l'œil (disque de rayon `r_target`) |
| Mission | Atteindre la zone, puis libérer le médicament si la position est fiable |
| Contrainte de sécurité | Ne pas s'approcher de la rétine hors de la zone cible (marge `d_safe`) |

### Justification dans l'article
- Applications intraoculaires citées : capteur d'oxygène magnétique intraoculaire (réf. [87], [145]) et micro-robot pour la chirurgie intraoculaire (réf. [103]).
- Fluide stagnant : Fig. 7 (essaim dans les zones de fluide stagnant du corps).
- Défis directement simulés : Mobilité (III-D), Localisation (III-F), Thérapie ciblée (II-C), Conception (III-A), Sécurité (III-H).

---

## 2 bis. Contexte clinique

> L'article de référence ne nomme aucune pathologie ophtalmique précise : il cite l'œil comme site de livraison de médicaments (réf. [93]), de mesure d'oxygène intraoculaire (réf. [87], [145]) et de chirurgie près de la rétine (réf. [103]). Le contenu ci-dessous vient de connaissances générales et **doit être vérifié dans la littérature ophtalmique avant la soutenance**.

### Pathologie de référence : DMLA humide (dégénérescence maculaire liée à l'âge)

- **Cible** : la macula, zone centrale de la rétine au fond de l'œil, ce qui correspond à la zone cible du simulateur.
- **Traitement actuel** : injections intravitréennes répétées d'un médicament anti-VEGF, à intervalles de l'ordre de 1 à 2 mois (médicaments et rythmes à vérifier). Le médicament est injecté dans le vitré et diffuse ensuite vers la rétine, donc une partie se disperse hors de la zone utile.
- **Apport espéré d'un microrobot** : délivrer le médicament près de la macula, avec une dose plus concentrée et moins de perte hors cible. Cela rejoint l'enjeu général de la thérapie ciblée décrit dans l'article (II-C) : plus de substance au bon endroit, moins d'effets ailleurs, meilleur contrôle de la cinétique de libération.
- **Risque qui justifie la contrainte de sécurité** : la rétine est fragile, d'où la marge `d_safe` et le compteur de contacts avec la paroi (sections 3 et 6.7).

### Autres pathologies envisageables

| Pathologie | Intérêt pour le projet | Limite |
|---|---|---|
| Œdème maculaire diabétique | Même cible (macula) et même logique de livraison que la DMLA humide | Aucune particulière pour le modèle |


### Formulation à utiliser à l'oral

Présenter le scénario comme **« inspiré de la DMLA humide »** et non comme une application cliniquement validée : les microrobots restent au stade de la recherche et le modèle est volontairement simplifié.

### Impact sur les paramètres

- `r_target` : s'appuyer sur la taille de la macula (de l'ordre de quelques millimètres) et de la fovéa (environ 1,5 mm), valeurs [V] à vérifier.
- `d_safe` : à justifier par la fragilité de la rétine, valeur à choisir et à discuter.
- `k_rel` et `D_drug` : à sourcer pour un médicament intravitréen réaliste (voir section 13).

---

## 3. Hypothèses et simplifications (à énoncer clairement à l'oral)

1. Le vitré est approximé par un **fluide newtonien plus visqueux que l'eau**. Le vrai milieu est un gel viscoélastique : c'est une limite assumée.
2. Robot sphérique de rayon `a`, dynamique **suramortie** (pas d'inertie) : `v = F / ξ` avec `ξ = 6πηa`.
3. Champ magnétique externe supposé parfaitement contrôlable (pas de modèle de bobines).
4. Pas de mouvements de l'œil (saccades) dans la version de base ; perturbation externe en extension.
5. Capteur : mesure de position bruitée à cadence faible, bruit gaussien indépendant.
6. Libération du médicament : modèle cinétique du premier ordre suivi d'une diffusion simple.

---

## 4. Paramètres

Légende : **[A]** valeur ou ordre de grandeur issu de l'article ; **[V]** connaissance générale à vérifier ; **[S]** à sourcer dans la littérature.

| Paramètre | Symbole | Valeur de départ | Statut |
|---|---|---|---|
| Rayon de la cavité | `R_eye` | ≈ 12 mm | [V] |
| Rayon du robot | `a` | 5 à 50 µm | [S] |
| Viscosité du fluide | `η` | à choisir, supérieure à l'eau (1 mPa·s) | [S] |
| Température | `T` | 310 K | [V] |
| Vitesse de nage typique | `v0` | 10 à 200 µm/s | [A] (ex. E. coli ≈ 30 µm/s, bactéries magnétotactiques jusqu'à 200 µm/s) |
| Champ magnétique | `B` | quelques mT | [A] (ordres de grandeur : < 3,5 mT et < 10 mT dans des exemples de l'article) |
| Fréquence de décrochage | `f_so` | dépend de `m`, `B`, `ξ_r` | modèle, section 6 |
| Cadence du capteur | `Ts` | 0,5 à 1 s | [A] pour la fluoroscopie (1 à 2 images/s) ; imagerie de l'œil à préciser [S] |
| Bruit de mesure | `σ_meas` | quelques µm à dizaines de µm | [S] |
| Rayon de la cible | `r_target` | 0,5 à 2 mm | à choisir |
| Marge de sécurité rétine | `d_safe` | à choisir | à choisir |
| Constante de libération | `k_rel` | à choisir | [S] |
| Coefficient de diffusion du médicament | `D_drug` | à choisir | [S] |

**Tâche récurrente** : chaque valeur [V] ou [S] doit être sourcée avant la soutenance ; mettre la source dans `docs/parametres.md`.

---

## 5. Architecture du code

```
microrobot_oeil/
├── plan.md
├── README.md
├── config.yaml                # tous les paramètres (section 4)
├── requirements.txt           # numpy, scipy, matplotlib, pyyaml
├── src/
│   ├── eye.py                 # géométrie, cible, paroi, collision
│   ├── robot.py               # dynamique suramortie, Brownien, décrochage
│   ├── field.py               # champ magnétique, couple, fréquence
│   ├── sensor.py              # mesure bruitée à cadence Ts
│   ├── kalman.py              # filtre de Kalman 2D
│   ├── controller.py          # suivi de cible, règle de déclenchement
│   ├── drug.py                # libération + diffusion, dose
│   ├── simulation.py          # boucle principale
│   └── plots.py               # figures et animation
├── experiments/
│   ├── exp1_brownian.py
│   ├── exp2_stepout.py
│   ├── exp3_guidage.py
│   ├── exp4_kalman.py
│   └── exp5_declenchement.py  # comparaison des règles, Monte Carlo
├── demo/
│   ├── demo_live.py           # script de la démonstration en direct
│   └── resultats_precalcules/ # figures et vidéo de secours
├── tests/
└── docs/
    ├── parametres.md          # sources des valeurs
    └── references.md
```

---

## 5 bis. Environnement technique

### Choix du langage : Python seul

Le projet est une simulation scientifique de taille modeste, avec beaucoup de graphes et une démonstration en direct. Un seul langage suffit pour tout : modèles, expériences, tests et démo.

### Bibliothèques

| Besoin | Bibliothèque |
|---|---|
| Calcul numérique, Brownien, filtre de Kalman | `numpy`, `scipy` |
| Diffusion du médicament (différences finies) | `numpy` (`scipy.sparse` si la grille grossit) |
| Figures et animation | `matplotlib` (`FuncAnimation`) |
| Curseurs pour la démo en direct | `matplotlib.widgets` |
| Configuration | `pyyaml` |
| Tests | `pytest` |
| Accélération des boucles Monte Carlo (si nécessaire) | `numba` |

### Mise en place

- Python 3.10 ou plus récent, dans un environnement virtuel (`python -m venv .venv`).
- Dépendances listées dans `requirements.txt` ; figer les versions réellement utilisées (`pip freeze`) avant la soutenance pour que la démo se comporte à l'identique sur l'ordinateur de présentation.
- Graines aléatoires dans `config.yaml` pour la reproductibilité.
- Boucle de simulation vectorisée dès le départ (tableaux `numpy` pour les essais Monte Carlo) : c'est ce qui évite le plus souvent d'avoir besoin de `numba`.
- Dépôt Git avec un `.gitignore` (environnement virtuel, caches, sorties volumineuses).

### Alternatives envisagées

| Option | Quand l'envisager |
|---|---|
| `streamlit` ou `dash` (toujours en Python) | Démo sous forme de page web avec curseurs, au prix d'une dépendance et d'un risque de panne supplémentaires |
| MATLAB | Si l'école le fournit et que l'encadrant l'utilise ; moins pratique pour un dépôt partagé |
| Julia | Agréable pour la diffusion et les EDO, mais coût d'apprentissage sans gain net à cette échelle |
| C++ ou Rust | Seulement si la version 3D avec essaim devient trop lente, ce que `numba` devrait suffire à éviter |
| TypeScript / JavaScript | Seulement pour une démo dans le navigateur, qui obligerait à réécrire les modèles |

### Lien avec les phases

- Phase 0 : création du dépôt, de l'environnement virtuel et de `requirements.txt`.
- Phase 6 : profiler la simulation et n'ajouter `numba` que si le Monte Carlo est trop lent.
- Phase 8 : figer les versions et tester la démo sur l'ordinateur de présentation.

---

## 6. Modèles à implémenter

### 6.1 Dynamique à bas Reynolds
- Traînée de Stokes : `ξ = 6πηa`, vitesse `v = F / ξ`.
- Nombre de Reynolds : `Re = ρ v a / η` (à calculer et afficher pour justifier l'absence d'inertie).

### 6.2 Mouvement brownien
- Diffusion : `D = k_B T / (6πηa)`.
- Pas de simulation : `Δx = v·dt + sqrt(2·D·dt)·N(0,1)` sur chaque axe.
- Vérification : `MSD(t) = 4·D·t` en 2D.

### 6.3 Guidage magnétique et décrochage
- Couple : `τ = m × B`.
- Modèle simple de robot en rotation synchrone avec le champ tournant : le robot suit le champ tant que la fréquence est inférieure à une fréquence de décrochage (de l'ordre de `m·B / (2π·ξ_r)`, `ξ_r` = coefficient de traînée en rotation). Au-delà, la vitesse moyenne chute. L'article mentionne ce comportement de type « roll-off » dans la section Mobilité.
- Résultat attendu : courbe vitesse vs fréquence avec un maximum au décrochage.

### 6.4 Capteur et filtre de Kalman
- Mesure : `z_k = x_k + bruit(σ_meas)`, disponible toutes les `Ts` secondes seulement.
- État : position 2D (puis position + vitesse en variante).
- Prédiction : `x̂⁻ = x̂ + u·dt`, `P⁻ = P + Q` avec `Q = 2·D·dt·I`.
- Mise à jour à la réception d'une mesure : gain `K = P⁻ (P⁻ + R)⁻¹`.
- Variantes : retard de mesure, deux capteurs fusionnés (multimodal, cf. article III-F).

### 6.5 Contrôleur et règle de déclenchement
- Commande : champ orienté vers la cible à partir de `x̂`.
- Règle A (naïve) : libérer si `‖x̂ − cible‖ < r_target`.
- Règle B (conditionnelle) : libérer si `‖x̂ − cible‖ < r_target` **et** incertitude `sqrt(λmax(P)) < σ_max`.
- Lien avec l'article : faux positifs et faux négatifs, portes logiques multi-marqueurs (III-A).

### 6.6 Libération et dose
- Masse libérée : `M(t) = M0·(1 − exp(−k_rel·(t − t_trigger)))`.
- Diffusion 2D par différences finies dans la cavité.
- Dose cible : intégrale (dans le temps) de la concentration sur le disque cible. Dose hors cible : intégrale ailleurs, avec une attention particulière à la zone proche de la rétine.

### 6.7 Sécurité
- Compteur de contacts avec la paroi hors zone cible.
- Distance minimale à la rétine pendant la mission.

---

## 7. Phases détaillées

| Phase | Contenu | Livrables | Critère de validation | Durée indicative |
|---|---|---|---|---|
| **0. Cadrage et lecture** | Lecture ciblée de l'article (sections II-C, III-A/D/E/F/H), fiche de paramètres, dépôt de code initialisé | `docs/parametres.md`, `docs/references.md`, squelette du projet | Toutes les valeurs sont classées [A]/[V]/[S] | 2 séances |
| **1. Bas Reynolds et Brownien** | `eye.py`, `robot.py` : traînée de Stokes, marche aléatoire, cavité 2D avec rebond sur la paroi | Trajectoires, MSD | MSD simulée ≈ `4Dt` (écart < 5 % sur beaucoup de trajectoires) | 2 séances |
| **2. Décrochage magnétique** | `field.py` : couple, robot synchrone, balayage de fréquence | Courbe vitesse vs fréquence | Maximum net au décrochage, chute au-delà | 2 séances |
| **3. Guidage en boucle fermée** | `controller.py` : suivi de la cible avec la position vraie (cas idéal) | Animation de trajectoire, temps d'arrivée | Le robot atteint la cible malgré le Brownien dans > 95 % des essais | 2 séances |
| **4. Capteur et Kalman** | `sensor.py`, `kalman.py` : mesures lentes et bruitées, estimation | Erreur d'estimation vs temps | Erreur Kalman < erreur de mesure brute ; covariance cohérente avec l'erreur réelle | 3 séances |
| **5. Libération et dose** | `drug.py` : cinétique et diffusion, règles A et B | Cartes de concentration, dose cible vs hors cible | Conservation de la masse ; la règle B réduit la dose hors cible vs règle A | 3 séances |
| **6. Expériences Monte Carlo** | Balayage de `σ_meas`, de `Ts`, du seuil `σ_max`, de la taille du robot | Figures de synthèse (taux de succès, dose, contacts paroi) | Au moins 100 essais par point, barres d'erreur | 2 séances |
| **7. Extensions (selon le temps)** | Retard de mesure, perturbation d'œil, 3D, essaim avec seuil de densité (quorum sensing, III-G) | Une ou deux extensions fonctionnelles | Chaque extension a une figure dédiée | 3 séances |
| **8. Préparation de la soutenance** | Démo live, diapositives, plan B, répétition | `demo/`, présentation, vidéo de secours | Répétition chronométrée sans erreur | 3 séances |

---

## 8. Expériences et métriques

### Métriques principales
- **Taux de succès** : fraction des essais où la libération se produit dans la zone cible.
- **Dose cible** et **dose hors cible** (et leur rapport).
- **Distance finale à la cible** à la libération.
- **Contacts paroi** hors zone cible (indicateur de sécurité).
- **Temps de mission** jusqu'à la libération.
- **Erreur d'estimation** (RMSE du filtre) et cohérence statistique de `P`.

### Expériences
1. **Brownien** : MSD vs théorie, selon la taille du robot.
2. **Décrochage** : vitesse vs fréquence, selon `B`.
3. **Guidage idéal vs estimé** : même mission, avec position vraie puis position estimée.
4. **Kalman** : erreur selon `σ_meas` et `Ts`.
5. **Déclenchement** : règle A vs règle B, taux de succès et dose hors cible selon `σ_meas`.

Chaque point de balayage : au moins 100 essais avec graine aléatoire fixée pour la reproductibilité.

---

## 9. Plan de validation

- **Test physique 1** : MSD brownienne = `4Dt` en 2D.
- **Test physique 2** : sans bruit ni Brownien, le robot suit une ligne droite à la vitesse attendue.
- **Test Kalman** : sans bruit de mesure, l'estimation colle à la vérité ; avec bruit, la RMSE est inférieure au bruit brut.
- **Test conservation** : la masse totale de médicament reste constante dans la diffusion (hors pertes aux bords, à définir).
- **Test reproductibilité** : mêmes graines, mêmes résultats.
- Tests automatiques dans `tests/` (pytest).

---

## 10. Présentation devant le prof et les collègues

### Format proposé (≈ 15 à 20 min)
1. **Contexte (2 min)** : pourquoi les microrobots médicaux, quels défis (appuyé sur l'article).
2. **Scénario (2 min)** : l'œil, la cible, la mission.
3. **Modèles (4 min)** : bas Reynolds, Brownien, décrochage, Kalman, règle de déclenchement. Une figure par modèle.
4. **Démonstration en direct (5 min)** : voir ci-dessous.
5. **Résultats (3 min)** : balayage du bruit, comparaison règle A vs règle B.
6. **Limites et suite (2 min)** : hypothèses, ce qu'il faudrait pour aller plus loin.
7. **Questions (5 min)**.

### Scénario de démo en direct
1. Lancer une mission avec bruit faible : le robot atteint la cible, libération correcte.
2. Augmenter le bruit de mesure (curseur ou paramètre en ligne de commande) : la règle A libère au mauvais endroit.
3. Passer à la règle B : le robot attend que l'incertitude baisse avant de libérer.
4. Montrer la carte de dose cible vs hors cible.

Prévoir une interface simple pour manipuler en direct : paramètres modifiables en ligne de commande ou curseurs matplotlib, et une animation qui s'exécute en moins de 30 secondes.

### Plan B
- Figures et vidéo pré-calculées dans `demo/resultats_precalcules/`.
- Environnement testé sur l'ordinateur de présentation avant le jour J.

### Questions probables à préparer
- Pourquoi un fluide newtonien pour le vitré ? (limite assumée, extension possible)
- D'où viennent les valeurs des paramètres ? (tableau section 4, sources dans `docs/parametres.md`)
- Que se passe-t-il si la cible bouge ? (extension : perturbation)
- Quelle imagerie réelle pour localiser le robot dans l'œil ? (à documenter)
- Quelles sont les limites de sécurité du champ magnétique ? (article III-H : champs statiques, dose de rayonnement, ultrasons)
- Pourquoi un filtre de Kalman et pas autre chose ? (modèle linéaire, bruit gaussien, simplicité)

---

## 11. Calendrier (à compléter)

| Jalon | Date cible |
|---|---|
| Fin de la phase 0 (cadrage) | à définir |
| Fin de la phase 3 (guidage idéal) | à définir |
| Fin de la phase 5 (libération et dose) | à définir |
| Fin des expériences (phase 6) | à définir |
| Début de la préparation de la soutenance (phase 8) | à définir |
| Date de la soutenance | à définir |

Règle : prévoir au minimum une semaine entre la fin des expériences et la soutenance pour la répétition.

---

## 12. Risques et parades

| Risque | Parade |
|---|---|
| Paramètres mal sourcés, remis en cause à l'oral | Fiche `docs/parametres.md` tenue à jour dès la phase 0 |
| Simulation trop lente pour la démo | Limiter le nombre d'essais en live, résultats Monte Carlo pré-calculés |
| Trop d'ambition (3D, essaim) | Extensions seulement après phase 6, noyau 2D prioritaire |
| Résultat « trop beau » non expliqué | Tests de validation (section 9), discussion des limites |
| Panne le jour J | Plan B (vidéo, figures), environnement testé à l'avance |
| Confusion entre vérité et estimation dans le code | Variables nommées `x_true` et `x_hat`, jamais mélangées |

---

## 13. Références

### Article principal
- M. Sitti et al., « Biomedical Applications of Untethered Mobile Milli/Microrobots », *Proc. IEEE*, vol. 103, no. 2, pp. 205–224, 2015. DOI : 10.1109/JPROC.2014.2385105.

### À consulter en priorité (titres tirés de la liste de références de l'article)
- [167] E. M. Purcell, « Life at low Reynolds number », *Am. J. Phys.*, 1977.
- [33] C. Pawashe, S. Floyd, M. Sitti, modélisation d'un microrobot magnétique non attaché, *Int. J. Robot. Res.*, 2009.
- [34] L. Zhang et al., propriétés de nage des flagelles bactériens artificiels, *Nano Lett.*, 2009.
- [87] O. Ergeneman et al., capteur optique d'oxygène magnétique intraoculaire, *IEEE Sensors J.*, 2008.
- [103] F. Ullrich et al., micro-robots pour la chirurgie intraoculaire, *Invest. Ophthalmol. Vis. Sci.*, 2013.
- [145] O. Ergeneman et al., mesure d'oxygène in vitro avec des micro-robots intraoculaires, *IEEE Trans. Biomed. Eng.*, 2012.
- [198] E. Diller, M. Sitti, « Micro-scale mobile robotics », *Foundations and Trends in Robotics*, 2013.

### À chercher hors de l'article
- Propriétés physiques du vitré (viscosité, viscoélasticité).
- Techniques d'imagerie et de localisation pour l'œil.
- Cinétique de libération pour un médicament intravitréen réaliste.

---

## 14. Checklist avant la soutenance

- [ ] Tous les paramètres sourcés dans `docs/parametres.md`
- [ ] Tests automatiques au vert
- [ ] Figures de synthèse générées et lisibles (axes, unités, légendes)
- [ ] Démo live répétée au moins deux fois, durée mesurée
- [ ] Plan B prêt (vidéo + figures)
- [ ] Diapositives alignées sur les sections 10
- [ ] Liste des limites et hypothèses prête à être énoncée
- [ ] Réponses aux questions probables préparées
