"""
ActUp-DB — CRUD Sources & Search Queries
"""
from urllib.parse import urlparse


# ── Sources ──────────────────────────────────────────────

def list_sources(conn, status_filter=None, limit=200):
    """Liste les sources avec filtre optionnel par statut."""
    if status_filter and status_filter != "all":
        cur = conn.execute(
            "SELECT * FROM source WHERE status = %s ORDER BY priority DESC, created_at DESC LIMIT %s",
            (status_filter, limit),
        )
    else:
        cur = conn.execute(
            "SELECT * FROM source ORDER BY priority DESC, created_at DESC LIMIT %s",
            (limit,),
        )
    return cur.fetchall()


def get_source_counts(conn):
    """Nombre de sources par statut."""
    cur = conn.execute(
        "SELECT status, COUNT(*) as cnt FROM source GROUP BY status"
    )
    return {r["status"]: r["cnt"] for r in cur.fetchall()}


def get_seeds(conn):
    """Récupère toutes les URLs seeds."""
    cur = conn.execute(
        "SELECT * FROM source WHERE is_seed = TRUE ORDER BY priority DESC, created_at ASC"
    )
    return cur.fetchall()


def add_seed_url(conn, url, notes=None, max_depth=2, priority=1):
    """Ajoute une URL seed. Retourne True si nouvelle, False si mise à jour."""
    domain = urlparse(url).netloc
    cur = conn.execute(
        """INSERT INTO source (url, domain, is_seed, discovered_via, status, priority, max_depth, notes)
           VALUES (%s, %s, TRUE, 'manual', 'pending', %s, %s, %s)
           ON CONFLICT (url) DO UPDATE SET
               is_seed = TRUE,
               priority = GREATEST(source.priority, EXCLUDED.priority),
               notes = COALESCE(EXCLUDED.notes, source.notes)
           RETURNING (xmax = 0) AS is_new""",
        (url, domain, priority, max_depth, notes),
    )
    row = cur.fetchone()
    conn.commit()
    return row["is_new"] if row else False


def add_discovered_url(conn, url, discovered_via, priority=0):
    """Ajoute une URL découverte. Retourne True si nouvelle.

    Utilise ON CONFLICT DO NOTHING pour éviter les erreurs de transaction
    en cas de doublon (la colonne url a une contrainte UNIQUE).
    """
    domain = urlparse(url).netloc
    cur = conn.execute(
        """INSERT INTO source (url, domain, is_seed, discovered_via, status, priority)
           VALUES (%s, %s, FALSE, %s, 'pending', %s)
           ON CONFLICT (url) DO NOTHING
           RETURNING id""",
        (url, domain, discovered_via, priority),
    )
    row = cur.fetchone()
    return row is not None


def list_sources_paginated(conn, page=1, page_size=100, status_filter=None,
                           sort_col="id", sort_dir="desc",
                           search=None, col_filters=None):
    """Liste les sources avec pagination serveur, tri et filtres.

    Args:
        page: numéro de page (1-based)
        page_size: taille de page (0 = toutes)
        status_filter: filtre par statut (None ou "all" = pas de filtre)
        sort_col: colonne de tri (id, url, domain, status, priority, discovered_via,
                  scrape_count, last_scraped_at, created_at)
        sort_dir: direction du tri ("asc" ou "desc")
        search: recherche globale (ILIKE sur url, domain, status, discovered_via)
        col_filters: dict {col_name: search_text} pour filtres par colonne

    Returns:
        (rows, total_count)
    """
    # Colonnes autorisées pour le tri (whitelist pour éviter l'injection SQL)
    ALLOWED_SORT = {
        "id", "url", "domain", "status", "priority",
        "discovered_via", "scrape_count", "last_scraped_at", "created_at",
    }
    if sort_col not in ALLOWED_SORT:
        sort_col = "id"
    if sort_dir not in ("asc", "desc"):
        sort_dir = "desc"

    # Colonnes autorisées pour les filtres
    FILTERABLE = {"id", "url", "domain", "status", "priority",
                  "discovered_via", "scrape_count", "last_scraped_at"}

    # Construction dynamique du WHERE
    conditions = []
    params = []

    if status_filter and status_filter != "all":
        conditions.append("status = %s")
        params.append(status_filter)

    if search:
        conditions.append(
            "(url ILIKE %s OR domain ILIKE %s OR status ILIKE %s OR discovered_via ILIKE %s)"
        )
        like = f"%{search}%"
        params.extend([like, like, like, like])

    if col_filters:
        for col, val in col_filters.items():
            if col in FILTERABLE and val:
                # Pour les colonnes numériques, cast en TEXT pour le ILIKE
                if col in ("id", "priority", "scrape_count"):
                    conditions.append(f"CAST({col} AS TEXT) ILIKE %s")
                else:
                    conditions.append(f"{col} ILIKE %s")
                params.append(f"%{val}%")

    where = ""
    if conditions:
        where = "WHERE " + " AND ".join(conditions)

    # Count total
    count_sql = f"SELECT COUNT(*) as cnt FROM source {where}"
    cur = conn.execute(count_sql, params)
    total = cur.fetchone()["cnt"]

    # Query avec tri et pagination
    order = f"ORDER BY {sort_col} {sort_dir}"
    if sort_col != "id":
        order += ", id DESC"  # secondary sort for stability

    if page_size and page_size > 0:
        offset = (page - 1) * page_size
        data_sql = f"SELECT * FROM source {where} {order} LIMIT %s OFFSET %s"
        cur = conn.execute(data_sql, params + [page_size, offset])
    else:
        data_sql = f"SELECT * FROM source {where} {order}"
        cur = conn.execute(data_sql, params)

    return cur.fetchall(), total


def get_pending_sources(conn, limit=50):
    """Récupère les sources en attente, triées par priorité."""
    cur = conn.execute(
        """SELECT * FROM source
           WHERE status IN ('pending', 'queued')
           ORDER BY priority DESC, created_at ASC
           LIMIT %s""",
        (limit,),
    )
    return cur.fetchall()


def mark_source(conn, source_id, status):
    """Met à jour le statut d'une source."""
    conn.execute(
        "UPDATE source SET status=%s, last_scraped_at=NOW(), scrape_count=scrape_count+1 WHERE id=%s",
        (status, source_id),
    )


# ── Search Queries ───────────────────────────────────────

def list_queries(conn, active_only=False):
    """Liste les requêtes de recherche."""
    if active_only:
        cur = conn.execute(
            "SELECT * FROM search_query WHERE active = TRUE ORDER BY last_run_at ASC NULLS FIRST"
        )
    else:
        cur = conn.execute(
            "SELECT * FROM search_query ORDER BY created_at DESC"
        )
    return cur.fetchall()


def add_search_query(conn, query, category=None):
    """Ajoute une requête de recherche. Retourne True si nouvelle."""
    conn.execute(
        "INSERT INTO search_query (query, category) VALUES (%s, %s)",
        (query, category),
    )
    conn.commit()
    return True


def toggle_query(conn, query_id):
    """Active/désactive une requête."""
    conn.execute(
        "UPDATE search_query SET active = NOT active WHERE id = %s",
        (query_id,),
    )
    conn.commit()


def get_active_queries(conn):
    """Récupère les requêtes actives."""
    cur = conn.execute(
        "SELECT * FROM search_query WHERE active = TRUE ORDER BY last_run_at ASC NULLS FIRST"
    )
    return cur.fetchall()
