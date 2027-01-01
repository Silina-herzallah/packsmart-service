from typing import Optional
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen
import json
import os

from fastapi import FastAPI, HTTPException, Query

app = FastAPI(
    title="PackSmart - Packing Service",
    version="3.0"
)

CATALOG_URL = os.getenv(
    "CATALOG_URL",
    "http://catalog-service:8000"
)

# Règle du transport aérien : un colis léger mais volumineux est facturé
# comme s'il pesait « volume en cm³ / 6000 ».
DIVISEUR_VOLUMETRIQUE = 6000

# Au-delà de 10 m, ce n'est plus un colis : on refuse la valeur.
COTE_MAX_CM = 1000


@app.get("/", tags=["Accueil"])
def accueil():
    return {"message": "Bienvenue sur PackSmart !"}


@app.get("/health", tags=["Santé"])
def sante():
    return {"status": "ok"}


@app.get("/volume", tags=["Calculs logistiques"])
def calcul_volume(
    longueur_cm: float = Query(..., gt=0, le=COTE_MAX_CM, description="Longueur en cm"),
    largeur_cm: float = Query(..., gt=0, le=COTE_MAX_CM, description="Largeur en cm"),
    hauteur_cm: float = Query(..., gt=0, le=COTE_MAX_CM, description="Hauteur en cm")
):
    volume = longueur_cm * largeur_cm * hauteur_cm

    return {
        "volume": volume,
        "unite": "cm3",
        "volume_m3": volume / 1_000_000,
        "poids_volumetrique_kg": volume / DIVISEUR_VOLUMETRIQUE
    }


def objet_rentre(objet, carton):
    """Compare les côtés du plus petit au plus grand : on peut tourner l'objet."""
    return all(
        cote_objet <= cote_carton
        for cote_objet, cote_carton in zip(sorted(objet), sorted(carton))
    )


@app.get("/suggestions", tags=["Suggestions de cartons"])
def suggerer_cartons(
    poids_marchandise_kg: float = Query(
        ..., gt=0, description="Poids des marchandises hors carton en kg"
    ),
    prix_max_eur: Optional[float] = Query(
        None, ge=0, description="Budget maximal par carton en euros"
    ),
    longueur_cm: Optional[float] = Query(None, gt=0, description="Longueur de l'objet en cm"),
    largeur_cm: Optional[float] = Query(None, gt=0, description="Largeur de l'objet en cm"),
    hauteur_cm: Optional[float] = Query(None, gt=0, description="Hauteur de l'objet en cm")
):
    params = {
        "poids_marchandise_kg": poids_marchandise_kg
    }

    if prix_max_eur is not None:
        params["prix_max_eur"] = prix_max_eur

    # Le catalogue filtre déjà sur le poids et le prix.
    url = f"{CATALOG_URL}/boxes?{urlencode(params)}"

    try:
        with urlopen(url, timeout=5) as response:
            cartons = json.loads(response.read())
    except (URLError, TimeoutError):
        raise HTTPException(
            status_code=503,
            detail="Catalog Service indisponible"
        )

    # Avec les dimensions de l'objet, on garde seulement les cartons où il rentre.
    objet = (longueur_cm, largeur_cm, hauteur_cm)

    if None not in objet:
        cartons = [
            c for c in cartons
            if objet_rentre(objet, (c["length_cm"], c["width_cm"], c["height_cm"]))
        ]

    cartons.sort(key=lambda c: c["price_eur"])

    return {
        "poids_marchandise_kg": poids_marchandise_kg,
        "prix_max_eur": prix_max_eur,
        "nombre_cartons_compatibles": len(cartons),
        "cartons_suggeres": cartons
    }
