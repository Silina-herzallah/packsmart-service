from enum import Enum
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen
import json
import os

from fastapi import FastAPI, HTTPException, Query

app = FastAPI(
    title="PackSmart - Recommendation Service",
    description="Aide à la décision et optimisation du transport.",
    version="2.0"
)

SHIPPING_URL = os.getenv(
    "SHIPPING_URL",
    "http://shipping-service:8000"
)


class Pays(str, Enum):
    china = "China"
    france = "France"
    germany = "Germany"
    turkey = "Turkey"
    usa = "USA"


class Taille(str, Enum):
    xs = "XS"
    s = "S"
    m = "M"
    l = "L"
    xl = "XL"
    xxl = "XXL"


class Incoterm(str, Enum):
    ddp = "DDP"
    exw = "EXW"


class Preference(str, Enum):
    economique = "Economique"
    express = "Express"
    equilibre = "Equilibre"


@app.get("/")
def accueil():
    return {"service": "Recommendation Service"}


@app.get("/health")
def sante():
    return {"status": "ok"}


def normaliser(valeur, minimum, maximum):
    """Normalisation min-max : 0 pour la meilleure offre, 1 pour la moins bonne."""
    if maximum == minimum:
        return 0
    return (valeur - minimum) / (maximum - minimum)


def classer(offres, preference):
    """Note chaque offre sur 100 et les trie. Renvoie le tri et son explication."""
    prix = [o["fret_estime_eur"] for o in offres]
    delais = [o["delai_max_jours"] for o in offres]

    for o in offres:
        o["score"] = round(
            100 * (1 - 0.5 * normaliser(o["fret_estime_eur"], min(prix), max(prix))
                     - 0.5 * normaliser(o["delai_max_jours"], min(delais), max(delais))), 2
        )

    if preference == Preference.economique:
        offres.sort(key=lambda o: o["fret_estime_eur"])
        return offres, "Offre la moins chère."

    if preference == Preference.express:
        offres.sort(key=lambda o: o["delai_max_jours"])
        return offres, "Offre avec le délai maximum le plus court."

    # La moins chère et la plus rapide obtiennent chacune 50/100 : avec deux
    # offres, le score ne départage donc personne. À égalité, on préfère celle
    # qui reste la plus proche, en proportion, du meilleur prix et du meilleur délai.
    def proximite(o):
        return min(prix) / o["fret_estime_eur"] + min(delais) / o["delai_max_jours"]

    offres.sort(key=lambda o: (o["score"], proximite(o)), reverse=True)

    if len(offres) > 1 and offres[0]["score"] == offres[1]["score"] \
            and proximite(offres[0]) > proximite(offres[1]):
        return offres, expliquer_egalite(offres[0], offres[1])

    return offres, "Meilleur compromis entre prix et délai."


def en_francais(nombre):
    """Arrondit à une décimale, avec une virgule : 1.75 devient « 1,8 »."""
    return f"{nombre:.1f}".removesuffix(".0").replace(".", ",")


def expliquer_egalite(choisie, autre):
    """Dit ce que l'offre choisie fait gagner, et ce qu'elle coûte."""
    prix = choisie["fret_estime_eur"] / autre["fret_estime_eur"]
    delai = choisie["delai_max_jours"] / autre["delai_max_jours"]

    if delai < prix:
        return (
            f"Scores à égalité : délai divisé par {en_francais(1 / delai)} "
            f"pour un prix multiplié par {en_francais(prix)}."
        )

    return (
        f"Scores à égalité : prix divisé par {en_francais(1 / prix)} "
        f"pour un délai multiplié par {en_francais(delai)}."
    )


def lire_erreur(erreur):
    """Récupère le message du Shipping Service, qui arrive en JSON."""
    try:
        detail = json.loads(erreur.read())["detail"]
    except (ValueError, KeyError, TypeError):
        detail = None

    return detail if isinstance(detail, str) else "Simulation impossible."


@app.get("/recommendation")
def recommander(
    depart: Pays,
    destination: Pays,
    taille: Taille,
    poids_marchandise_kg: float = Query(
        ..., gt=0, description="Poids de la marchandise en kg"
    ),
    incoterm: Incoterm = Incoterm.ddp,
    preference: Preference = Preference.equilibre
):

    params = urlencode({
        "depart": depart.value,
        "destination": destination.value,
        "taille": taille.value,
        "poids_marchandise_kg": poids_marchandise_kg,
        "incoterm": incoterm.value
    })

    try:
        with urlopen(
            f"{SHIPPING_URL}/simulation?{params}",
            timeout=10
        ) as response:
            simulation = json.load(response)

    except HTTPError as e:
        raise HTTPException(
            status_code=e.code,
            detail=lire_erreur(e)
        )

    except (URLError, TimeoutError):
        raise HTTPException(
            status_code=503,
            detail="Shipping Service indisponible."
        )

    offres = simulation["offres_transport"]

    if not offres:
        return {
            "message": "Aucune offre disponible pour ce trajet.",
            "meilleure_offre": None,
            "offres_classees": []
        }

    offres, justification = classer(offres, preference)

    return {
        "depart": depart.value,
        "destination": destination.value,
        "preference": preference.value,
        "incoterm": incoterm.value,
        "fret_paye_par": simulation["fret_paye_par"],
        "carton": simulation["carton"],
        "poids_total_kg": simulation["poids_total_kg"],
        "meilleure_offre": offres[0],
        "justification": justification,
        "offres_classees": offres,
        "note": simulation["note"]
    }
