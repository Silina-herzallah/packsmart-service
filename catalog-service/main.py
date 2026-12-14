from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from pathlib import Path
from enum import Enum
from typing import Optional
import csv

app = FastAPI(
    title="PackSmart - Catalogue",
    description="Catalogue des cartons disponibles.",
    version="1.1"
)

CSV_PATH = Path(__file__).parent / "catalog.csv"


class Taille(str, Enum):
    XS = "XS"
    S = "S"
    M = "M"
    L = "L"
    XL = "XL"
    XXL = "XXL"


def load_catalog():
    with open(CSV_PATH, encoding="utf-8") as file:
        boxes = list(csv.DictReader(file))

    for box in boxes:
        box["box_id"] = int(box["box_id"])
        for key in [
            "length_cm", "width_cm", "height_cm",
            "empty_weight_kg", "max_load_kg",
            "price_eur"
        ]:
            box[key] = float(box[key])

    return boxes


@app.get("/", tags=["Accueil"])
def accueil():
    return {"message": "Bienvenue sur PackSmart"}


@app.get("/boxes", tags=["Catalogue"])
def consulter_catalogue(
    prix_max_eur: Optional[float] = Query(None, ge=0, description="Prix maximal du carton en euros (EUR)"),
    poids_marchandise_kg: Optional[float] = Query(None, ge=0, description="Poids des marchandises hors carton en kilogrammes (kg)")
):
    boxes = load_catalog()

    if prix_max_eur is not None:
        boxes = [
            b for b in boxes
            if b["price_eur"] <= prix_max_eur
        ]

    if poids_marchandise_kg is not None:
        boxes = [
            b for b in boxes
            if b["max_load_kg"] >= poids_marchandise_kg
        ]

    return boxes


@app.get("/boxes/{taille}", tags=["Catalogue"])
def rechercher_carton(taille: Taille):
    for box in load_catalog():
        if box["box_name"] == taille.value:
            return box

    raise HTTPException(404, "Carton introuvable")


@app.get("/catalogue", response_class=HTMLResponse)
def visualiser_catalogue():
    rows = ""

    for b in load_catalog():
        rows += f"""
        <tr>
            <td>{b['box_name']}</td>
            <td>{b['length_cm']}</td>
            <td>{b['width_cm']}</td>
            <td>{b['height_cm']}</td>
            <td>{b['empty_weight_kg']}</td>
            <td>{b['max_load_kg']}</td>
            <td>{b['price_eur']:.2f} €</td>
            <td>{b['material']}</td>
        </tr>
        """

    return f"""
    <html lang="fr">
    <head>
        <meta charset="UTF-8">
        <title>PackSmart</title>
        <style>
            body {{
                font-family: Arial, sans-serif;
                margin: 40px;
                background: #f5f7fa;
                color: #23344d;
            }}
            table {{
                width: 100%;
                border-collapse: collapse;
                background: white;
            }}
            th, td {{
                padding: 16px;
                text-align: center;
                border-bottom: 1px solid #ddd;
            }}
            th {{
                background: #23344d;
                color: white;
            }}
        </style>
    </head>
    <body>
        <h1>PackSmart</h1>
        <h2>Catalogue des cartons</h2>
        <p>Consultez et comparez nos emballages.</p>
        <table>
            <tr>
                <th>Taille</th>
                <th>Longueur (cm)</th>
                <th>Largeur (cm)</th>
                <th>Hauteur (cm)</th>
                <th>Poids à vide (kg)</th>
                <th>Charge max. (kg)</th>
                <th>Prix unitaire</th>
                <th>Matériau</th>
            </tr>
            {rows}
        </table>
    </body>
    </html>
    """
