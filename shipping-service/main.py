from fastapi import FastAPI, Query, HTTPException
from enum import Enum
import psycopg2
from psycopg2.extras import RealDictCursor

app = FastAPI(
    title="PackSmart - Shipping Service",
    description="Simulation et comparaison des transports",
    version="2.0"
)

def get_connection():
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "postgres-service"),
        port=5432,
        database=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=5
    )

class Pays(str, Enum):
    Chine = "China"
    Allemagne = "Germany"
    Turquie = "Turkey"
    Etats_Unis = "USA"
    France = "France"

class Incoterm(str, Enum):
    DDP = "DDP"
    EXW = "EXW"

def load_rates():
    try:
        conn = get_connection()
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cursor:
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
        finally:
            conn.close()

    except psycopg2.Error:
        raise HTTPException(
            status_code=503,
            detail="Base de données indisponible."
        )


@app.get("/", tags=["Accueil"])
def accueil():
    return {"message": "Bienvenue sur le Shipping Service"}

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

import json
import os
from urllib.request import urlopen
from urllib.error import HTTPError, URLError

CATALOG_URL = os.getenv(
    "CATALOG_URL",
    "http://catalog-service:8000"
)

class Taille(str, Enum):
    XS = "XS"
    S = "S"
    M = "M"
    L = "L"
    XL = "XL"
    XXL = "XXL"

@app.get("/simulation", tags=["Simulation"])
def simuler_transport(
    depart: Pays,
    destination: Pays,
    taille: Taille,
    poids_marchandise_kg: float = Query(..., gt=0),
    incoterm: Incoterm = Incoterm.DDP
):
    try:
        with urlopen(
            f"{CATALOG_URL}/boxes/{taille.value}",
            timeout=5
        ) as response:
            carton = json.loads(response.read())

    except HTTPError as e:
        if e.code == 404:
            raise HTTPException(404, "Carton introuvable")
        raise HTTPException(503, "Catalogue indisponible")

    except (URLError, TimeoutError):
        raise HTTPException(503, "Catalogue indisponible")

    if poids_marchandise_kg > carton["max_load_kg"]:
        raise HTTPException(
            400,
            "Le poids dépasse la charge maximale du carton"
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
        "carton": carton,
        "poids_total_kg": round(poids_total, 3),
        "volume_m3": round(volume, 6),
        "offres_transport": offres,
        "note": "Estimation du fret hors taxes, droits de douane et frais annexes."
    }
