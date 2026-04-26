"""Nettoie toutes les tables sauf search_query."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from db.connection import get_db

TABLES_TO_CLEAN = [
    "chunk",         # FK vers scrape_page
    "scrape_page",   # FK vers scrape_run et source
    "scrape_run",
    "relation",      # FK vers acteur/initiative
    "initiative",    # FK vers acteur
    "acteur",
    "source",
    # "search_query" — on garde !
]

with get_db() as conn:
    for table in TABLES_TO_CLEAN:
        conn.execute(f"TRUNCATE {table} RESTART IDENTITY CASCADE")
    conn.commit()
    print("Tables nettoyées (search_query conservée)")
    
    # Vérif
    for table in TABLES_TO_CLEAN + ["search_query"]:
        cur = conn.execute(f"SELECT COUNT(*) as cnt FROM {table}")
        print(f"  {table:15s}: {cur.fetchone()['cnt']}")
