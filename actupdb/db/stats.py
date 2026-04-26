"""
ActUp-DB — Stats dashboard
"""


def get_dashboard_stats(conn):
    """Stats agrégées pour le dashboard."""
    stats = {}

    # Compteurs par table
    for table in ["acteur", "initiative", "relation", "source", "scrape_run", "scrape_page"]:
        try:
            cur = conn.execute(f"SELECT COUNT(*) as cnt FROM {table}")
            stats[table] = cur.fetchone()["cnt"]
        except Exception:
            stats[table] = 0

    # Sources par statut
    cur = conn.execute(
        "SELECT status, COUNT(*) as cnt FROM source GROUP BY status"
    )
    stats["sources_by_status"] = {r["status"]: r["cnt"] for r in cur.fetchall()}

    # Pages par statut
    cur = conn.execute(
        "SELECT status, COUNT(*) as cnt FROM scrape_page GROUP BY status"
    )
    stats["pages_by_status"] = {r["status"]: r["cnt"] for r in cur.fetchall()}

    # Dernier run
    cur = conn.execute(
        "SELECT * FROM scrape_run ORDER BY started_at DESC LIMIT 1"
    )
    stats["last_run"] = cur.fetchone()

    # Seeds
    cur = conn.execute("SELECT COUNT(*) as cnt FROM source WHERE is_seed = TRUE")
    stats["seeds"] = cur.fetchone()["cnt"]

    return stats
