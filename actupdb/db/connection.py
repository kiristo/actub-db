"""
ActUp-DB — Connexion PostgreSQL
Utilise psycopg sync SANS pool pour compatibilité Windows.
(Le ConnectionPool de psycopg_pool utilise des threads async
qui déclenchent l'erreur ProactorEventLoop sous Windows.)
"""
import logging
from pathlib import Path
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

from config import DATABASE_URL

logger = logging.getLogger("actupdb.db")


def init_pool():
    """No-op — gardé pour compatibilité avec api/main.py lifespan."""
    logger.info("Database ready (direct connections, no pool)")


def close_pool():
    """No-op — pas de pool à fermer."""
    logger.info("Database connections closed")


@contextmanager
def get_db():
    """Context manager — ouvre une connexion directe, la ferme à la fin."""
    conn = psycopg.connect(DATABASE_URL, row_factory=dict_row)
    try:
        yield conn
    finally:
        conn.close()


# Alias pour compat CLI/runner
get_db_sync = get_db


# ── Initialisation du schéma ────────────────────────────

def init_db():
    """Exécute le schéma SQL d'initialisation + seed géographique."""
    db_dir = Path(__file__).parent

    # 1. Schéma principal
    schema_path = db_dir / "init_schema.sql"
    schema_sql = schema_path.read_text(encoding="utf-8")
    with get_db() as conn:
        conn.execute(schema_sql)
        conn.commit()
    logger.info("Database schema initialized")

    # 2. Seed du référentiel géographique (idempotent via ON CONFLICT DO NOTHING)
    seed_path = db_dir / "seed_lieux.sql"
    if seed_path.exists():
        seed_sql = seed_path.read_text(encoding="utf-8")
        with get_db() as conn:
            conn.execute(seed_sql)
            conn.commit()
        logger.info("Geographic referential seeded")


# Alias
init_db_sync = init_db
