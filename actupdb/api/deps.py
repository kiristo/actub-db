"""
ActUp-DB — Dépendances FastAPI (injection)
"""
from db.connection import get_db


def get_conn():
    """Dependency FastAPI : yields une connexion DB du pool."""
    with get_db() as conn:
        yield conn
