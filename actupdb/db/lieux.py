"""
ActUp-DB — CRUD Lieux & Implantations
Gère le référentiel géographique hiérarchique et les liens entité ↔ lieu.
"""
import logging

logger = logging.getLogger("actupdb.lieux")


# ══════════════════════════════════════════════════════════════
#  LIEUX — Référentiel géographique
# ══════════════════════════════════════════════════════════════

def find_lieu(conn, nom, type_lieu=None):
    """Cherche un lieu par nom exact (insensible à la casse).

    Args:
        nom: nom du lieu
        type_lieu: filtre optionnel (continent, sous_region, pays, region, ville)

    Returns:
        row ou None
    """
    if type_lieu:
        cur = conn.execute(
            "SELECT * FROM lieu WHERE LOWER(nom) = LOWER(%s) AND type = %s LIMIT 1",
            (nom, type_lieu),
        )
    else:
        cur = conn.execute(
            "SELECT * FROM lieu WHERE LOWER(nom) = LOWER(%s) LIMIT 1",
            (nom,),
        )
    return cur.fetchone()


def find_lieu_by_iso(conn, code_iso):
    """Cherche un lieu par code ISO."""
    cur = conn.execute(
        "SELECT * FROM lieu WHERE UPPER(code_iso) = UPPER(%s) LIMIT 1",
        (code_iso,),
    )
    return cur.fetchone()


def find_or_create_lieu(conn, nom, type_lieu, parent_nom=None, parent_type=None,
                         code_iso=None, latitude=None, longitude=None):
    """Trouve un lieu existant ou le crée.

    Pour résoudre le parent, on cherche par (parent_nom, parent_type).
    Si pas de parent explicite, on infère selon la hiérarchie :
      - ville → cherche un pays du même nom dans les parents
      - region → cherche un pays du même nom
      - pays → cherche une sous_region parente (optionnel)

    Returns:
        int: ID du lieu
    """
    # Chercher s'il existe déjà
    existing = find_lieu(conn, nom, type_lieu)
    if existing:
        return existing["id"]

    # Résoudre le parent
    parent_id = None
    if parent_nom and parent_type:
        parent = find_lieu(conn, parent_nom, parent_type)
        if parent:
            parent_id = parent["id"]

    # Insérer — clause ON CONFLICT adaptée selon que parent_id est NULL ou non
    if parent_id is not None:
        cur = conn.execute(
            """INSERT INTO lieu (nom, type, parent_id, code_iso, latitude, longitude)
               VALUES (%s, %s, %s, %s, %s, %s)
               ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO UPDATE SET
                   code_iso = COALESCE(EXCLUDED.code_iso, lieu.code_iso),
                   latitude = COALESCE(EXCLUDED.latitude, lieu.latitude),
                   longitude = COALESCE(EXCLUDED.longitude, lieu.longitude)
               RETURNING id""",
            (nom, type_lieu, parent_id, code_iso, latitude, longitude),
        )
    else:
        cur = conn.execute(
            """INSERT INTO lieu (nom, type, parent_id, code_iso, latitude, longitude)
               VALUES (%s, %s, NULL, %s, %s, %s)
               ON CONFLICT (nom, type) WHERE parent_id IS NULL DO UPDATE SET
                   code_iso = COALESCE(EXCLUDED.code_iso, lieu.code_iso),
                   latitude = COALESCE(EXCLUDED.latitude, lieu.latitude),
                   longitude = COALESCE(EXCLUDED.longitude, lieu.longitude)
               RETURNING id""",
            (nom, type_lieu, code_iso, latitude, longitude),
        )
    row = cur.fetchone()
    lieu_id = row["id"]
    logger.debug(f"Lieu upsert: {nom} ({type_lieu}) → id={lieu_id}")
    return lieu_id


