"""
ActUp-DB — Routes Relations
"""
from fastapi import APIRouter, Request, Depends, Query

from api.main import render
from api.deps import get_conn
import db.relations

router = APIRouter()


@router.get("/relations")
def relations_list(
    request: Request,
    type: str = Query(default=None),
    entity: str = Query(default=None),
    conn=Depends(get_conn),
):
    relations = db.relations.list_relations(
        conn, type_filter=type, entity_filter=entity
    )
    relation_types = db.relations.get_relation_types(conn)
    total = db.relations.get_total(conn)
    return render(
        request,
        "relations.html",
        {
            "relations": relations,
            "types": relation_types,
            "total": total,
            "type_filter": type or "all",
            "entity_filter": entity or "all",
        },
        active_page="relations",
    )
