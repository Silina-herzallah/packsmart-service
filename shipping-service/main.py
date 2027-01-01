from contextlib import asynccontextmanager
from enum import Enum
from urllib.error import HTTPError, URLError
from urllib.request import urlopen
import json
import os

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import psycopg2

from base import transaction
import evenements


@asynccontextmanager
async def cycle_de_vie(app):
    evenements.demarrer()
    yield


app = FastAPI(
    title="PackSmart - Shipping Service",
    description="Simulation et comparaison des transports, enregistrement des expéditions",
    version="3.0",
    lifespan=cycle_de_vie
)

CATALOG_URL = os.getenv(
    "CATALOG_URL",
    "http://catalog-service:8000"
)


class Pays(str, Enum):
    Chine = "China"
    Allemagne = "Germany"
    Turquie = "Turkey"
    Etats_Unis = "USA"
    France = "France"


class Taille(str, Enum):
    XS = "XS"
    S = "S"
    M = "M"
    L = "L"
    XL = "XL"
    XXL = "XXL"


class Transport(str, Enum):
    Avion = "air"
    Bateau = "sea"
    Train = "rail"
    Camion = "road"


class Incoterm(str, Enum):
    DDP = "DDP"
    EXW = "EXW"


# DDP : le vendeur livre « tout payé ». EXW : l'acheteur vient chercher
# la marchandise à l'usine et paie le transport.
FRET_PAYE_PAR = {
    Incoterm.DDP: "vendeur",
    Incoterm.EXW: "acheteur"
}


class NouvelleExpedition(BaseModel):
    depart: Pays
    destination: Pays
    taille: Taille
    poids_marchandise_kg: float = Field(gt=0)
    transport: Transport
    incoterm: Incoterm = Incoterm.DDP


@app.exception_handler(psycopg2.Error)
def base_indisponible(request, erreur):
    """Réponse commune à toutes les routes quand PostgreSQL ne répond pas."""
    return JSONResponse(
        status_code=503,
        content={"detail": "Base de données indisponible."}
    )


def load_rates():
    with transaction() as cursor:
        cursor.execute("""
            SELECT origin, destination, mode, rate_eur,
                   billing_unit, fixed_fee_eur,
                   min_days, max_days
            FROM shipping_rates
            ORDER BY route_id
        """)
        return [
            {key: str(value) for key, value in row.items()}
            for row in cursor.fetchall()
        ]


@app.get("/", tags=["Accueil"])
def accueil():
    return {"message": "Bienvenue sur le Shipping Service"}


@app.get("/health", tags=["Santé"])
def sante():
    """Le service tourne-t-il ? Kubernetes le redémarre si la réponse n'arrive pas."""
    return {"status": "ok"}


@app.get("/ready", tags=["Santé"])
def pret():
    """Peut-il travailler ? Sans la base, Kubernetes ne lui envoie plus de demandes."""
    with transaction() as cursor:
        cursor.execute("SELECT 1")

    return {"status": "ready"}


@app.get("/trajets", tags=["Transport"])
def lister_trajets():
    """Les trajets qui ont au moins une offre, pour remplir les formulaires."""
    trajets = {}

    for r in load_rates():
        trajets.setdefault((r["origin"], r["destination"]), []).append(r["mode"])

    return [
        {"depart": depart, "destination": destination, "transports": modes}
        for (depart, destination), modes in trajets.items()
    ]


@app.get("/routes", tags=["Transport"])
def consulter_trajets(
    depart: Pays = Query(..., description="Pays de départ"),
    destination: Pays = Query(..., description="Pays de destination")
):
    routes = [
        r for r in load_rates()
        if r["origin"] == depart.value
        and r["destination"] == destination.value
    ]

    if not routes:
        raise HTTPException(
            status_code=404,
            detail="Aucun trajet disponible"
        )

    return routes


def calcul_volume_m3(longueur, largeur, hauteur):
    return longueur * largeur * hauteur / 1000000


def calcul_poids_taxable(mode, poids_reel, volume_m3):
    if mode == "air":
        return max(poids_reel, volume_m3 * 1000000 / 6000)

    elif mode == "sea":
        return max(poids_reel / 1000, volume_m3)

    elif mode == "rail":
        return max(poids_reel, volume_m3 * 300)

    elif mode == "road":
        return max(poids_reel, volume_m3 * 333)

    raise ValueError("Mode de transport inconnu")


def calcul_cout(poids_taxable, tarif, frais_fixes):
    return round(poids_taxable * tarif + frais_fixes, 2)


def lire_carton(taille):
    """Demande les dimensions du carton au Catalog Service."""
    try:
        with urlopen(
            f"{CATALOG_URL}/boxes/{taille.value}",
            timeout=5
        ) as response:
            return json.loads(response.read())

    except HTTPError as e:
        if e.code == 404:
            raise HTTPException(404, "Carton introuvable")
        raise HTTPException(503, "Catalogue indisponible")

    except (URLError, TimeoutError):
        raise HTTPException(503, "Catalogue indisponible")


