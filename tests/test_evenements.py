"""Traitement des événements par le Tracking Service, avec un faux Redis en mémoire."""
import json

import pytest


class FauxRedis:
    def __init__(self):
        self.listes = {}
        self.fiches = {}

    def hsetnx(self, _, cle, valeur):
        self.fiches.setdefault(cle, valeur)

    def hset(self, _, cle, valeur):
        self.fiches[cle] = valeur

    def hget(self, _, cle):
        return self.fiches.get(cle)

    def rpush(self, liste, message):
        self.listes.setdefault(liste, []).append(message)

    def lrem(self, liste, _, message):
        self.listes[liste].remove(message)

    def lmove(self, source, cible, *_):
        if not self.listes.get(source):
            return None
        message = self.listes[source].pop()
        self.listes.setdefault(cible, []).insert(0, message)
        return message


def evenement(type_evenement, numero=12, **champs):
    return json.dumps({
        "id": "essai", "type": type_evenement, "version": 1,
        "date": "2027-01-02T10:00:00+00:00",
        "expedition": {"numero": numero, **champs}
    })


CREATION = evenement("expedition_creee", transport="rail", fret_eur=33.5, delai_max_jours=25)
ANNULATION = evenement("expedition_annulee")


@pytest.fixture
def recevoir(consommateur):
    faux = FauxRedis()

    def _recevoir(*messages):
        for message in messages:
            faux.rpush(consommateur.EN_COURS, message)
            consommateur.traiter(faux, message)
        return faux

    return _recevoir


def test_creation_puis_annulation(recevoir):
    faux = recevoir(CREATION, ANNULATION)
    fiche = json.loads(faux.fiches["12"])

    assert fiche["annulee"] is True
    assert fiche["fret_eur"] == 33.5


def test_un_doublon_ne_change_rien(recevoir):
    assert recevoir(CREATION).fiches == recevoir(CREATION, CREATION).fiches


def test_un_doublon_tardif_ne_ressuscite_pas(recevoir):
    faux = recevoir(CREATION, ANNULATION, CREATION)
    assert json.loads(faux.fiches["12"])["annulee"] is True


@pytest.mark.parametrize("message", [
    "pas du JSON", "[]", "{}",
    evenement("type_inconnu"),
    CREATION.replace('"version": 1', '"version": 2'),
    evenement("expedition_annulee", numero=99),     # jamais créée
])
def test_message_invalide_mis_de_cote(recevoir, consommateur, message):
    faux = recevoir(message, CREATION)

    assert faux.listes[consommateur.REJETES] == [message]
    assert faux.listes[consommateur.EN_COURS] == []
    assert "12" in faux.fiches      # le message suivant est bien traité


def test_reprise_apres_un_arret(consommateur):
    """Les événements interrompus repassent devant, dans le même ordre."""
    faux = FauxRedis()
    faux.listes = {consommateur.EN_COURS: ["1", "2"], consommateur.A_TRAITER: ["3"]}
    consommateur.reprendre(faux)

    assert faux.listes == {consommateur.EN_COURS: [], consommateur.A_TRAITER: ["1", "2", "3"]}


def test_statistiques(tracking):
    fiches = [
        {"transport": "rail", "fret_eur": 30, "delai_max_jours": 25, "annulee": False},
        {"transport": "rail", "fret_eur": 40, "delai_max_jours": 25, "annulee": False},
        {"transport": "air", "fret_eur": 50, "delai_max_jours": 10, "annulee": False},
        {"transport": "sea", "fret_eur": 999, "delai_max_jours": 50, "annulee": True},
    ]
    stats = tracking.calculer_statistiques(fiches)

    assert (stats["nombre"], stats["annulees"], stats["fret_total_eur"]) == (3, 1, 120)
    assert stats["delai_moyen_jours"] == 20
    assert stats["par_transport"][0] == {
        "transport": "rail", "nombre": 2, "part_pct": 67, "fret_moyen_eur": 35
    }


def test_statistiques_sans_expedition(tracking):
    assert tracking.calculer_statistiques([])["nombre"] == 0
