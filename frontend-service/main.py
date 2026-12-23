from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

app = FastAPI(
    title="PackSmart",
    description="Smart Logistics Platform",
    version="1.0"
)

app.mount("/static", StaticFiles(directory="static"), name="static")

templates = Jinja2Templates(directory="templates")

@app.get("/")
def accueil(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html"
    )

@app.get("/packing")
def packing(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="packing.html"
    )

@app.get("/catalog")
def catalog(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="catalog.html"
    )

@app.get("/shipping")
def shipping(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="shipping.html"
    )

@app.get("/recommendation")
def recommendation(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="recommendation.html"
    )

import os
import httpx
from fastapi import Query, HTTPException

PACKING_URL = os.getenv("PACKING_URL", "http://127.0.0.1:8001")

@app.get("/api/volume")
async def calcul_volume(
    longueur_cm: float = Query(..., gt=0),
    largeur_cm: float = Query(..., gt=0),
    hauteur_cm: float = Query(..., gt=0)
):
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                f"{PACKING_URL}/volume",
                params={
                    "longueur_cm": longueur_cm,
                    "largeur_cm": largeur_cm,
                    "hauteur_cm": hauteur_cm
                }
            )
            response.raise_for_status()
            return response.json()

    except httpx.HTTPError:
        raise HTTPException(
            status_code=502,
            detail="Packing Service indisponible."
        )

CATALOG_URL = os.getenv("CATALOG_URL", "http://127.0.0.1:8002")

@app.get("/api/boxes")
async def get_boxes(
    prix_max_eur: float = Query(None, gt=0),
    poids_marchandise_kg: float = Query(None, gt=0)
):
    params = {
        "prix_max_eur": prix_max_eur,
        "poids_marchandise_kg": poids_marchandise_kg
    }

    params = {k: v for k, v in params.items() if v is not None}

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                f"{CATALOG_URL}/boxes",
                params=params
            )
            response.raise_for_status()
            return response.json()

    except httpx.HTTPError:
        raise HTTPException(
            status_code=502,
            detail="Catalog Service indisponible."
        )

SHIPPING_URL = os.getenv("SHIPPING_URL", "http://127.0.0.1:8003")

@app.get("/api/simulation")
async def simulate_shipping(
    depart: str,
    destination: str,
    taille: str,
    poids_marchandise_kg: float = Query(..., gt=0),
    incoterm: str = "DDP"
):
    params = {
        "depart": depart,
        "destination": destination,
        "taille": taille,
        "poids_marchandise_kg": poids_marchandise_kg,
        "incoterm": incoterm
    }

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                f"{SHIPPING_URL}/simulation",
                params=params
            )
            if response.status_code >= 400:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=response.json().get("detail", "Simulation impossible")
                )
            return response.json()

    except httpx.RequestError:
        raise HTTPException(
            status_code=502,
            detail="Shipping Service indisponible."
        )

RECOMMENDATION_URL = os.getenv(
    "RECOMMENDATION_URL", "http://127.0.0.1:8004"
)

@app.get("/api/recommendation")
async def get_recommendation(
    depart: str,
    destination: str,
    taille: str,
    poids_marchandise_kg: float = Query(..., gt=0),
    incoterm: str = "DDP",
    preference: str = "Equilibre"
):
    params = {
        "depart": depart,
        "destination": destination,
        "taille": taille,
        "poids_marchandise_kg": poids_marchandise_kg,
        "incoterm": incoterm,
        "preference": preference
    }

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(
                f"{RECOMMENDATION_URL}/recommendation",
                params=params
            )

            if response.status_code >= 400:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=response.json().get(
                        "detail", "Recommandation impossible"
                    )
                )

            return response.json()

    except httpx.RequestError:
        raise HTTPException(
            status_code=502,
            detail="Recommendation Service indisponible."
        )
