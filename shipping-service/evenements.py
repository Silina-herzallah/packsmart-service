"""Envoi des événements du Shipping Service vers une liste Redis.

Un événement est d'abord écrit dans la table « outbox » de PostgreSQL, dans la
même transaction que l'expédition : on a les deux, ou aucun des deux. Un fil
d'exécution à part l'envoie ensuite à Redis. Si Redis est en panne, l'événement
attend dans la table : il est envoyé plus tard, il n'est pas perdu.
"""
from datetime import datetime, timezone
import json
import logging
import os
import threading
import uuid

import psycopg2
import redis

from base import transaction

# Liste Redis que lit le Tracking Service.
A_TRAITER = "packsmart:expeditions:a_traiter"

# Sans nouvelle expédition, on vérifie quand même la table toutes les 5 secondes.
PAUSE_SECONDES = 5

journal = logging.getLogger("uvicorn.error")
reveil = threading.Event()


def enregistrer(cursor, type_evenement, expedition):
    """Écrit un événement dans la transaction en cours, sans l'envoyer."""
    evenement = {
        "id": str(uuid.uuid4()),
        "type": type_evenement,
        "version": 1,
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "expedition": expedition
    }

    cursor.execute(
        "INSERT INTO outbox (event_id, payload) VALUES (%s, %s)",
        (evenement["id"], json.dumps(evenement))
    )


def envoyer_en_attente(client):
    """Envoie les événements en attente, du plus ancien au plus récent.

    « FOR UPDATE » verrouille les lignes : si le service tourne en plusieurs
    copies, une seule envoie à la fois et l'ordre est gardé. Une panne entre
    l'envoi et la validation peut envoyer un événement deux fois : le Tracking
    Service sait l'ignorer.
    """
    with transaction() as cursor:
        cursor.execute("""
            SELECT outbox_id, payload
            FROM outbox
            WHERE sent_at IS NULL
            ORDER BY outbox_id
            LIMIT 100
            FOR UPDATE
        """)

        for ligne in cursor.fetchall():
            client.rpush(A_TRAITER, json.dumps(ligne["payload"]))
            cursor.execute(
                "UPDATE outbox SET sent_at = now() WHERE outbox_id = %s",
                (ligne["outbox_id"],)
            )


def boucle_envoi():
    client = redis.Redis(
        host=os.getenv("REDIS_HOST", "redis-service"),
        password=os.getenv("REDIS_PASSWORD"),
        socket_connect_timeout=5,
        socket_timeout=5
    )

    while True:
        reveil.wait(timeout=PAUSE_SECONDES)
        reveil.clear()

        try:
            envoyer_en_attente(client)
        except (psycopg2.Error, redis.RedisError) as erreur:
            journal.warning("Événements gardés en attente : %s", erreur)


def demarrer():
    threading.Thread(target=boucle_envoi, daemon=True).start()
