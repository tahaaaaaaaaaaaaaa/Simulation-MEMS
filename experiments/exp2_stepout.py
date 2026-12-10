"""
Expérience 2 : décrochage magnétique (step-out), phase 2.

Question : comment la vitesse de nage varie-t-elle avec la fréquence du
champ tournant, pour plusieurs amplitudes B ?

Résultat attendu (plan.md, section 6.3) : la vitesse croît linéairement avec
la fréquence (régime synchrone), atteint un MAXIMUM à la fréquence de
décrochage f_so = m·B / (2·pi·xi_r), puis CHUTE (le robot glisse).
On compare la formule analytique à l'intégration numérique de l'équation
du retard de phase.

Lancement : python experiments/exp2_stepout.py [--show] [--quick]
"""

from _common import FIG_DIR, base_parser, setup_matplotlib


def main() -> None:
    args = base_parser(__doc__.splitlines()[1]).parse_args()
    setup_matplotlib(args.show)

    import matplotlib.pyplot as plt
    import numpy as np

    from src import load_config
    from src.field import mean_rotation_frequency, simulate_rotation
    from src.plots import plot_stepout, save_figure
    from src.robot import Robot

    cfg = load_config(args.config)
    B_values = [2.0e-3, 5.0e-3, 10.0e-3]   # amplitudes testées (T) ; < 10 mT [A]

    fig, ax = plt.subplots(figsize=(7, 4.5))
    # Plage de fréquences : jusqu'à 3 fois la plus grande fréquence de décrochage.
    c_max = cfg.with_overrides({"field.B": max(B_values)})
    f_max = 3.0 * Robot(c_max.robot, c_max.fluid, c_max.field).f_so
    f = np.linspace(0.0, f_max, 300)
    f_num = np.linspace(0.5, f_max, 12 if args.quick else 30)

    for B in B_values:
        c = cfg.with_overrides({"field.B": B})
        robot = Robot(c.robot, c.fluid, c.field)
        v_ana = robot.pitch * mean_rotation_frequency(f, robot.f_so)
        v_num = robot.pitch * simulate_rotation(f_num, robot.f_so)
        # Vérification : écart entre numérique et analytique
        err = np.max(np.abs(v_num - robot.pitch * mean_rotation_frequency(f_num, robot.f_so)))
        print(f"B = {B * 1e3:4.1f} mT : f_so = {robot.f_so:6.2f} Hz, "
              f"v_max = {robot.v_max * 1e6:6.1f} µm/s, écart num/ana max = {err * 1e6:.2f} µm/s")
        plot_stepout(ax, f, v_ana, robot.f_so, f_num=f_num, v_numeric=v_num,
                     label=f"B = {B * 1e3:.0f} mT")

    ax.set_title("Expérience 2 : vitesse vs fréquence (pointillés = f_so)\n"
                 "traits : formule analytique, points : intégration numérique")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    print(f"\nFigure : {save_figure(fig, FIG_DIR / 'exp2_stepout.png')}")

    if args.show:
        plt.show()


if __name__ == "__main__":
    main()
