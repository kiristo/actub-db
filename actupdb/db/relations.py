"""
ActUp-DB — CRUD Relations (polymorphe)
Gère les liens acteur↔acteur, acteur↔initiative, initiative↔initiative.
"""


def list_relations(conn, type_filter=None, entity_filter=None, limit=200):
    """Liste les relations avec résolution des noms.

    Args:
        type_filter: filtrer par type_lien
        entity_filter: "acteur-acteur", "acteur-initiative", "initiative-initiative", ou None
        limit: nombre max
    """
    query = """
        SELECT r.*,
            CASE WHEN r.source_type = 'acteur'
                 THEN (SELECT nom FROM acteur WHERE id = r.source_id)
                 ELSE (SELECT nom FROM initiative WHERE id = r.source_id)
            END as nom_source,
            CASE WHEN r.target_type = 'acteur'
                 THEN (SELECT nom FROM acteur WHERE id = r.target_id)
                 ELSE (SELECT nom FROM initiative WHERE id = r.target_id)
            END as nom_target
        FROM relation r
        WHERE 1=1
    """
    params = []

    if type_filter and type_filter != "all":
        query += " AND r.type_lien = %s"
        params.append(type_filter)

    if entity_filter and entity_filter != "all":
        parts = entity_filter.split("-")
        if len(parts) == 2:
            query += " AND r.source_type = %s AND r.target_type = %s"
            params.extend(parts)

    query += " ORDER BY r.created_at DESC LIMIT %s"
    params.append(limit)

    cur = conn.execute(query, params)
    return cur.fetchall()


def insert_relation(conn, source_type, source_id, target_type, target_id,
                    type_lien, role_source=None, role_target=None,
                    intensite=None, note=None, source_url=None):
    """Insère une relation, retourne l'ID. Ignore les doublons."""
    try:
        cur = conn.execute(
            """INSERT INTO relation
               (source_type, source_id, target_type, target_id,
                type_lien, role_source, role_target, intensite, note, source_url)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
               ON CONFLICT (source_type, source_id, target_type, target_id, type_lien)
               DO NOTHING
               RETURNING id""",
            (source_type, source_id, target_type, target_id,
             type_lien, role_source, role_target, intensite, note, source_url),
        )
        row = cur.fetchone()
        return row["id"] if row else None
    except Exception:
        conn.rollback()
        return None


def get_entity_relations(conn, entity_type, entity_id):
    """Récupère toutes les relations d'une entité (source ou target).

    Returns:
        list[dict]: relations avec noms résolus
    """
    cur = conn.execute(
        """SELECT r.*,
            CASE WHEN r.source_type = 'acteur'
                 THEN (SELECT nom FROM acteur WHERE id = r.source_id)
                 ELSE (SELECT nom FROM initiative WHERE id = r.source_id)
            END as nom_source,
            CASE WHEN r.target_type = 'acteur'
                 THEN (SELECT nom FROM acteur WHERE id = r.target_id)
                 ELSE (SELECT nom FROM initiative WHERE id = r.target_id)
            END as nom_target
        FROM relation r
        WHERE (r.source_type = %s AND r.source_id = %s)
           OR (r.target_type = %s AND r.target_id = %s)
        ORDER BY r.created_at DESC""",
        (entity_type, entity_id, entity_type, entity_id),
    )
    return cur.fetchall()


def get_relation_types(conn):
    """Récupère les types de liens distincts."""
    cur = conn.execute(
        "SELECT DISTINCT type_lien FROM relation WHERE type_lien IS NOT NULL ORDER BY type_lien"
    )
    return [r["type_lien"] for r in cur.fetchall()]


def get_total(conn):
    """Nombre total de relations."""
    cur = conn.execute("SELECT COUNT(*) as total FROM relation")
    return cur.fetchone()["total"]
