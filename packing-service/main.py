from fastapi import FastAPI, Query, HTTPException
from typing import Optional
from urllib.request import urlopen
from urllib.parse import urlencode
from urllib.error import URLError
import json
import os

app = FastAPI(
    title="PackSmart - Packing Service",
    version="2.0"
)

CATALOG_URL = os.getenv(
    "CATALOG_URL",
    "http://catalog-service:8000"
)

@app.get("/", tags=["Accueil"])
def accueil():
    return {"message": "Bienvenue sur PackSmart !"}


@app.get("/volume", tags=["Calculs logistiques"])
def calcul_volume(
    longueur_cm: float = Query(..., gt=0, description="Longueur en cm"),
    largeur_cm: float = Query(..., gt=0, description="Largeur en cm"),
    hauteur_cm: float = Query(..., gt=0, description="Hauteur en cm")
):
    volume = longueur_cm * largeur_cm * hauteur_cm
    return {"volume": volume, "unite": "cm3"}


@app.get("/suggestions", tags=["Suggestions de cartons"])
def suggerer_cartons(
    poids_marchandise_kg: float = Query(
        ..., gt=0, description="Poids des marchandises hors carton en kg"
    ),
    prix_max_eur: Optional[float] = Query(
        None, ge=0, description="Budget maximal par carton en euros"
    )
):
    params = {
        "poids_marchandise_kg": poids_marchandise_kg
    }

    if prix_max_eur is not None:
        params["prix_max_eur"] = prix_max_eur

    url = f"{CATALOG_URL}/boxes?{urlencode(params)}"

    try:
        with urlopen(url, timeout=5) as response:
            cartons = json.loads(response.read())
    except (URLError, TimeoutError):
        raise HTTPException(
            status_code=503,
            detail="Catalog Service indisponible"
        )

    cartons.sort(key=lambda c: c["price_eur"])

    return {
        "poids_marchandise_kg": poids_marchandise_kg,
        "prix_max_eur": prix_max_eur,
        "nombre_cartons_compatibles": len(cartons),
        "cartons_suggeres": cartons
    }
