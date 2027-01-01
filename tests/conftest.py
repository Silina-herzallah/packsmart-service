"""Chaque service a son propre main.py : on charge chacun sous un nom différent."""
from pathlib import Path
import importlib.util
import sys

import pytest

RACINE = Path(__file__).parent.parent


def charger(service, module="main"):
    dossier = RACINE / service
    spec = importlib.util.spec_from_file_location(
        f"{service}.{module}", dossier / f"{module}.py"
    )
    objet = importlib.util.module_from_spec(spec)

    sys.path.insert(0, str(dossier))
    try:
        spec.loader.exec_module(objet)
    finally:
        sys.path.remove(str(dossier))

    return objet


@pytest.fixture(scope="session")
def packing():
    return charger("packing-service")


@pytest.fixture(scope="session")
def shipping():
    return charger("shipping-service")


@pytest.fixture(scope="session")
def recommendation():
    return charger("recommendation-service")


@pytest.fixture(scope="session")
def consommateur():
    return charger("tracking-service", "consommateur")


@pytest.fixture(scope="session")
def tracking():
    return charger("tracking-service")
