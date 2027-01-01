from contextlib import asynccontextmanager
from statistics import mean
import json

from fastapi import FastAPI
from fastapi.responses import JSONResponse
import redis

import consommateur


@asynccontextmanager
async def cycle_de_vie(app):
    consommateur.demarrer()
    yield


app = FastAPI(
    title="PackSmart - Tracking Service",
    description="Suivi des expéditions, construit à partir des événements Redis",
    version="1.0",
    lifespan=cycle_de_vie
)

client = consommateur.connexion(delai=2)


@app.exception_handler(redis.RedisError)
def redis_indisponible(request, erreur):
    """Réponse commune à toutes les routes quand Redis ne répond pas."""
    return JSONResponse(
        status_code=503,
        content={"detail": "Suivi momentanément indisponible."}
    )


@app.get("/", tags=["Accueil"])
def accueil():
    return {"message": "Bienvenue sur le Tracking Service"}


@app.get("/health", tags=["Santé"])
def sante():
    return {"status": "ok"}


@app.get("/ready", tags=["Santé"])
def pret():
    client.ping()
    return {"status": "ready"}


def calculer_statistiques(expeditions):
    """Résume les expéditions actives : les annulées ne comptent pas."""
    actives = [e for e in expeditions if not e["annulee"]]
    par_transport = {}

    for e in actives:
        par_transport.setdefault(e["transport"], []).append(e["fret_eur"])

    return {
        "nombre": len(actives),
        "annulees": len(expeditions) - len(actives),
        "fret_total_eur": round(sum(e["fret_eur"] for e in actives), 2),
        "delai_moyen_jours": round(mean(e["delai_max_jours"] for e in actives)) if actives else 0,
        "par_transport": [
            {
                "transport": transport,
                "nombre": len(frets),
                "part_pct": round(100 * len(frets) / len(actives)),
                "fret_moyen_eur": round(mean(frets), 2)
            }
            for transport, frets in sorted(
                par_transport.items(), key=lambda t: len(t[1]), reverse=True
            )
        ]
    }


@app.get("/suivi", tags=["Suivi"])
def suivre():
    """Les expéditions connues, de la plus récente à la plus ancienne."""
    expeditions = sorted(
        (json.loads(f) for f in client.hvals(consommateur.SUIVI)),
        key=lambda e: e["numero"],
        reverse=True
    )

    return {
        "statistiques": calculer_statistiques(expeditions),
        "expeditions": expeditions
    }
