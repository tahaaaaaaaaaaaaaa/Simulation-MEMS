"""
Expérience 1 : mouvement brownien et physique à bas Reynolds (phase 1).

Questions :
  1. La marche aléatoire simulée vérifie-t-elle MSD(t) = 4·D·t en 2D ?
     Critère de validation (plan.md, phase 1) : écart < 5 %.
  2. Le nombre de Reynolds est-il bien << 1 ? (justifie l'absence d'inertie)

La taille du robot et la viscosité du vitré sont figées (config.yaml) :
seul le robot de référence est étudié.

Le MSD (Mean Squared Displacement) est la moyenne, sur toutes les
trajectoires, du carré de la distance parcourue depuis le départ.

Lancement : python experiments/exp1_brownian.py [--show] [--quick]
"""

from _common import FIG_DIR, base_parser, setup_matplotlib


def main() -> None:
    args = base_parser(__doc__.splitlines()[1]).parse_args()
    setup_matplotlib(args.show)

    import matplotlib.pyplot as plt
    import numpy as np

    from src import load_config
    from src.plots import plot_msd, save_figure
    from src.robot import Robot, brownian_trajectories

    cfg = load_config(args.config)
    rng = np.random.default_rng(cfg.sim.seed)
    n_traj = 500 if args.quick else 4000

    # --- 1. Reynolds -----------------------------------------------------------
    robot = Robot(cfg.robot, cfg.fluid, cfg.field)
    print(f"Robot de référence : a = {robot.a * 1e6:.0f} µm, eta = {cfg.fluid.eta * 1e3:.0f} mPa·s, "
          f"v_max = {robot.v_max * 1e6:.0f} µm/s")
    print(f"  Reynolds = {robot.reynolds():.2e}  (<< 1 : pas d'inertie)")
    print(f"  D brownien = {robot.D:.2e} m²/s -> {np.sqrt(4 * robot.D) * 1e6:.3f} µm en 1 s")

    # --- 2. Vérification MSD = 4Dt ----------------------------------------------
    dt, n_steps = 0.1, 100
    t = np.arange(n_steps + 1) * dt
    traj = brownian_trajectories(n_traj, n_steps, dt, robot.D, rng)
    msd = np.mean(np.sum(traj**2, axis=-1), axis=1)
    # Erreur relative moyenne sur la seconde moitié de la fenêtre
    half = slice(n_steps // 2, None)
    rel_err = np.mean(np.abs(msd[half] / (4 * robot.D * t[half]) - 1))
    status = "OK" if rel_err < 0.05 else "ÉCART > 5 %"
    print(f"\nVérification MSD = 4Dt (fin de la fenêtre de 10 s) : "
          f"écart relatif = {rel_err * 100:.2f} %  [{status}]")

    fig, ax = plt.subplots(figsize=(5.5, 4.2))
    plot_msd(ax, t[::5], msd[::5], robot.D, label=f"(a = {robot.a * 1e6:.0f} µm)")
    ax.set_title(f"Robot de référence : le Brownien est minuscule ({n_traj} trajectoires)")
    ax.legend(fontsize=8)
    fig.suptitle("Expérience 1 : mouvement brownien à bas Reynolds")
    fig.tight_layout()
    path = save_figure(fig, FIG_DIR / "exp1_brownian.png")
    print(f"\nFigure : {path}")

    if args.show:
        plt.show()


if __name__ == "__main__":
    main()
