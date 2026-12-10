# Paramètres du simulateur et leurs sources

> Tâche récurrente (plan.md, section 4) : chaque valeur **[V]** ou **[S]** doit être sourcée avant la soutenance.
> Les valeurs ci-dessous sont celles de `config.yaml`. La colonne « Source » est à compléter : **aucune source n'a encore été vérifiée**.

Légende : **[A]** issu de l'article de Sitti et al. 2015 · **[V]** connaissance générale à vérifier · **[S]** à sourcer · **[M]** choix de modélisation.

## Géométrie de l'œil (`eye`)

| Paramètre | Clé | Valeur | Statut | Source / justification |
|---|---|---|---|---|
| Rayon de la cavité | `R_eye` | 12 mm | [V] | à compléter |
| Rayon de la zone cible | `r_target` | 1 mm | [V] | taille de la macula / fovéa (~1,5 mm de diamètre) : à vérifier |
| Marge de sécurité rétine | `d_safe` | 0,3 mm | [M] | fragilité de la rétine : à discuter |
| Étendue de la rétine | `retina_half_angle_deg` | 120° depuis le pôle postérieur | [V] | position de l'ora serrata : à vérifier |
| Point d'injection | `start_angle_deg`, `start_depth` | 140°, 2 mm sous la paroi | [M] | injection à l'avant (pars plana) |
| Retrait du point visé | `aim_standoff` | 0,3 mm | [M] | ne pas toucher la rétine |

## Fluide (`fluid`)

| Paramètre | Clé | Valeur | Statut | Source / justification |
|---|---|---|---|---|
| Viscosité | `eta` | 50 mPa·s | [S] | vitré = gel viscoélastique, valeur newtonienne équivalente à trouver |
| Masse volumique | `rho` | 1005 kg/m³ | [V] | à compléter |
| Température | `T` | 310 K | [V] | température corporelle |

## Robot (`robot`) et champ (`field`)

| Paramètre | Clé | Valeur | Statut | Source / justification |
|---|---|---|---|---|
| Rayon du robot | `a` | 10 µm | [S] | à compléter |
| Bruit d'actionnement | `actuation_diffusivity` | 2·10⁻⁹ m²/s | [M] | représente milieu hétérogène et champ imparfait ; réglé pour que la localisation compte |
| Champ magnétique | `B` | 5 mT | [A] | ordres de grandeur < 3,5 mT et < 10 mT cités dans l'article |
| Aimantation | `magnetization` | 4,8·10⁵ A/m (nickel) | [V] | à compléter |
| Fraction magnétique | `magnetic_fraction` | 1 % | [M] | règle f_so ≈ 12,7 Hz |
| Pas d'avance | `pitch` | 9 µm/tour | [M] | donne v_max ≈ 115 µm/s, dans la plage [A] 10 à 200 µm/s |
| Fréquence commandée | `freq_ratio` | 0,9 × f_so | [M] | rester sous le décrochage |

**Grandeurs dérivées** (calculées par `src/robot.py`) : f_so ≈ 12,7 Hz, v_max ≈ 115 µm/s, Re ≈ 2·10⁻⁵, D brownien ≈ 4,5·10⁻¹⁶ m²/s.

## Capteur (`sensor`) et contrôleur (`controller`)

| Paramètre | Clé | Valeur | Statut | Source / justification |
|---|---|---|---|---|
| Période du capteur | `Ts` | 1 s | [A] | fluoroscopie 1 à 2 images/s ; imagerie de l'œil à préciser [S] |
| Bruit de mesure | `sigma_meas` | 50 µm (balayé jusqu'à 2 mm) | [S] | à compléter selon la modalité (OCT, ultrasons...) |
| Incertitude initiale | `sigma_init` | 200 µm | [M] | précision de l'injection |
| Rayon de déclenchement | `r_trigger` | 0,7 mm | [M] | marge de 0,3 mm sous `r_target` |
| Seuil d'incertitude (règle B) | `sigma_max` | 0,1 mm | [M] | 3σ = marge de 0,3 mm |
| Rayon de ralentissement | `slow_radius` | 1 mm | [M] | réglage du contrôleur |

## Médicament (`drug`)

| Paramètre | Clé | Valeur | Statut | Source / justification |
|---|---|---|---|---|
| Constante de libération | `k_rel` | 0,01 s⁻¹ (τ = 100 s) | [S] | à compléter |
| Diffusion du médicament | `D_drug` | 10⁻¹⁰ m²/s | [S] | anti-VEGF dans le vitré : à compléter |
| Bande « proche rétine » | `retina_band` | 0,5 mm | [M] | définition de la dose hors cible |
