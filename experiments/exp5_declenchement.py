"""
Expérience 5 : règle de déclenchement A vs B, Monte Carlo (phases 5 et 6).

Question centrale du projet : quand le bruit de mesure augmente, que devient
la qualité de la libération selon la règle utilisée ?
  * Règle A (naïve)         : libère dès que x_hat est proche de la cible.
  * Règle B (conditionnelle): exige aussi une incertitude < sigma_max.

Métriques (plan.md, section 8), au moins 100 essais par point, barres d'erreur :
taux de succès, dose cible, dose hors cible, contacts paroi, temps de mission.

Par défaut on balaie sigma_meas. Autres balayages (phase 6) avec --param :
    --param Ts          période du capteur
    --param sigma_max   seuil de la règle B (règle B uniquement)
La taille du robot et la viscosité du vitré sont figées (config.yaml).

Lancement : python experiments/exp5_declenchement.py [--param sigma_meas] [--quick]
"""

from _common import FIG_DIR, base_parser, setup_matplotlib

# Pour chaque paramètre balayable : clé de config, valeurs, unité d'affichage, échelle log ?
SWEEPS = {
    "sigma_meas": ("sensor.sigma_meas", [50e-6, 200e-6, 500e-6, 1e-3, 1.5e-3, 2e-3], 1e6, "µm", True),
    "Ts": ("sensor.Ts", [0.5, 1.0, 2.0, 3.0, 5.0], 1.0, "s", False),
    "sigma_max": ("controller.sigma_max", [30e-6, 60e-6, 100e-6, 150e-6, 250e-6], 1e6, "µm", False),
}


def main() -> None:
    parser = base_parser(__doc__.splitlines()[1])
    parser.add_argument("--param", choices=sorted(SWEEPS), default="sigma_meas",
                        help="paramètre à balayer")
    parser.add_argument("--no-drug", action="store_true",
                        help="ne pas simuler la diffusion (plus rapide, pas de dose)")
    args = parser.parse_args()
    setup_matplotlib(args.show)

    import json

    import matplotlib.pyplot as plt
    import numpy as np

    from _common import binomial_error, sweep
    from src import load_config
    from src.plots import COLOR_RULE, plot_sweep, save_figure

    cfg = load_config(args.config)
    n = args.trials or (40 if args.quick else max(100, cfg.sim.n_trials))
    key, values, scale, unit, xlog = SWEEPS[args.param]
    if args.quick:
        values = values[::2]
    with_drug = not args.no_drug
    # Pour le balayage d'un paramètre autre que le bruit, on fixe un bruit
    # élevé pour que la différence entre les règles soit visible.
    extra = {} if args.param == "sigma_meas" else {"sensor.sigma_meas": 1.0e-3}
    rules = ["B"] if args.param == "sigma_max" else ["A", "B"]

    results = {}
    for rule in rules:
        print(f"\nRègle {rule} ({n} essais par point) :")
        results[rule] = sweep(cfg, key, values, n, with_drug=with_drug,
                              extra_overrides={**extra, "controller.rule": rule})

    # --- Figures ------------------------------------------------------------------
    panels = [("taux_succes", "taux de succès", True),
              ("essais_avec_contact", "fraction d'essais avec contact rétine", True),
              ("temps_mission_moyen_s", "temps de mission (s)", False)]
    if with_drug:
        panels += [("dose_cible", "dose cible (fraction·s)", False),
                   ("dose_hors_cible", "dose hors cible (fraction·s)", False)]
    fig, axes = plt.subplots(1, len(panels), figsize=(4.2 * len(panels), 4))
    x = np.array(values) * scale
    for rule, rows in results.items():
        for ax, (metric, label, is_rate) in zip(axes, panels):
            y = np.array([r[metric] for r in rows], dtype=float)
            if is_rate:
                yerr = binomial_error(y, n)
            elif metric == "temps_mission_moyen_s":
                yerr = np.array([r["t_mission_se"] for r in rows])
            else:
                yerr = np.array([r[metric + "_se"] for r in rows])
            plot_sweep(ax, x, y, yerr, label=f"règle {rule}", color=COLOR_RULE[rule], xlog=xlog)
            ax.set_xlabel(f"{args.param} ({unit})")
            ax.set_ylabel(label)
    axes[0].set_ylim(-0.05, 1.05)
    axes[0].legend()
    fig.suptitle(f"Expérience 5 : règle A vs règle B, balayage de {args.param} "
                 f"({n} essais/point, barres = ±1 erreur standard)")
    fig.tight_layout()
    print(f"\nFigure : {save_figure(fig, FIG_DIR / f'exp5_declenchement_{args.param}.png')}")

    # Résultats bruts en JSON (réutilisables pour les diapositives)
    out = FIG_DIR.parent / f"exp5_{args.param}.json"
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({r: [{k: float(v) for k, v in row.items()} for row in rows]
                   for r, rows in results.items()}, fh, indent=2)
    print(f"Données : {out}")

    if args.show:
        plt.show()


if __name__ == "__main__":
    main()
