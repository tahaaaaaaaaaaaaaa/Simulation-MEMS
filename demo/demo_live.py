"""
demo_live.py : démonstration en direct devant l'encadrant (plan.md, section 10).

Interface matplotlib avec curseurs :
  * curseur "bruit de mesure" (échelle log, 10 µm à 3 mm)
  * curseur "période capteur Ts"
  * choix de la règle de déclenchement A / B
  * bouton "Nouvelle mission"  : nouvelle graine aléatoire
  * bouton "Rejouer"           : MÊME graine -> permet de comparer A et B
                                 exactement dans les mêmes conditions

Scénario conseillé (section 10) :
  1. bruit faible (50 µm), règle A -> libération correcte ;
  2. bruit fort (1,5 à 2 mm), règle A -> libération parfois hors cible
     (graine 5 par exemple) ;
  3. passer en règle B, "Rejouer" -> le robot attend que l'incertitude
     baisse avant de libérer ;
  4. commenter la carte de dose (cible vs hors cible) qui s'affiche à la fin.

Lancement :
    python demo/demo_live.py                       # interface interactive
    python demo/demo_live.py --sigma 1500 --rule A --seed 5
    python demo/demo_live.py --sigma 1500 --rule A --seed 5 --save demo/resultats_precalcules/a.gif
      (--save : pas de fenêtre, enregistre l'animation en GIF : plan B)
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def parse_args():
    p = argparse.ArgumentParser(description="Démo en direct du microrobot dans l'œil")
    p.add_argument("--sigma", type=float, default=50.0, help="bruit de mesure initial (µm)")
    p.add_argument("--Ts", type=float, default=None, help="période du capteur (s)")
    p.add_argument("--rule", choices=["A", "B"], default="A", help="règle de déclenchement")
    p.add_argument("--seed", type=int, default=None, help="graine aléatoire")
    p.add_argument("--save", default=None, help="enregistrer l'animation (GIF) sans interface")
    p.add_argument("--config", default=None, help="autre fichier de configuration")
    return p.parse_args()


class LiveDemo:
    """Fenêtre de démonstration : simulation + animation + carte de dose."""

    def __init__(self, cfg, sigma_um: float, Ts: float, rule: str, seed: int, interactive: bool,
                 n_frames: int = 160):
        import matplotlib.pyplot as plt

        self.plt = plt
        self.cfg = cfg
        self.seed = seed
        self.rule = rule
        self.interactive = interactive
        self.anim = None   # référence gardée : sinon l'animation est détruite
        self.n_frames = n_frames   # nb d'images de l'animation (durée de la démo)

        from src.eye import Eye
        self.eye = Eye(cfg.eye, cfg.robot.a)

        # --- Disposition de la fenêtre --------------------------------------------
        self.fig = plt.figure(figsize=(15, 8.2))
        self.fig.canvas.manager.set_window_title("Microrobot dans l'œil : démo")
        gs = self.fig.add_gridspec(2, 3, left=0.05, right=0.98, top=0.93,
                                   bottom=0.22 if interactive else 0.07,
                                   hspace=0.35, wspace=0.28, width_ratios=[1.25, 1, 1])
        self.ax_eye = self.fig.add_subplot(gs[:, 0])
        self.ax_zoom = self.fig.add_subplot(gs[0, 1])
        self.ax_err = self.fig.add_subplot(gs[0, 2])
        self.ax_dose = self.fig.add_subplot(gs[1, 1])
        self.ax_info = self.fig.add_subplot(gs[1, 2])
        self.cbar = None

        if interactive:
            self._build_widgets(sigma_um, Ts, rule)
        self.sigma_um, self.Ts = sigma_um, Ts

    # ------------------------------------------------------------------ widgets
    def _build_widgets(self, sigma_um, Ts, rule):
        import numpy as np
        from matplotlib.widgets import Button, RadioButtons, Slider

        ax_s = self.fig.add_axes([0.10, 0.12, 0.35, 0.03])
        ax_t = self.fig.add_axes([0.10, 0.07, 0.35, 0.03])
        ax_r = self.fig.add_axes([0.52, 0.04, 0.10, 0.12])
        ax_new = self.fig.add_axes([0.67, 0.09, 0.13, 0.06])
        ax_rep = self.fig.add_axes([0.82, 0.09, 0.13, 0.06])

        # Curseur logarithmique : la valeur interne est log10(sigma en µm)
        self.s_sigma = Slider(ax_s, "bruit σ_meas", 1.0, np.log10(3000), valinit=np.log10(sigma_um))
        self.s_sigma.valtext.set_text(f"{sigma_um:.0f} µm")
        self.s_sigma.on_changed(lambda v: self.s_sigma.valtext.set_text(f"{10 ** v:.0f} µm"))
        self.s_Ts = Slider(ax_t, "période Ts (s)", 0.2, 3.0, valinit=Ts, valstep=0.1)
        self.radio = RadioButtons(ax_r, ["règle A", "règle B"], active=0 if rule == "A" else 1)
        ax_r.set_title("déclenchement", fontsize=9)
        self.b_new = Button(ax_new, "Nouvelle mission")
        self.b_rep = Button(ax_rep, "Rejouer (même graine)")
        self.b_new.on_clicked(lambda _: self._on_run(new_seed=True))
        self.b_rep.on_clicked(lambda _: self._on_run(new_seed=False))

    def _on_run(self, new_seed: bool):
        if new_seed:
            self.seed += 1
        self.sigma_um = 10 ** self.s_sigma.val
        self.Ts = self.s_Ts.val
        self.rule = "A" if self.radio.value_selected == "règle A" else "B"
        self.run()

    # ------------------------------------------------------------- simulation
    def run(self):
        """Simule une mission complète puis lance son animation."""
        import numpy as np

        from src.drug import DrugModel
        from src.plots import animate_mission, draw_eye, plot_estimation, zoom_on_target
        from src.simulation import run_mission

        cfg = self.cfg.with_overrides({
            "sensor.sigma_meas": self.sigma_um * 1e-6,
            "sensor.Ts": self.Ts,
            "controller.rule": self.rule,
            "sim.seed": self.seed,
        })
        if self.anim is not None and self.anim.event_source is not None:
            self.anim.event_source.stop()

        # 1) Mission (navigation) : rapide, calculée avant l'animation
        res = run_mission(cfg, n_trials=1, record=True)
        self.res, self.cfg_run = res, cfg
        # 2) Médicament : calculé tout de suite, affiché à la fin de l'animation
        drug = DrugModel(cfg.drug, self.eye)
        doses = drug.simulate(np.nan_to_num(res.x_release_true), res.released)

        # 3) Remise à zéro des axes
        for ax in (self.ax_eye, self.ax_zoom, self.ax_err, self.ax_dose, self.ax_info):
            ax.clear()
        if self.cbar is not None:
            self.cbar.remove()
            self.cbar = None
        draw_eye(self.ax_eye, self.eye)
        draw_eye(self.ax_zoom, self.eye, show_labels=False)
        zoom_on_target(self.ax_zoom, self.eye)
        self.ax_zoom.set_title("Zoom sur la macula (cercle bleu = incertitude 95 %)", fontsize=10)
        self.ax_eye.set_title(f"Règle {self.rule} | σ_meas = {self.sigma_um:.0f} µm | "
                              f"Ts = {self.Ts:.1f} s | graine {self.seed}")
        self.ax_dose.set_title("Dose : en attente de la libération...", fontsize=10)
        self.ax_dose.set_axis_off()
        self.ax_info.set_axis_off()
        self.ax_err.set_title("Erreur d'estimation", fontsize=10)

        def on_finish():
            self._show_results(drug, doses, plot_estimation)

        self.anim = animate_mission(self.fig, [self.ax_eye, self.ax_zoom], self.eye, res.history,
                                    t_release=res.t_release[0], n_frames=self.n_frames,
                                    interval_ms=25, on_finish=on_finish)
        self.fig.canvas.draw_idle()
        return self.anim

    def _show_results(self, drug, doses, plot_estimation):
        """Fin d'animation : erreur d'estimation, carte de dose, bilan chiffré."""
        from src.plots import plot_concentration

        res = self.res
        plot_estimation(self.ax_err, res.history, t_release=res.t_release[0])
        self.ax_err.set_title("Erreur d'estimation", fontsize=10)

        self.ax_dose.set_axis_on()
        if res.released[0] and doses.c_final_first is not None:
            im = plot_concentration(self.ax_dose, drug, doses.c_final_first, self.eye,
                                    colorbar=False)
            self.cbar = self.fig.colorbar(im, ax=self.ax_dose, fraction=0.046)
            self.ax_dose.set_title(f"Médicament {self.cfg_run.drug.duration / 60:.0f} min "
                                   "après libération", fontsize=10)
        else:
            self.ax_dose.set_title("Pas de libération (mission échouée)", fontsize=10)

        import numpy as np
        ok = bool(res.success[0])
        err_rel = np.linalg.norm(res.x_release_hat[0] - res.x_release_true[0])  # nan si pas libéré
        lines = [
            ("SUCCÈS : libération DANS la cible" if ok else
             ("ÉCHEC : libération HORS de la cible" if res.released[0] else "ÉCHEC : délai dépassé")),
            "",
            f"temps de mission      : {res.t_release[0]:7.1f} s",
            f"distance réelle cible : {res.dist_release[0] * 1e3:7.2f} mm",
            f"rayon de la zone      : {self.eye.r_target * 1e3:7.2f} mm",
            f"erreur d'estimation   : {err_rel * 1e6:7.0f} µm",
            f"incertitude filtre    : {res.sigma_release[0] * 1e6:7.0f} µm",
            f"contacts rétine       : {res.wall_contacts[0]:7d}",
            "",
            f"dose cible            : {doses.dose_target[0]:7.0f}",
            f"dose hors cible       : {doses.dose_retina_off[0]:7.1f}",
            f"fraction dans cible   : {doses.final_fraction_target[0] * 100:6.1f} %",
        ]
        self.ax_info.text(0.0, 1.0, "\n".join(lines), va="top", family="monospace", fontsize=9.5,
                          color="tab:green" if ok else "tab:red", transform=self.ax_info.transAxes)
        self.fig.canvas.draw_idle()


def main():
    args = parse_args()
    import matplotlib
    if args.save:
        matplotlib.use("Agg")   # pas de fenêtre : on enregistre seulement
    import matplotlib.pyplot as plt

    from src import load_config

    cfg = load_config(args.config)
    Ts = args.Ts if args.Ts is not None else cfg.sensor.Ts
    seed = args.seed if args.seed is not None else cfg.sim.seed

    demo = LiveDemo(cfg, args.sigma, Ts, args.rule, seed, interactive=args.save is None,
                    n_frames=100 if args.save else 160)  # GIF plus court = plus rapide
    anim = demo.run()

    if args.save:
        from matplotlib.animation import PillowWriter
        out = Path(args.save)
        out.parent.mkdir(parents=True, exist_ok=True)
        anim.save(out, writer=PillowWriter(fps=25), dpi=70)
        # Image finale (résultats affichés) en PNG à côté du GIF
        demo.fig.savefig(out.with_suffix(".png"), dpi=110)
        print(f"Animation enregistrée : {out}")
        print(f"Image finale          : {out.with_suffix('.png')}")
    else:
        plt.show()


if __name__ == "__main__":
    main()
