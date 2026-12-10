"""Tests de l'interface web : chaque page s'exécute sans erreur (Streamlit AppTest).

Ignorés automatiquement si streamlit / plotly ne sont pas installés.
"""

import pytest

pytest.importorskip("streamlit")
pytest.importorskip("plotly")

from pathlib import Path  # noqa: E402

from streamlit.testing.v1 import AppTest  # noqa: E402

# Chemin absolu : AppTest résout les chemins relatifs depuis le dossier tests/
ENTRY = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")
PAGES = ["vues/contexte.py", "vues/modeles.py", "vues/demo.py",
         "vues/resultats.py", "vues/limites.py"]


@pytest.mark.parametrize("page", PAGES)
def test_page_runs_without_error(page):
    at = AppTest.from_file(ENTRY, default_timeout=120)
    at.run()
    at.switch_page(page).run()
    assert not at.exception, [e.value for e in at.exception]


def test_demo_presets_and_compare():
    """Les boutons d'étapes règlent les curseurs ; le mode comparaison fonctionne."""
    at = AppTest.from_file(ENTRY, default_timeout=120)
    at.run()
    at.switch_page("vues/demo.py").run()
    at.button[1].click().run()                     # étape ② : bruit fort, règle A
    assert at.session_state.sigma == 1500 and at.session_state.rule == "A"
    at.toggle(key="reveal").set_value(True).run()
    assert not at.exception
    assert any("HORS" in e.value for e in at.error)   # graine 5 : libération hors cible
    at.button[3].click().run()                     # étape ④ : A vs B côte à côte
    assert at.session_state.compare
    assert not at.exception
