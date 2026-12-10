"""
Expérience 3 : guidage en boucle fermée, idéal vs estimé (phase 3).

Quatre versions de la MÊME mission (mêmes graines aléatoires) :
  1. IDÉAL     : le contrôleur voit la position réelle x_true ("oracle").
  2. ESTIMÉ    : le contrôleur ne voit que x_hat (filtre de Kalman), cas réaliste.
  3. BRUITÉ    : comme 2, avec un capteur très bruité (1,5 mm) et la règle A :
                 la libération se fait parfois hors de la zone cible.
  4. DÉCROCHÉ  : comme 2, mais la fréquence commandée dépasse f_so
                 (freq_ratio = 1.3) : le robot va beaucoup moins vite que ce
                 que croit le contrôleur -> le filtre prédit mal.

Critère de validation (plan.md, phase 3) : en guidage idéal, le robot atteint
la cible malgré le Brownien dans plus de 95 % des essais.

Lancement : python experiments/exp3_guidage.py [--show] [--quick] [--trials N]
"""

from _common import FIG_DIR, base_parser, setup_matplotlib


def main() -> None:
    args = base_parser(__doc__.splitlines()[1]).parse_args()
    setup_matplotlib(args.show)

    import matplotlib.pyplot as plt
    import numpy as np

    from src import load_config
    from src.eye import Eye
    from src.plots import plot_trajectory, save_figure
    from src.simulation import run_mission

    cfg = load_config(args.config)
    n = args.trials or (50 if args.quick else cfg.sim.n_trials)
    eye = Eye(cfg.eye, cfg.robot.a)

    cases = [
        ("Idéal (x_true)", cfg, True),
        ("Estimé (x_hat)", cfg, False),
        ("Estimé, bruit 1,5 mm, règle A",
         cfg.with_overrides({"sensor.sigma_meas": 1.5e-3, "controller.rule": "A"}), False),
        ("Estimé + décrochage (f = 1,3 f_so)", cfg.with_overrides({"field.freq_ratio": 1.3}), False),
    ]

    # --- Monte Carlo ------------------------------------------------------------
    print(f"{n} essais par cas :")
    for name, c, oracle in cases:
        res = run_mission(c, n, rng=np.random.default_rng(c.sim.seed), oracle=oracle)
        s = res.summary()
        verdict = ""
        if oracle:
            verdict = "  [OK > 95 %]" if s["taux_liberation"] > 0.95 else "  [ÉCHEC critère phase 3]"
        print(f"  {name:38s} : arrivée/libération {s['taux_liberation'] * 100:5.1f} %, "
              f"succès {s['taux_succes'] * 100:5.1f} %, temps {s['temps_mission_moyen_s']:6.1f} s, "
              f"RMSE {s['rmse_estimation_um']:6.0f} µm{verdict}")

    # --- Trajectoires d'un essai (vue d'ensemble + zoom sur la cible) -------------
    fig, axes = plt.subplots(2, len(cases), figsize=(5 * len(cases), 9))
    for j, (name, c, oracle) in enumerate(cases):
        res = run_mission(c, 1, rng=np.random.default_rng(c.sim.seed), record=True, oracle=oracle)
        h = res.history
        plot_trajectory(axes[0, j], eye, h, t_release=res.t_release[0], legend=(j == 0))
        t_txt = f"{res.t_release[0]:.0f} s" if res.released[0] else "pas de libération"
        axes[0, j].set_title(f"{name}\nlibération : {t_txt}")
        plot_trajectory(axes[1, j], eye, h, t_release=res.t_release[0], zoom=True,
                        legend=False)
        ok = "DANS" if res.success[0] else "HORS de"
        axes[1, j].set_title(f"zoom : libération {ok} la zone cible")
    fig.suptitle("Expérience 3 : guidage en boucle fermée (noir = réel, bleu = estimé)")
    fig.tight_layout()
    print(f"\nFigure : {save_figure(fig, FIG_DIR / 'exp3_guidage.png')}")

    if args.show:
        plt.show()


if __name__ == "__main__":
    main()
