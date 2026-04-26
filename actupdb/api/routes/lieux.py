"""
ActUp-DB — Routes Lieux (référentiel géographique)
"""
from fastapi import APIRouter, Request, Depends

from api.main import render
from api.deps import get_conn
import db.lieux

router = APIRouter()


@router.get("/lieux")
def lieux_list(
    request: Request,
    type: str = None,
    search: str = None,
    conn=Depends(get_conn),
):
    """Page de consultation du référentiel géographique."""
    # Stats par type
    stats = db.lieux.get_lieux_stats(conn)

    # Arborescence : continents avec enfants
    continents = db.lieux.list_lieux(conn, type_filter="continent")
    tree = []
    for c in continents:
        cd = dict(c)
        cd["children"] = [dict(sr) for sr in db.lieux.get_lieu_children(conn, c["id"])]
        for sr in cd["children"]:
            sr["children"] = [dict(p) for p in db.lieux.get_lieu_children(conn, sr["id"])]
        tree.append(cd)

    # Résultats de recherche
    results = None
    if search:
        results = [dict(r) for r in db.lieux.list_lieux(conn, search=search)]
    elif type:
        results = [dict(r) for r in db.lieux.list_lieux(conn, type_filter=type)]

    # Groupes transversaux (sous_region sans code_iso = zones transversales)
    groupes = []
    cur = conn.execute(
        """SELECT l.*, COUNT(lg.lieu_id) as nb_membres
           FROM lieu l
           LEFT JOIN lieu_groupe lg ON lg.groupe_id = l.id
           WHERE l.type = 'sous_region' AND l.code_iso IS NULL
           GROUP BY l.id
           ORDER BY l.nom"""
    )
    groupes = [dict(r) for r in cur.fetchall()]

    return render(request, "lieux.html",
        stats=stats,
        tree=tree,
        results=results,
        groupes=groupes,
        search=search or "",
        type_filter=type or "",
        active_page="lieux",
    )


@router.get("/lieux/{lieu_id}")
def lieu_detail(request: Request, lieu_id: int, conn=Depends(get_conn)):
    """Page de détail d'un lieu."""
    lieu = db.lieux.get_lieu(conn, lieu_id)
    if not lieu:
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url="/lieux", status_code=302)

    lieu = dict(lieu)

    # Hiérarchie (chemin vers la racine)
    hierarchy = db.lieux.get_lieu_hierarchy(conn, lieu_id)

    # Enfants directs
    children = [dict(c) for c in db.lieux.get_lieu_children(conn, lieu_id)]

    # Groupes secondaires (lieu_groupe dont ce lieu est membre)
    groupes = [dict(g) for g in db.lieux.get_lieu_groupes(conn, lieu_id)]

    # Membres (si ce lieu est un groupe)
    membres = [dict(m) for m in db.lieux.get_groupe_membres(conn, lieu_id)]

    # Entités implantées dans ce lieu (et sous-lieux)
    implantations_raw = db.lieux.get_entities_in_lieu(conn, lieu_id)
    # Enrichir avec les noms des entités
    acteurs_impl = []
    initiatives_impl = []
    for imp in implantations_raw:
        imp = dict(imp)
        if imp["entity_type"] == "acteur":
            cur = conn.execute("SELECT nom, type FROM acteur WHERE id = %s", (imp["entity_id"],))
            row = cur.fetchone()
            if row:
                imp["entity_nom"] = row["nom"]
                imp["entity_subtype"] = row["type"] or ""
                acteurs_impl.append(imp)
        elif imp["entity_type"] == "initiative":
            cur = conn.execute("SELECT nom FROM initiative WHERE id = %s", (imp["entity_id"],))
            row = cur.fetchone()
            if row:
                imp["entity_nom"] = row["nom"]
                initiatives_impl.append(imp)

    return render(request, "lieu_detail.html",
        lieu=lieu,
        hierarchy=hierarchy,
        children=children,
        groupes=groupes,
        membres=membres,
        acteurs_impl=acteurs_impl,
        initiatives_impl=initiatives_impl,
        active_page="lieux",
    )
