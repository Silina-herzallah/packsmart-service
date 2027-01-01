from contextlib import asynccontextmanager
import os

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import httpx

PACKING_URL = os.getenv("PACKING_URL", "http://127.0.0.1:8001")
CATALOG_URL = os.getenv("CATALOG_URL", "http://127.0.0.1:8002")
SHIPPING_URL = os.getenv("SHIPPING_URL", "http://127.0.0.1:8003")
RECOMMENDATION_URL = os.getenv("RECOMMENDATION_URL", "http://127.0.0.1:8004")
TRACKING_URL = os.getenv("TRACKING_URL", "http://127.0.0.1:8005")


@asynccontextmanager
async def cycle_de_vie(app):
    # Un seul client HTTP pour tout le service : il réutilise ses connexions.
    async with httpx.AsyncClient(timeout=15) as client:
        app.state.client = client
        yield


app = FastAPI(
    title="PackSmart",
    description="Smart Logistics Platform",
    version="2.0",
    lifespan=cycle_de_vie
)

app.mount("/static", StaticFiles(directory="static"), name="static")

templates = Jinja2Templates(directory="templates")


@app.get("/health")
def sante():
    return {"status": "ok"}


# --- Pages ---

def page(request, nom):
    return templates.TemplateResponse(request=request, name=nom)


@app.get("/")
def accueil(request: Request):
    return page(request, "index.html")


@app.get("/packing")
def packing(request: Request):
    return page(request, "packing.html")


@app.get("/catalog")
def catalog(request: Request):
    return page(request, "catalog.html")


@app.get("/shipping")
def shipping(request: Request):
    return page(request, "shipping.html")


@app.get("/recommendation")
def recommendation(request: Request):
    return page(request, "recommendation.html")


@app.get("/tracking")
def tracking(request: Request):
    return page(request, "tracking.html")


# --- API : le navigateur ne parle qu'au frontend, qui transmet au bon service ---

def lire_erreur(reponse):
    """Les services répondent {"detail": "message"}, ou une liste si un champ est invalide."""
    try:
        detail = reponse.json()["detail"]
    except (ValueError, KeyError, TypeError):
        detail = None

    return detail if isinstance(detail, str) else "Vérifiez les informations saisies."


async def transmettre(request, service, url):
    try:
        reponse = await request.app.state.client.request(
            request.method,
            url,
            params=request.query_params,
            content=await request.body(),
            headers={"Content-Type": "application/json"}
        )
    except httpx.RequestError:
        raise HTTPException(
            status_code=502,
            detail=f"{service} indisponible."
        )

    if reponse.status_code >= 400:
        raise HTTPException(
            status_code=reponse.status_code,
            detail=lire_erreur(reponse)
        )

    return Response(
        reponse.content,
        status_code=reponse.status_code,
        media_type="application/json"
    )


@app.get("/api/volume")
async def calculer_volume(request: Request):
    return await transmettre(request, "Packing Service", f"{PACKING_URL}/volume")


@app.get("/api/suggestions")
async def suggerer_cartons(request: Request):
    return await transmettre(request, "Packing Service", f"{PACKING_URL}/suggestions")


@app.get("/api/boxes")
async def lire_catalogue(request: Request):
    return await transmettre(request, "Catalog Service", f"{CATALOG_URL}/boxes")


@app.get("/api/trajets")
async def lister_trajets(request: Request):
    return await transmettre(request, "Shipping Service", f"{SHIPPING_URL}/trajets")


@app.get("/api/simulation")
async def simuler_transport(request: Request):
    return await transmettre(request, "Shipping Service", f"{SHIPPING_URL}/simulation")


@app.get("/api/recommendation")
async def recommander(request: Request):
    return await transmettre(
        request, "Recommendation Service", f"{RECOMMENDATION_URL}/recommendation"
    )


@app.post("/api/expeditions")
async def creer_expedition(request: Request):
    return await transmettre(request, "Shipping Service", f"{SHIPPING_URL}/expeditions")


@app.delete("/api/expeditions/{numero}")
async def annuler_expedition(numero: int, request: Request):
    return await transmettre(
        request, "Shipping Service", f"{SHIPPING_URL}/expeditions/{numero}"
    )


@app.get("/api/suivi")
async def suivre_expeditions(request: Request):
    return await transmettre(request, "Tracking Service", f"{TRACKING_URL}/suivi")
