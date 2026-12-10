"""
_common.py : outils partagés par les scripts d'expériences.

- rend le paquet `src` importable quand on lance un script directement
  (python experiments/exp1_brownian.py) ;
- fournit un analyseur d'arguments commun (--config, --trials, --quick, --show) ;
- fournit le dossier de sortie des figures (results/figures) ;
- ré-exporte `sweep()`, `binomial_error()`, `std_error()` depuis
  src/montecarlo.py (même code que l'interface web), avec un affichage
  console de chaque point.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Sous Windows, une sortie redirigée (fichier, pipe) utilise un encodage qui
# ne connaît pas "µ" ou "²" : on force l'UTF-8 pour garder des accents lisibles.
if not sys.stdout.isatty():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass

import matplotlib  # noqa: E402

import numpy as np  # noqa: E402

FIG_DIR = ROOT / "results" / "figures"


def base_parser(description: str) -> argparse.ArgumentParser:
    """Arguments communs à toutes les expériences."""
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--config", default=None, help="chemin d'un autre fichier de configuration")
    p.add_argument("--trials", type=int, default=None,
                   help="essais Monte Carlo par point (défaut : sim.n_trials du config)")
    p.add_argument("--quick", action="store_true",
                   help="version rapide (moins d'essais / de points) pour tester")
    p.add_argument("--show", action="store_true", help="afficher les figures à l'écran")
    return p


def setup_matplotlib(show: bool) -> None:
    """Sans --show, on utilise le moteur 'Agg' (pas de fenêtre, juste des PNG)."""
    if not show:
        matplotlib.use("Agg")


from src.montecarlo import binomial_error, std_error  # noqa: E402,F401  (ré-export)
from src.montecarlo import sweep as _sweep  # noqa: E402


def _print_point(i: int, n: int, row: dict) -> None:
    """Affiche en console les métriques d'un point de balayage."""
    msg = (f"  [{i + 1}/{n}] valeur = {row['value']:.3g} : succès {row['taux_succes']:.2f}, "
           f"temps {row['temps_mission_moyen_s']:.0f} s, contacts {row['essais_avec_contact']:.2f}")
    if "dose_hors_cible" in row:
        msg += f", dose hors cible {row['dose_hors_cible']:.1f}"
    print(msg, flush=True)


def sweep(cfg, param: str, values, n_trials: int, with_drug: bool = False,
          extra_overrides: dict | None = None) -> list[dict]:
    """Balayage Monte Carlo (voir src/montecarlo.py) avec affichage console."""
    return _sweep(cfg, param, values, n_trials, with_drug=with_drug,
                  extra_overrides=extra_overrides, progress=_print_point)
