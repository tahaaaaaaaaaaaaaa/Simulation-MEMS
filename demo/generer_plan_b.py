"""
generer_plan_b.py : prépare les résultats de secours pour la soutenance (plan B).

Si la démo en direct tombe en panne le jour J (plan.md, section 10), on montre
les figures et animations pré-calculées de demo/resultats_precalcules/.

Ce script :
  1. lance les 5 expériences (figures copiées dans resultats_precalcules/) ;
  2. enregistre les 3 animations du scénario de démo :
       - bruit faible, règle A  -> libération correcte
       - bruit fort,  règle A   -> libération hors cible (graine 5)
       - bruit fort,  règle B   -> le robot attend, libération correcte

Lancement : python demo/generer_plan_b.py [--quick]   (plusieurs minutes)
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "demo" / "resultats_precalcules"
PY = sys.executable

# Scénario de la démo : (nom du fichier, arguments de demo_live.py)
SCENARIOS = [
    ("1_bruit_faible_regle_A", ["--sigma", "50", "--rule", "A", "--seed", "5"]),
    ("2_bruit_fort_regle_A", ["--sigma", "1500", "--rule", "A", "--seed", "5"]),
    ("3_bruit_fort_regle_B", ["--sigma", "1500", "--rule", "B", "--seed", "5"]),
]


def run(cmd: list[str]) -> None:
    print("\n>>>", " ".join(Path(c).name if c.endswith(".py") else c for c in cmd), flush=True)
    subprocess.run(cmd, cwd=ROOT, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    parser.add_argument("--quick", action="store_true", help="expériences en version rapide")
    args = parser.parse_args()
    quick = ["--quick"] if args.quick else []
    OUT.mkdir(parents=True, exist_ok=True)

    # 1. Expériences
    for script in ["exp1_brownian.py", "exp2_stepout.py", "exp3_guidage.py",
                   "exp4_kalman.py", "exp5_declenchement.py"]:
        run([PY, str(ROOT / "experiments" / script), *quick])
    for fig in (ROOT / "results" / "figures").glob("*.png"):
        shutil.copy2(fig, OUT / fig.name)

    # 2. Animations du scénario de démo
    for name, demo_args in SCENARIOS:
        run([PY, str(ROOT / "demo" / "demo_live.py"), *demo_args, "--save", str(OUT / f"{name}.gif")])

    print(f"\nPlan B prêt dans : {OUT}")


if __name__ == "__main__":
    main()
