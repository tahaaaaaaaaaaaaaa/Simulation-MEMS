"""
Expérience 4 : capteur lent et bruité + filtre de Kalman (phase 4).

Questions :
  1. Sur une mission, l'erreur du filtre est-elle plus petite que l'erreur des
     mesures brutes ? L'enveloppe d'incertitude du filtre contient-elle l'erreur ?
  2. Comment la précision (RMSE) dépend-elle du bruit sigma_meas et de la
     période Ts du capteur ?
  3. La covariance P est-elle cohérente ? On utilise le NEES moyen
     (e^T P^-1 e), qui doit valoir 2 (dimension de l'état) si P décrit
     correctement l'erreur réelle.

Critères (plan.md, phase 4) : erreur Kalman < erreur de mesure brute ;
covariance cohérente avec l'erreur réelle.

Point d'interprétation (question probable à l'oral) : la RMSE du filtre est
calculée à CHAQUE pas de temps, y compris entre deux mesures, alors qu'une
mesure brute n'existe qu'une fois toutes les Ts secondes. Entre deux mesures
le robot dérive (bruit d'actionnement, ~60 µm en 1 s). Avec un capteur très
précis (20 µm), cette dérive domine : la RMSE du filtre dépasse alors
l'erreur d'une mesure isolée. Avec un capteur bruité (cas réaliste), le
filtre est nettement meilleur que les mesures brutes, car il les moyenne.

Lancement : python experiments/exp4_kalman.py [--show] [--quick] [--trials N]
"""

from _common import FIG_DIR, base_parser, setup_matplotlib


def main() -> None:
    args = base_parser(__doc__.splitlines()[1]).parse_args()
    setup_matplotlib(args.show)

    import matplotlib.pyplot as plt
    import numpy as np

    from src import load_config
    from src.plots import plot_estimation, save_figure
    from src.simulation import run_mission

    cfg = load_config(args.config)
    n = args.trials or (30 if args.quick else 100)

    # --- 1. Une mission détaillée, bruit élevé --------------------------------------
    sigma_demo = 1.0e-3
    c = cfg.with_overrides({"sensor.sigma_meas": sigma_demo})
    res = run_mission(c, 1, record=True)
    h = res.history
    err_kf = np.linalg.norm(h.x_hat[:, 0] - h.x_true[:, 0], axis=-1)
    idx = np.clip(np.searchsorted(h.t, h.t_meas), 0, len(h.t) - 1)
    err_meas = np.linalg.norm(h.z[:, 0] - h.x_true[idx, 0], axis=-1)
    print(f"Mission avec sigma_meas = {sigma_demo * 1e6:.0f} µm :")
    print(f"  erreur moyenne mesures brutes : {err_meas.mean() * 1e6:6.0f} µm")
    print(f"  erreur moyenne filtre Kalman  : {err_kf.mean() * 1e6:6.0f} µm "
          f"[{'OK' if err_kf.mean() < err_meas.mean() else 'ÉCHEC'}]")

    fig, axes = plt.subplots(1, 3, figsize=(16, 4.5))
    plot_estimation(axes[0], h, t_release=res.t_release[0])
    axes[0].set_title(f"Une mission (sigma_meas = {sigma_demo * 1e3:.1f} mm, Ts = {c.sensor.Ts:.1f} s)")
    axes[0].set_ylim(0, 3 * sigma_demo * 1e6)

    # --- 2. Balayage sigma_meas x Ts ------------------------------------------------
    sigmas = np.array([20e-6, 50e-6, 100e-6, 300e-6, 1e-3, 2e-3])
    Ts_values = [0.5, 1.0, 2.0] if not args.quick else [1.0]
    if args.quick:
        sigmas = sigmas[[0, 2, 4]]
    print(f"\nBalayage ({n} essais par point) : RMSE et NEES")
    for Ts in Ts_values:
        rmse, nees = [], []
        for s in sigmas:
            cc = cfg.with_overrides({"sensor.sigma_meas": s, "sensor.Ts": Ts})
            r = run_mission(cc, n, rng=np.random.default_rng(cc.sim.seed))
            summ = r.summary()
            rmse.append(summ["rmse_estimation_um"])
            nees.append(summ["nees_moyen"])
            print(f"  Ts = {Ts:.1f} s, sigma = {s * 1e6:6.0f} µm : RMSE = {rmse[-1]:6.0f} µm, "
                  f"NEES = {nees[-1]:.2f}")
        axes[1].loglog(sigmas * 1e6, rmse, "o-", label=f"Ts = {Ts:.1f} s")
        axes[2].semilogx(sigmas * 1e6, nees, "o-", label=f"Ts = {Ts:.1f} s")

    axes[1].loglog(sigmas * 1e6, sigmas * 1e6 * np.sqrt(2), "k--", lw=1,
                   label="erreur d'une mesure brute (√2·σ)")
    axes[1].set_xlabel("bruit de mesure sigma_meas (µm)")
    axes[1].set_ylabel("RMSE d'estimation (µm)")
    axes[1].set_title("Précision du filtre")
    axes[1].text(0.03, 0.97, "faible bruit : dérive entre deux\nmesures (Ts) dominante",
                 transform=axes[1].transAxes, va="top", fontsize=8, color="0.3")
    axes[1].legend(fontsize=8)
    axes[1].grid(alpha=0.3, which="both")

    axes[2].axhline(2.0, color="k", ls="--", lw=1, label="valeur idéale (2)")
    axes[2].set_xlabel("bruit de mesure sigma_meas (µm)")
    axes[2].set_ylabel("NEES moyen")
    axes[2].set_ylim(0, 4)
    axes[2].set_title("Cohérence de la covariance P")
    axes[2].legend(fontsize=8)
    axes[2].grid(alpha=0.3)

    fig.suptitle("Expérience 4 : localisation par filtre de Kalman")
    fig.tight_layout()
    print(f"\nFigure : {save_figure(fig, FIG_DIR / 'exp4_kalman.png')}")

    if args.show:
        plt.show()


if __name__ == "__main__":
    main()
