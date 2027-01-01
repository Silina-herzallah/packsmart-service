"""Lecture des événements envoyés par le Shipping Service.

Les événements arrivent dans une liste Redis. Chacun est déplacé dans une liste
« en cours », traité, puis retiré. Si le service s'arrête au milieu, l'événement
est encore « en cours » : il est repris au redémarrage. Il peut donc être traité
deux fois, c'est pourquoi appliquer() donne toujours le même résultat.
"""
import json
import logging
import os
import threading
import time

from redis.backoff import NoBackoff
from redis.retry import Retry
import redis

A_TRAITER = "packsmart:expeditions:a_traiter"
EN_COURS = "packsmart:expeditions:en_cours"
REJETES = "packsmart:expeditions:rejetes"

# La vue du Tracking Service : pour chaque numéro, l'expédition en JSON.
SUIVI = "packsmart:suivi"

journal = logging.getLogger("uvicorn.error")


def connexion(delai):
    """Prépare l'accès à Redis. delai : attente maximale d'une réponse, en secondes."""
    return redis.Redis(
        host=os.getenv("REDIS_HOST", "redis-service"),
        password=os.getenv("REDIS_PASSWORD"),
        socket_connect_timeout=2,
        socket_timeout=delai,
        # Un seul essai : si Redis est arrêté, la page Suivi le dit tout de suite.
        # C'est boucle() qui réessaie, toutes les 2 secondes.
        retry=Retry(NoBackoff(), 0),
        decode_responses=True
    )


def appliquer(client, evenement):
    """Met la vue à jour. Rejouer le même événement ne change rien."""
    expedition = evenement["expedition"]
    numero = str(expedition["numero"])

    if evenement["type"] == "expedition_creee":
        fiche = {**expedition, "creee_le": evenement["date"], "annulee": False}
        # « NX » : seulement si elle est inconnue, sinon un doublon tardif
        # ferait réapparaître une expédition annulée.
        client.hsetnx(SUIVI, numero, json.dumps(fiche))

    elif evenement["type"] == "expedition_annulee":
        fiche = client.hget(SUIVI, numero)
        if fiche is None:
            raise ValueError(f"annulation d'une expédition inconnue : {numero}")
        client.hset(SUIVI, numero, json.dumps({**json.loads(fiche), "annulee": True}))

    else:
        raise ValueError(f"type d'événement inconnu : {evenement['type']}")


def traiter(client, message):
    try:
        evenement = json.loads(message)
        if evenement["version"] != 1:
            raise ValueError(f"version inconnue : {evenement['version']}")
        appliquer(client, evenement)
        journal.info("Événement %s traité : expédition %s",
                     evenement["type"], evenement["expedition"]["numero"])

    except (ValueError, KeyError, TypeError) as erreur:
        # Réessayer ne servirait à rien : on met le message de côté pour
        # l'examiner, sans bloquer les suivants.
        client.rpush(REJETES, message)
        journal.error("Événement rejeté (%s) : %s", erreur, message)

    client.lrem(EN_COURS, 1, message)


def reprendre(client):
    """Remet en tête de liste les événements interrompus par un arrêt."""
    while client.lmove(EN_COURS, A_TRAITER, "RIGHT", "LEFT") is not None:
        pass


def boucle():
    # Plus long que l'attente de BLMOVE, ci-dessous.
    client = connexion(delai=10)

    while True:
        try:
            reprendre(client)
            while True:
                # Attend un événement, 5 secondes au plus, sans occuper le processeur.
                message = client.blmove(A_TRAITER, EN_COURS, 5, "LEFT", "RIGHT")
                if message is not None:
                    traiter(client, message)

        except redis.RedisError as erreur:
            journal.warning("Redis indisponible, nouvel essai dans 2 s : %s", erreur)
            time.sleep(2)


def demarrer():
    threading.Thread(target=boucle, daemon=True).start()
