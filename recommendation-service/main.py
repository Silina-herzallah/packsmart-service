from fastapi import FastAPI, Query, HTTPException
from enum import Enum
from urllib.request import urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError
import json
import os

app = FastAPI(
    title="PackSmart - Recommendation Service",
    description="Aide à la décision et optimisation du transport.",
    version="1.0"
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
            detail=e.read().decode()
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

    # Normalisation Min-Max du prix et du délai

    prix_min = min(o["fret_estime_eur"] for o in offres)
    prix_max = max(o["fret_estime_eur"] for o in offres)

    temps_min = min(o["delai_max_jours"] for o in offres)
    temps_max = max(o["delai_max_jours"] for o in offres)

    for o in offres:

        prix_normalise = (
            (o["fret_estime_eur"] - prix_min)
            / (prix_max - prix_min)
            if prix_max > prix_min else 0
        )

        temps_normalise = (
            (o["delai_max_jours"] - temps_min)
            / (temps_max - temps_min)
            if temps_max > temps_min else 0
        )

        o["score"] = round(
            100 * (1 - 0.5 * prix_normalise
                     - 0.5 * temps_normalise), 2
        )

    # Classement selon la préférence utilisateur

    if preference == Preference.economique:
        offres.sort(key=lambda o: o["fret_estime_eur"])
        justification = "Offre la moins chère."

    elif preference == Preference.express:
        offres.sort(key=lambda o: o["delai_max_jours"])
        justification = "Offre avec le délai maximum le plus court."

    else:
        offres.sort(key=lambda o: o["score"], reverse=True)
        justification = "Meilleur compromis entre prix et délai."

    return {
        "depart": depart.value,
        "destination": destination.value,
        "preference": preference.value,
        "incoterm": incoterm.value,
        "carton": simulation["carton"],
        "poids_total_kg": simulation["poids_total_kg"],
        "meilleure_offre": offres[0],
        "justification": justification,
        "offres_classees": offres,
        "note": simulation["note"]
    }
