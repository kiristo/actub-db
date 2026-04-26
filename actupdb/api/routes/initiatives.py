"""
ActUp-DB — Routes Initiatives
"""
import logging
from fastapi import APIRouter, Request, Depends, Query

from api.main import render
from api.deps import get_conn
import db.initiatives
import db.lieux
from engine import embeddings as emb_module

logger = logging.getLogger("actupdb.routes.initiatives")
router = APIRouter()


@router.get("/initiatives")
def initiatives_list(
    request: Request,
    search: str = Query(default=None),
    pays: str = Query(default=None),
    statut: str = Query(default=None),
    semantic: str = Query(default=None),
    conn=Depends(get_conn),
):
    # Recherche sémantique si demandée et Voyage dispo
    if semantic and emb_module.is_available():
        try:
            query_emb = emb_module.embed_text(semantic, input_type="query")
            initiatives = db.initiatives.search_initiatives_semantic(conn, query_emb, limit=50)
        except Exception as e:
            logger.error(f"Semantic search failed: {e}")
            initiatives = db.initiatives.list_initiatives(conn, search=semantic)
    else:
        initiatives = db.initiatives.list_initiatives(
            conn, search=search, pays_filter=pays, statut_filter=statut
        )

    # Enrichir chaque initiative avec ses lieux
    initiatives_enriched = []
    for i in initiatives:
        d = dict(i)
        lieux = db.lieux.get_entity_lieux(conn, "initiative", d["id"])
        d["lieux"] = [dict(l) for l in lieux]
        initiatives_enriched.append(d)

    pays_list, statuts, total = db.initiatives.get_filter_options(conn)
    return render(
        request,
        "initiatives.html",
        {
            "initiatives": initiatives_enriched,
            "pays_list": pays_list,
            "statuts": statuts,
            "total": total,
            "search": search or "",
            "semantic": semantic or "",
            "pays_filter": pays or "all",
            "statut_filter": statut or "all",
            "embeddings_available": emb_module.is_available(),
        },
        active_page="initiatives",
    )


@router.get("/initiatives/{init_id}")
def initiative_detail(request: Request, init_id: int, conn=Depends(get_conn)):
    initiative = db.initiatives.get_initiative(conn, init_id)
    if not initiative:
        return render(request, "404.html", active_page="initiatives")

    # data is already a dict from psycopg JSONB
    data = initiative["data"] or {}
    lieux = db.lieux.get_entity_lieux(conn, "initiative", init_id)

    # Relations
    from db.relations import get_entity_relations
    relations = get_entity_relations(conn, "initiative", init_id)

    return render(
        request,
        "initiative_detail.html",
        {
            "initiative": initiative,
            "data": data,
            "lieux": [dict(l) for l in lieux],
            "relations": relations,
        },
        active_page="initiatives",
    )
