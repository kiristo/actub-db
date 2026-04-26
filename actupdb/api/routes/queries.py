"""
ActUp-DB — Routes Search Queries
"""
from fastapi import APIRouter, Request, Depends, Form
from fastapi.responses import RedirectResponse

from api.main import render, flash
from api.deps import get_conn
import db.sources

router = APIRouter()


@router.get("/queries")
def queries_list(request: Request, conn=Depends(get_conn)):
    queries = db.sources.list_queries(conn)
    return render(
        request,
        "queries.html",
        {"queries": queries},
        active_page="queries",
    )


@router.post("/queries")
def add_query(
    request: Request,
    query: str = Form(...),
    category: str = Form(default=None),
    conn=Depends(get_conn),
):
    is_new = db.sources.add_search_query(conn, query, category=category)
    if is_new:
        flash(request, f"Requête ajoutée : {query}", "success")
    else:
        flash(request, "Cette requête existe déjà.", "warning")
    return RedirectResponse(url="/queries", status_code=303)


@router.post("/queries/{qid}/toggle")
def toggle_query(request: Request, qid: int, conn=Depends(get_conn)):
    db.sources.toggle_query(conn, qid)
    flash(request, "Statut de la requête mis à jour.", "info")
    return RedirectResponse(url="/queries", status_code=303)
