"""Fixtures partagées par les tests (plan.md, section 9)."""

import pytest

from src import load_config


@pytest.fixture(scope="session")
def cfg():
    """Configuration de référence (config.yaml)."""
    return load_config()
