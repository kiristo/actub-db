"""
ActUp-DB — CRUD Scrape Runs & Pages
"""
from psycopg.types.json import Json


# ── Runs ─────────────────────────────────────────────────

def list_runs(conn, limit=50):
    """Liste les runs de scraping."""
    cur = conn.execute(
        "SELECT * FROM scrape_run ORDER BY started_at DESC LIMIT %s",
        (limit,),
    )
    return cur.fetchall()


def get_run(conn, run_id):
    """Récupère un run par ID."""
    cur = conn.execute("SELECT * FROM scrape_run WHERE id = %s", (run_id,))
    return cur.fetchone()


def get_run_pages(conn, run_id):
    """Récupère les pages d'un run."""
    cur = conn.execute(
        """SELECT sp.*, s.domain FROM scrape_page sp
           LEFT JOIN source s ON s.id = sp.source_id
           WHERE sp.run_id = %s ORDER BY sp.created_at""",
        (run_id,),
    )
    return cur.fetchall()


def get_recent_pages(conn, limit=10):
    """Récupère les dernières pages extraites."""
    cur = conn.execute(
        """SELECT sp.*, s.domain FROM scrape_page sp
           LEFT JOIN source s ON s.id = sp.source_id
           ORDER BY sp.created_at DESC LIMIT %s""",
        (limit,),
    )
    return cur.fetchall()


# ── Pages for review ─────────────────────────────────────

def get_pages_for_review(conn, limit=50):
    """Pages extraites en attente de validation."""
    cur = conn.execute(
        """SELECT sp.*, s.url as source_url, s.domain
           FROM scrape_page sp
           LEFT JOIN source s ON s.id = sp.source_id
           WHERE sp.status = 'extracted'
           ORDER BY sp.confidence DESC
           LIMIT %s""",
        (limit,),
    )
    return cur.fetchall()


def get_page(conn, page_id):
    """Récupère une page par ID."""
    cur = conn.execute("SELECT * FROM scrape_page WHERE id = %s", (page_id,))
    return cur.fetchone()


def update_page_status(conn, page_id, status, inserted_id=None, review_note=None):
    """Met à jour le statut d'une page après review."""
    conn.execute(
        "UPDATE scrape_page SET status=%s, inserted_id=%s, review_note=%s WHERE id=%s",
        (status, Json(inserted_id) if inserted_id else None, review_note, page_id),
    )
    conn.commit()


# ── Fonctions pour le runner ──────────────────────────────

def create_run(conn, config_dict):
    """Crée un nouveau run et retourne son ID."""
    cur = conn.execute(
        "INSERT INTO scrape_run (config) VALUES (%s) RETURNING id",
        (Json(config_dict),),
    )
    conn.commit()
    return cur.fetchone()["id"]


def finish_run(conn, run_id, status, stop_reason, stats_dict):
    """Clôture un run."""
    conn.execute(
        """UPDATE scrape_run
           SET finished_at=NOW(), status=%s, stop_reason=%s, stats=%s,
               pages_scraped=%s, pages_extracted=%s, pages_inserted=%s,
               pages_failed=%s, tokens_used=%s, api_calls=%s
           WHERE id=%s""",
        (
            status,
            stop_reason,
            Json(stats_dict),
            stats_dict.get("pages_scraped", 0),
            stats_dict.get("pages_extracted", 0),
            stats_dict.get("pages_inserted", 0),
            stats_dict.get("pages_failed", 0),
            stats_dict.get("tokens_used", 0),
            stats_dict.get("api_calls", 0),
            run_id,
        ),
    )
    conn.commit()


def insert_scrape_page(conn, **kwargs):
    """Insère un résultat de page scrapée."""
    # Convertir les dicts en Json pour JSONB
    for key in ("extracted", "inserted_id", "config"):
        if key in kwargs and isinstance(kwargs[key], dict):
            kwargs[key] = Json(kwargs[key])

    cols = ", ".join(kwargs.keys())
    placeholders = ", ".join(["%s"] * len(kwargs))
    cur = conn.execute(
        f"INSERT INTO scrape_page ({cols}) VALUES ({placeholders}) RETURNING id",
        list(kwargs.values()),
    )
    return cur.fetchone()["id"]


def check_content_hash(conn, content_hash):
    """Vérifie si un contenu identique a déjà été traité."""
    cur = conn.execute(
        "SELECT id, status FROM scrape_page WHERE content_hash = %s AND status != 'error' LIMIT 1",
        (content_hash,),
    )
    return cur.fetchone()
