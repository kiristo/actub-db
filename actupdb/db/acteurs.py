"""
ActUp-DB — CRUD Acteurs
"""
from datetime import datetime
from psycopg.types.json import Json


def list_acteurs(conn, search=None, type_filter=None, pays_filter=None, limit=200):
    """Liste les acteurs avec filtres optionnels.

    Le filtre pays utilise la table implantation+lieu (plus de colonne pays directe).
    """
    if pays_filter and pays_filter != "all":
        # Filtrer via implantation → lieu
        query = """SELECT DISTINCT a.*
                   FROM acteur a
                   JOIN implantation imp ON imp.entity_type = 'acteur' AND imp.entity_id = a.id
                   JOIN lieu l ON l.id = imp.lieu_id
                   WHERE 1=1"""
        params = []

        if search:
            query += " AND LOWER(a.nom) LIKE %s"
            params.append(f"%{search.lower()}%")
        if type_filter and type_filter != "all":
            query += " AND a.type = %s"
            params.append(type_filter)

        # Chercher le pays par nom (match sur lieu de type pays, ou parent du lieu)
        query += """ AND (
            (l.type = 'pays' AND LOWER(l.nom) = LOWER(%s))
            OR EXISTS (
                SELECT 1 FROM lieu lp
                WHERE lp.id = l.parent_id AND lp.type = 'pays' AND LOWER(lp.nom) = LOWER(%s)
            )
        )"""
        params.extend([pays_filter, pays_filter])

        query += " ORDER BY a.created_at DESC LIMIT %s"
        params.append(limit)
    else:
        query = "SELECT * FROM acteur WHERE 1=1"
        params = []

        if search:
            query += " AND LOWER(nom) LIKE %s"
            params.append(f"%{search.lower()}%")
        if type_filter and type_filter != "all":
            query += " AND type = %s"
            params.append(type_filter)

        query += " ORDER BY created_at DESC LIMIT %s"
        params.append(limit)

    cur = conn.execute(query, params)
    return cur.fetchall()


def get_acteur(conn, acteur_id):
    """Récupère un acteur par ID."""
    cur = conn.execute("SELECT * FROM acteur WHERE id = %s", (acteur_id,))
    return cur.fetchone()


def get_acteur_initiatives(conn, acteur_id):
    """Récupère les initiatives d'un acteur."""
    cur = conn.execute(
        "SELECT * FROM initiative WHERE acteur_id = %s ORDER BY created_at DESC",
        (acteur_id,),
    )
    return cur.fetchall()


def get_acteur_relations(conn, acteur_id):
    """Récupère les relations d'un acteur (nouvelle table polymorphe)."""
    from db.relations import get_entity_relations
    return get_entity_relations(conn, "acteur", acteur_id)


def insert_acteur(conn, nom, description=None, type_=None, statut="inconnu",
                  site_web=None, contact=None,
                  date_creation=None, data=None, source_url=None):
    """Insère un acteur, retourne l'ID.

    Note: les lieux (siège, bureaux) sont gérés séparément via db.lieux.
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
        """INSERT INTO acteur (nom, description, type, statut,
                               site_web, contact, date_creation, data, source_url)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
           RETURNING id""",
        (nom, description, type_, statut,
         site_web, contact, date_creation, Json(data), source_url),
    )
    row = cur.fetchone()
    return row["id"]


def update_acteur(conn, acteur_id, **kwargs):
    """Met à jour un acteur. Passe uniquement les champs à modifier."""
    if not kwargs:
        return
    # Renommer type_ → type pour le SQL
    if "type_" in kwargs:
        kwargs["type"] = kwargs.pop("type_")
    if "data" in kwargs and kwargs["data"] is not None:
        kwargs["data"] = Json(kwargs["data"])

    sets = ", ".join(f"{k} = %s" for k in kwargs)
    values = list(kwargs.values()) + [acteur_id]
    conn.execute(f"UPDATE acteur SET {sets} WHERE id = %s", values)


def delete_acteur(conn, acteur_id):
    """Supprime un acteur et ses implantations."""
    from db.lieux import delete_entity_implantations
    delete_entity_implantations(conn, "acteur", acteur_id)
    conn.execute("DELETE FROM acteur WHERE id = %s", (acteur_id,))


def find_similar_acteur(conn, nom, embedding=None, threshold=None):
    """Recherche un acteur existant par nom (texte) puis par similarité vectorielle.

    Stratégie en 3 passes :
      1. Correspondance exacte (LOWER)
      2. Correspondance partielle (LIKE)
      3. Similarité vectorielle (cosine) si embedding fourni

    Args:
        conn: connexion PostgreSQL
        nom: nom de l'acteur à chercher
        embedding: vecteur de l'entité (optionnel, pour dédup vectorielle)
        threshold: seuil de similarité cosine (défaut: config)

    Returns:
        dict avec id, nom (et similarity si match vectoriel) ou None
    """
    # 1. Recherche exacte
    cur = conn.execute(
        "SELECT id, nom FROM acteur WHERE LOWER(nom) = LOWER(%s)", (nom,)
    )
    row = cur.fetchone()
    if row:
        return row

    # 2. Recherche partielle
    cur = conn.execute(
        "SELECT id, nom FROM acteur WHERE LOWER(nom) LIKE %s OR LOWER(%s) LIKE '%%' || LOWER(nom) || '%%'",
        (f"%{nom.lower()}%", nom),
    )
    row = cur.fetchone()
    if row:
        return row

    # 3. Recherche vectorielle
    if embedding:
        from config import EMBEDDING_DEFAULTS
        threshold = threshold or EMBEDDING_DEFAULTS["dedup_threshold_exact"]
        cur = conn.execute(
            """SELECT id, nom, 1 - (embedding <=> %s) as similarity
               FROM acteur
               WHERE embedding IS NOT NULL
               ORDER BY embedding <=> %s
               LIMIT 1""",
            (str(embedding), str(embedding)),
        )
        row = cur.fetchone()
        if row and row["similarity"] >= threshold:
            return row

    return None


def search_acteurs_semantic(conn, query_embedding, limit=20):
    """Recherche sémantique d'acteurs par embedding."""
    cur = conn.execute(
        """SELECT *, 1 - (embedding <=> %s) as similarity
           FROM acteur
           WHERE embedding IS NOT NULL
           ORDER BY embedding <=> %s
           LIMIT %s""",
        (str(query_embedding), str(query_embedding), limit),
    )
    return cur.fetchall()


def get_filter_options(conn):
    """Récupère les valeurs distinctes pour les filtres.

    Les pays sont désormais tirés de la table lieu via implantation.
    """
    cur_types = conn.execute(
        "SELECT DISTINCT type FROM acteur WHERE type IS NOT NULL ORDER BY type"
    )
    types = [r["type"] for r in cur_types.fetchall()]

    # Pays distincts via implantation → lieu
    cur_pays = conn.execute(
        """SELECT DISTINCT l.nom
           FROM implantation imp
           JOIN lieu l ON l.id = imp.lieu_id
           WHERE imp.entity_type = 'acteur'
             AND l.type = 'pays'
           UNION
           SELECT DISTINCT lp.nom
           FROM implantation imp
           JOIN lieu l ON l.id = imp.lieu_id
           JOIN lieu lp ON lp.id = l.parent_id
           WHERE imp.entity_type = 'acteur'
             AND lp.type = 'pays'
           ORDER BY nom"""
    )
    pays_list = [r["nom"] for r in cur_pays.fetchall()]

    cur_total = conn.execute("SELECT COUNT(*) as total FROM acteur")
    total = cur_total.fetchone()["total"]
    return types, pays_list, total
