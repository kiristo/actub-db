"""
ActUp-DB — CRUD Initiatives
"""
from datetime import datetime
from psycopg.types.json import Json


def list_initiatives(conn, search=None, pays_filter=None, statut_filter=None, limit=200):
    """Liste les initiatives avec filtres optionnels.

    Le filtre pays utilise la table implantation+lieu.
    """
    if pays_filter and pays_filter != "all":
        query = """SELECT DISTINCT i.*, a.nom as acteur_nom
                   FROM initiative i
                   LEFT JOIN acteur a ON a.id = i.acteur_id
                   JOIN implantation imp ON imp.entity_type = 'initiative' AND imp.entity_id = i.id
                   JOIN lieu l ON l.id = imp.lieu_id
                   WHERE 1=1"""
        params = []

        if search:
            query += " AND LOWER(i.nom) LIKE %s"
            params.append(f"%{search.lower()}%")
        if statut_filter and statut_filter != "all":
            query += " AND i.statut = %s"
            params.append(statut_filter)

        query += """ AND (
            (l.type = 'pays' AND LOWER(l.nom) = LOWER(%s))
            OR EXISTS (
                SELECT 1 FROM lieu lp
                WHERE lp.id = l.parent_id AND lp.type = 'pays' AND LOWER(lp.nom) = LOWER(%s)
            )
        )"""
        params.extend([pays_filter, pays_filter])

        query += " ORDER BY i.created_at DESC LIMIT %s"
        params.append(limit)
    else:
        query = """SELECT i.*, a.nom as acteur_nom
                   FROM initiative i LEFT JOIN acteur a ON a.id = i.acteur_id
                   WHERE 1=1"""
        params = []

        if search:
            query += " AND LOWER(i.nom) LIKE %s"
            params.append(f"%{search.lower()}%")
        if statut_filter and statut_filter != "all":
            query += " AND i.statut = %s"
            params.append(statut_filter)

        query += " ORDER BY i.created_at DESC LIMIT %s"
        params.append(limit)

    cur = conn.execute(query, params)
    return cur.fetchall()


def get_initiative(conn, init_id):
    """Récupère une initiative par ID avec le nom de l'acteur."""
    cur = conn.execute(
        """SELECT i.*, a.nom as acteur_nom
           FROM initiative i LEFT JOIN acteur a ON a.id = i.acteur_id
           WHERE i.id = %s""",
        (init_id,),
    )
    return cur.fetchone()


def insert_initiative(conn, nom, description=None, acteur_id=None,
                      statut="inconnu",
                      date_debut=None, date_fin=None, beneficiaires=None,
                      budget=None, data=None, source_url=None):
    """Insère une initiative, retourne l'ID.

    Note: les lieux d'intervention sont gérés séparément via db.lieux.
    """
    data = data or {}
    if source_url:
        sources = data.get("sources", [])
        sources.append({
            "url": source_url,
            "date": datetime.now().strftime("%Y-%m-%d"),
            "fiabilite": 3,
        })
        data["sources"] = sources

    cur = conn.execute(
        """INSERT INTO initiative (nom, description, acteur_id, statut,
                                   date_debut, date_fin, beneficiaires, budget, data, source_url)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
           RETURNING id""",
        (nom, description, acteur_id, statut,
         date_debut, date_fin, beneficiaires, budget, Json(data), source_url),
    )
    row = cur.fetchone()
    return row["id"]


def update_initiative(conn, init_id, **kwargs):
    """Met à jour une initiative."""
    if not kwargs:
        return
    if "data" in kwargs and kwargs["data"] is not None:
        kwargs["data"] = Json(kwargs["data"])

    sets = ", ".join(f"{k} = %s" for k in kwargs)
    values = list(kwargs.values()) + [init_id]
    conn.execute(f"UPDATE initiative SET {sets} WHERE id = %s", values)


def delete_initiative(conn, init_id):
    """Supprime une initiative et ses implantations."""
    from db.lieux import delete_entity_implantations
    delete_entity_implantations(conn, "initiative", init_id)
    conn.execute("DELETE FROM initiative WHERE id = %s", (init_id,))


def search_initiatives_semantic(conn, query_embedding, limit=20):
    """Recherche sémantique d'initiatives par embedding."""
    cur = conn.execute(
        """SELECT i.*, a.nom as acteur_nom, 1 - (i.embedding <=> %s) as similarity
           FROM initiative i
           LEFT JOIN acteur a ON a.id = i.acteur_id
           WHERE i.embedding IS NOT NULL
           ORDER BY i.embedding <=> %s
           LIMIT %s""",
        (str(query_embedding), str(query_embedding), limit),
    )
    return cur.fetchall()


def get_filter_options(conn):
    """Récupère les valeurs distinctes pour les filtres.

    Les pays sont tirés de la table lieu via implantation.
    """
    # Pays distincts via implantation → lieu
    cur_pays = conn.execute(
        """SELECT DISTINCT l.nom
           FROM implantation imp
           JOIN lieu l ON l.id = imp.lieu_id
           WHERE imp.entity_type = 'initiative'
             AND l.type = 'pays'
           UNION
           SELECT DISTINCT lp.nom
           FROM implantation imp
           JOIN lieu l ON l.id = imp.lieu_id
           JOIN lieu lp ON lp.id = l.parent_id
           WHERE imp.entity_type = 'initiative'
             AND lp.type = 'pays'
           ORDER BY nom"""
    )
    pays_list = [r["nom"] for r in cur_pays.fetchall()]

    cur_statuts = conn.execute(
        "SELECT DISTINCT statut FROM initiative WHERE statut IS NOT NULL ORDER BY statut"
    )
    statuts = [r["statut"] for r in cur_statuts.fetchall()]

    cur_total = conn.execute("SELECT COUNT(*) as total FROM initiative")
    total = cur_total.fetchone()["total"]
    return pays_list, statuts, total
