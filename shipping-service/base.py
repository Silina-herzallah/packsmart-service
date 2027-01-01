"""Accès à PostgreSQL, partagé par l'API et par l'envoi des événements."""
from contextlib import contextmanager
import os

from psycopg2.extras import RealDictCursor
import psycopg2


@contextmanager
def transaction():
    """Ouvre une transaction : validée à la fin, annulée en cas d'erreur."""
    conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "postgres-service"),
        port=5432,
        database=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=5
    )
    try:
        with conn, conn.cursor(cursor_factory=RealDictCursor) as cursor:
            yield cursor
    finally:
        conn.close()