def resolve_lieu_from_extraction(conn, lieu_data):
    """Résout un lieu extrait par Claude vers un ID dans le référentiel.

    Le JSON extrait a la forme :
        {"nom": "Dakar", "type": "ville", "pays": "Sénégal", "role": "siege"}

    Stratégie de résolution :
    1. Si type=ville → chercher dans les villes, sinon créer sous le pays
    2. Si type=region → chercher dans les régions, sinon créer sous le pays
    3. Si type=pays → chercher par nom (insensible casse)
    4. Si type=sous_region → chercher par nom
    5. Si type=continent → chercher par nom

    Returns:
        int: ID du lieu résolu/créé
    """
    nom = lieu_data.get("nom", "").strip()
    type_lieu = lieu_data.get("type", "pays").strip().lower()
    pays_nom = lieu_data.get("pays", "").strip()

    if not nom:
        return None

    # Normaliser le type
    valid_types = ("continent", "sous_region", "pays", "region", "ville")
    if type_lieu not in valid_types:
        type_lieu = "pays"  # fallback

    # Cas simple : chercher par nom + type
    existing = find_lieu(conn, nom, type_lieu)
    if existing:
        return existing["id"]

    # Résoudre le parent selon le type
    parent_id = None
    if type_lieu in ("ville", "region") and pays_nom:
        pays = find_lieu(conn, pays_nom, "pays")
        if pays:
            parent_id = pays["id"]
        else:
            # Créer le pays s'il n'existe pas
            parent_id = find_or_create_lieu(conn, pays_nom, "pays")

    elif type_lieu == "pays":
        # Pas de parent requis (sera rattaché manuellement si besoin)
        pass

    # Insérer le nouveau lieu — clause ON CONFLICT adaptée selon parent_id
    if parent_id is not None:
        cur = conn.execute(
            """INSERT INTO lieu (nom, type, parent_id)
               VALUES (%s, %s, %s)
               ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO NOTHING
               RETURNING id""",
            (nom, type_lieu, parent_id),
        )
    else:
        cur = conn.execute(
            """INSERT INTO lieu (nom, type, parent_id)
               VALUES (%s, %s, NULL)
               ON CONFLICT (nom, type) WHERE parent_id IS NULL DO NOTHING
               RETURNING id""",
            (nom, type_lieu),
        )
    row = cur.fetchone()
    if row:
        logger.info(f"Nouveau lieu créé: {nom} ({type_lieu}), parent_id={parent_id}")
        return row["id"]

    # En cas de conflit, re-chercher
    existing = find_lieu(conn, nom, type_lieu)
    return existing["id"] if existing else None


def list_lieux(conn, type_filter=None, parent_id=None, search=None, limit=500):
    """Liste les lieux avec filtres."""
    query = "SELECT * FROM lieu WHERE 1=1"
    params = []

    if type_filter:
        query += " AND type = %s"
        params.append(type_filter)

    if parent_id is not None:
        query += " AND parent_id = %s"
        params.append(parent_id)

    if search:
        query += " AND LOWER(nom) LIKE LOWER(%s)"
        params.append(f"%{search}%")

    query += " ORDER BY type, nom LIMIT %s"
    params.append(limit)

    cur = conn.execute(query, params)
    return cur.fetchall()


def get_lieu(conn, lieu_id):
    """Récupère un lieu par ID avec son chemin hiérarchique."""
    cur = conn.execute("SELECT * FROM lieu WHERE id = %s", (lieu_id,))
    return cur.fetchone()


def get_lieu_hierarchy(conn, lieu_id):
    """Remonte la hiérarchie d'un lieu (ville → region → pays → sous_region → continent).

    Returns:
        list[dict]: chemin du lieu le plus précis au continent
    """
    path = []
    current_id = lieu_id
    visited = set()

    while current_id and current_id not in visited:
        visited.add(current_id)
        cur = conn.execute("SELECT * FROM lieu WHERE id = %s", (current_id,))
        row = cur.fetchone()
        if not row:
            break
        path.append(dict(row))
        current_id = row["parent_id"]

    return path


def get_lieu_children(conn, lieu_id, type_filter=None):
    """Récupère les enfants directs d'un lieu."""
    if type_filter:
        cur = conn.execute(
            "SELECT * FROM lieu WHERE parent_id = %s AND type = %s ORDER BY nom",
            (lieu_id, type_filter),
        )
    else:
        cur = conn.execute(
            "SELECT * FROM lieu WHERE parent_id = %s ORDER BY type, nom",
            (lieu_id,),
        )
    return cur.fetchall()


def get_lieu_groupes(conn, lieu_id):
    """Récupère les groupes secondaires d'un lieu (via lieu_groupe)."""
    cur = conn.execute(
        """SELECT l.* FROM lieu l
           JOIN lieu_groupe lg ON lg.groupe_id = l.id
           WHERE lg.lieu_id = %s
           ORDER BY l.nom""",
        (lieu_id,),
    )
    return cur.fetchall()


def get_groupe_membres(conn, groupe_id):
    """Récupère les membres d'un groupe (sous_region transversale)."""
    cur = conn.execute(
        """SELECT l.* FROM lieu l
           JOIN lieu_groupe lg ON lg.lieu_id = l.id
           WHERE lg.groupe_id = %s
           ORDER BY l.nom""",
        (groupe_id,),
    )
    return cur.fetchall()


