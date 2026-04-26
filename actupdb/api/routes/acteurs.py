"""
ActUp-DB — Routes Acteurs
"""
import logging
from fastapi import APIRouter, Request, Depends, Query

from api.main import render
from api.deps import get_conn
import db.acteurs
import db.lieux
from engine import embeddings as emb_module

logger = logging.getLogger("actupdb.routes.acteurs")
router = APIRouter()


@router.get("/acteurs")
def acteurs_list(
    request: Request,
    search: str = Query(default=None),
    type: str = Query(default=None),
    pays: str = Query(default=None),
    semantic: str = Query(default=None),
    conn=Depends(get_conn),
):
    # Recherche sémantique si demandée et Voyage dispo
    if semantic and emb_module.is_available():
        try:
            query_emb = emb_module.embed_text(semantic, input_type="query")
            acteurs = db.acteurs.search_acteurs_semantic(conn, query_emb, limit=50)
        except Exception as e:
            logger.error(f"Semantic search failed: {e}")
            acteurs = db.acteurs.list_acteurs(conn, search=semantic)
    else:
        acteurs = db.acteurs.list_acteurs(
            conn, search=search, type_filter=type, pays_filter=pays
        )

    # Enrichir chaque acteur avec ses lieux
    acteurs_enriched = []
    for a in acteurs:
        d = dict(a)
        lieux = db.lieux.get_entity_lieux(conn, "acteur", d["id"])
        d["lieux"] = [dict(l) for l in lieux]
        acteurs_enriched.append(d)

    types, pays_list, total = db.acteurs.get_filter_options(conn)
    return render(
        request,
        "acteurs.html",
        {
            "acteurs": acteurs_enriched,
            "types": types,
            "pays_list": pays_list,
            "total": total,
            "search": search or "",
            "semantic": semantic or "",
            "type_filter": type or "all",
            "pays_filter": pays or "all",
            "embeddings_available": emb_module.is_available(),
        },
        active_page="acteurs",
    )


@router.get("/acteurs/{acteur_id}")
def acteur_detail(request: Request, acteur_id: int, conn=Depends(get_conn)):
    acteur = db.acteurs.get_acteur(conn, acteur_id)
    if not acteur:
        return render(request, "404.html", active_page="acteurs")

    initiatives = db.acteurs.get_acteur_initiatives(conn, acteur_id)
    relations = db.acteurs.get_acteur_relations(conn, acteur_id)
    lieux = db.lieux.get_entity_lieux(conn, "acteur", acteur_id)

    # Enrichir initiatives avec leurs lieux
    initiatives_enriched = []
    for ini in initiatives:
        d = dict(ini)
        d["lieux"] = [dict(l) for l in db.lieux.get_entity_lieux(conn, "initiative", d["id"])]
        initiatives_enriched.append(d)

    # data is already a dict from psycopg JSONB
    data = acteur["data"] or {}

    return render(
        request,
        "acteur_detail.html",
        {
            "acteur": acteur,
            "data": data,
            "lieux": [dict(l) for l in lieux],
            "initiatives": initiatives_enriched,
            "relations": relations,
        },
        active_page="acteurs",
    )