@app.get("/simulation", tags=["Simulation"])
def simuler_transport(
    depart: Pays,
    destination: Pays,
    taille: Taille,
    poids_marchandise_kg: float = Query(..., gt=0),
    incoterm: Incoterm = Incoterm.DDP
):
    carton = lire_carton(taille)

    if poids_marchandise_kg > carton["max_load_kg"]:
        raise HTTPException(
            400,
            "Le poids dépasse la charge maximale du carton "
            f"({carton['max_load_kg']:g} kg pour la taille {taille.value})."
        )

    poids_total = (
        poids_marchandise_kg + carton["empty_weight_kg"]
    )

    volume = calcul_volume_m3(
        carton["length_cm"],
        carton["width_cm"],
        carton["height_cm"]
    )

    routes = consulter_trajets(depart, destination)
    offres = []

    for route in routes:
        taxable = calcul_poids_taxable(
            route["mode"], poids_total, volume
        )

        cout = calcul_cout(
            taxable,
            float(route["rate_eur"]),
            float(route["fixed_fee_eur"])
        )

        offres.append({
            "transport": route["mode"],
            "base_taxable": round(taxable, 3),
            "unite": route["billing_unit"],
            "fret_estime_eur": cout,
            "delai_min_jours": int(route["min_days"]),
            "delai_max_jours": int(route["max_days"])
        })

    offres.sort(key=lambda x: x["fret_estime_eur"])

    return {
        "depart": depart.value,
        "destination": destination.value,
        "incoterm": incoterm.value,
        "fret_paye_par": FRET_PAYE_PAR[incoterm],
        "carton": carton,
        "poids_total_kg": round(poids_total, 3),
        "volume_m3": round(volume, 6),
        "offres_transport": offres,
        "note": "Estimation du fret hors taxes, droits de douane et frais annexes."
    }


@app.post("/expeditions", status_code=201, tags=["Expéditions"])
def creer_expedition(demande: NouvelleExpedition, response: Response):
    """Enregistre l'expédition et prévient le reste de l'application par un événement."""
    # Le prix est recalculé ici : on ne fait pas confiance à celui du navigateur.
    simulation = simuler_transport(
        demande.depart,
        demande.destination,
        demande.taille,
        demande.poids_marchandise_kg,
        demande.incoterm
    )

    offre = next(
        (
            o for o in simulation["offres_transport"]
            if o["transport"] == demande.transport.value
        ),
        None
    )

    if offre is None:
        raise HTTPException(404, "Ce transport n'existe pas pour ce trajet.")

    expedition = {
        "depart": demande.depart.value,
        "destination": demande.destination.value,
        "taille": demande.taille.value,
        "transport": demande.transport.value,
        "incoterm": demande.incoterm.value,
        "poids_total_kg": simulation["poids_total_kg"],
        "fret_eur": offre["fret_estime_eur"],
        "delai_min_jours": offre["delai_min_jours"],
        "delai_max_jours": offre["delai_max_jours"]
    }

    # L'expédition et son événement sont validés ensemble, ou pas du tout.
    with transaction() as cursor:
        cursor.execute(
            """
            INSERT INTO expeditions (
                origin, destination, box_name, mode, incoterm,
                total_weight_kg, freight_eur, min_days, max_days
            )
            VALUES (
                %(depart)s, %(destination)s, %(taille)s, %(transport)s, %(incoterm)s,
                %(poids_total_kg)s, %(fret_eur)s, %(delai_min_jours)s, %(delai_max_jours)s
            )
            RETURNING expedition_id
            """,
            expedition
        )
        expedition = {"numero": cursor.fetchone()["expedition_id"], **expedition}
        evenements.enregistrer(cursor, "expedition_creee", expedition)

    evenements.reveil.set()
    response.headers["Location"] = f"/expeditions/{expedition['numero']}"
    return expedition


@app.get("/expeditions/{numero}", tags=["Expéditions"])
def lire_expedition(numero: int):
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT expedition_id AS numero, origin AS depart, destination,
                   box_name AS taille, mode AS transport, incoterm,
                   total_weight_kg::float AS poids_total_kg,
                   freight_eur::float AS fret_eur,
                   min_days AS delai_min_jours, max_days AS delai_max_jours,
                   created_at AS creee_le, cancelled_at AS annulee_le
            FROM expeditions
            WHERE expedition_id = %s
            """,
            (numero,)
        )
        expedition = cursor.fetchone()

    if expedition is None:
        raise HTTPException(404, "Expédition introuvable.")

    return expedition


@app.delete("/expeditions/{numero}", status_code=204, tags=["Expéditions"])
def annuler_expedition(numero: int):
    """Annule l'expédition. Recommencer ne change rien : DELETE est idempotent."""
    lire_expedition(numero)  # répond 404 si elle n'existe pas

    with transaction() as cursor:
        cursor.execute(
            """
            UPDATE expeditions SET cancelled_at = now()
            WHERE expedition_id = %s AND cancelled_at IS NULL
            """,
            (numero,)
        )

        if cursor.rowcount == 1:
            evenements.enregistrer(cursor, "expedition_annulee", {"numero": numero})

    evenements.reveil.set()