def get_pays_list(conn):
    """Raccourci : tous les pays, triés par nom."""
    cur = conn.execute(
        "SELECT * FROM lieu WHERE type = 'pays' ORDER BY nom"
    )
    return cur.fetchall()


def get_lieux_stats(conn):
    """Statistiques par type de lieu."""
    cur = conn.execute(
        "SELECT type, COUNT(*) as cnt FROM lieu GROUP BY type ORDER BY type"
    )
    return {r["type"]: r["cnt"] for r in cur.fetchall()}


# ══════════════════════════════════════════════════════════════
#  IMPLANTATIONS — Liens entité ↔ lieu
# ══════════════════════════════════════════════════════════════

def add_implantation(conn, entity_type, entity_id, lieu_id, role, precision=None):
    """Ajoute une implantation (ignore les doublons).

    Returns:
        int ou None: ID de l'implantation créée
    """
    cur = conn.execute(
        """INSERT INTO implantation (entity_type, entity_id, lieu_id, role, precision)
           VALUES (%s, %s, %s, %s, %s)
           ON CONFLICT (entity_type, entity_id, lieu_id, role) DO NOTHING
           RETURNING id""",
        (entity_type, entity_id, lieu_id, role, precision),
    )
    row = cur.fetchone()
    return row["id"] if row else None


def get_entity_lieux(conn, entity_type, entity_id):
    """Récupère tous les lieux d'une entité avec leur rôle.

    Returns:
        list[dict]: implantations avec le nom/type du lieu joint
    """
    cur = conn.execute(
        """SELECT imp.*, l.nom as lieu_nom, l.type as lieu_type,
                  l.code_iso, l.latitude, l.longitude, l.parent_id
           FROM implantation imp
           JOIN lieu l ON l.id = imp.lieu_id
           WHERE imp.entity_type = %s AND imp.entity_id = %s
           ORDER BY imp.role, l.type, l.nom""",
        (entity_type, entity_id),
    )
    return cur.fetchall()


def get_entity_lieux_by_role(conn, entity_type, entity_id, role):
    """Récupère les lieux d'une entité filtrés par rôle."""
    cur = conn.execute(
        """SELECT imp.*, l.nom as lieu_nom, l.type as lieu_type,
                  l.code_iso, l.latitude, l.longitude
           FROM implantation imp
           JOIN lieu l ON l.id = imp.lieu_id
           WHERE imp.entity_type = %s AND imp.entity_id = %s AND imp.role = %s
           ORDER BY l.type, l.nom""",
        (entity_type, entity_id, role),
    )
    return cur.fetchall()


def get_entities_in_lieu(conn, lieu_id, entity_type=None, role=None):
    """Récupère toutes les entités implantées dans un lieu.

    Inclut les entités dans les lieux enfants (récursif via sous-requête).
    """
    query = """
        WITH RECURSIVE lieu_tree AS (
            SELECT id FROM lieu WHERE id = %s
            UNION ALL
            SELECT l.id FROM lieu l JOIN lieu_tree lt ON l.parent_id = lt.id
        )
        SELECT imp.*, l.nom as lieu_nom, l.type as lieu_type
        FROM implantation imp
        JOIN lieu l ON l.id = imp.lieu_id
        WHERE imp.lieu_id IN (SELECT id FROM lieu_tree)
    """
    params = [lieu_id]

    if entity_type:
        query += " AND imp.entity_type = %s"
        params.append(entity_type)

    if role:
        query += " AND imp.role = %s"
        params.append(role)

    query += " ORDER BY imp.entity_type, imp.entity_id"

    cur = conn.execute(query, params)
    return cur.fetchall()


def get_acteur_pays_intervention(conn, acteur_id):
    """Déduit les pays d'intervention d'un acteur via ses initiatives.

    Un acteur intervient dans les pays où ses initiatives sont implantées.

    Returns:
        list[dict]: pays distincts
    """
    cur = conn.execute(
        """SELECT DISTINCT l.id, l.nom, l.code_iso, l.latitude, l.longitude
           FROM implantation imp
           JOIN initiative i ON imp.entity_type = 'initiative' AND imp.entity_id = i.id
           JOIN lieu l ON imp.lieu_id = l.id
           WHERE i.acteur_id = %s
             AND l.type = 'pays'
             AND imp.role = 'intervention'
           ORDER BY l.nom""",
        (acteur_id,),
    )
    return cur.fetchall()


def delete_entity_implantations(conn, entity_type, entity_id):
    """Supprime toutes les implantations d'une entité."""
    conn.execute(
        "DELETE FROM implantation WHERE entity_type = %s AND entity_id = %s",
        (entity_type, entity_id),
    )
