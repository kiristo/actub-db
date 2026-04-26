"""
ActUp-DB — Routes Sources & Seeds
"""
import json
from typing import List, Optional
from fastapi import APIRouter, Request, Depends, Form, Query
from fastapi.responses import RedirectResponse, JSONResponse

from api.main import render, flash
from api.deps import get_conn
import db.sources

router = APIRouter()


@router.get("/sources")
def sources_list(
    request: Request,
    status: str = Query(default=None),
    conn=Depends(get_conn),
):
    counts = db.sources.get_source_counts(conn)
    return render(
        request,
        "sources.html",
        {
            "counts": counts,
            "status_filter": status or "all",
        },
        active_page="sources",
    )


@router.get("/api/sources")
def sources_api(
    request: Request,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=0, le=1000),
    status: Optional[str] = Query(default=None),
    sort: str = Query(default="id"),
    dir: str = Query(default="desc"),
    search: Optional[str] = Query(default=None),
    # Column filters arrive as f_url=xxx, f_domain=yyy, etc.
    f_id: Optional[str] = Query(default=None),
    f_url: Optional[str] = Query(default=None),
    f_domain: Optional[str] = Query(default=None),
    f_status: Optional[str] = Query(default=None),
    f_priority: Optional[str] = Query(default=None),
    f_discovered_via: Optional[str] = Query(default=None),
    f_scrape_count: Optional[str] = Query(default=None),
    f_last_scraped_at: Optional[str] = Query(default=None),
    conn=Depends(get_conn),
):
    """API JSON pour la grille Sources avec pagination serveur."""
    col_filters = {}
    for col, val in [
        ("id", f_id), ("url", f_url), ("domain", f_domain),
        ("status", f_status), ("priority", f_priority),
        ("discovered_via", f_discovered_via),
        ("scrape_count", f_scrape_count), ("last_scraped_at", f_last_scraped_at),
    ]:
        if val:
            col_filters[col] = val

    rows, total = db.sources.list_sources_paginated(
        conn,
        page=page,
        page_size=page_size,
        status_filter=status,
        sort_col=sort,
        sort_dir=dir,
        search=search,
        col_filters=col_filters or None,
    )

    # Serialize rows
    import math
    data = []
    for r in rows:
        data.append({
            "id": r["id"],
            "url": r["url"],
            "domain": r["domain"] or "",
            "status": r["status"] or "",
            "priority": r["priority"] or 0,
            "discovered_via": r["discovered_via"] or "",
            "scrape_count": r["scrape_count"] or 0,
            "last_scraped_at": str(r["last_scraped_at"] or ""),
        })

    total_pages = max(1, math.ceil(total / page_size)) if page_size > 0 else 1
    return JSONResponse({
        "rows": data,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    })


@router.post("/sources/bulk")
def sources_bulk_action(
    request: Request,
    source_ids: List[int] = Form(default=[]),
    action: str = Form(...),
    conn=Depends(get_conn),
):
    """Action groupée sur les sources sélectionnées."""
    if not source_ids:
        flash(request, "Aucune source sélectionnée.", "warning")
        return RedirectResponse(url="/sources", status_code=303)

    new_status = None
    if action == "to_pending":
        new_status = "pending"
    elif action == "to_excluded":
        new_status = "excluded"

    if new_status:
        placeholders = ",".join(["%s"] * len(source_ids))
        conn.execute(
            f"UPDATE source SET status = %s WHERE id IN ({placeholders})",
            [new_status] + source_ids,
        )
        conn.commit()
        flash(request, f"{len(source_ids)} source(s) passée(s) en « {new_status} ».", "success")
    else:
        flash(request, f"Action inconnue : {action}", "error")

    return RedirectResponse(url="/sources", status_code=303)


@router.get("/seeds")
def seeds_page(request: Request, conn=Depends(get_conn)):
    seeds = db.sources.get_seeds(conn)
    return render(
        request,
        "seeds.html",
        {"seeds": seeds},
        active_page="seeds",
    )


@router.post("/seeds")
def add_seed(
    request: Request,
    url: str = Form(...),
    notes: str = Form(default=None),
    max_depth: int = Form(default=2),
    conn=Depends(get_conn),
):
    is_new = db.sources.add_seed_url(conn, url, notes=notes, max_depth=max_depth)
    if is_new:
        flash(request, f"Seed ajoutée : {url}", "success")
    else:
        flash(request, f"Seed mise à jour : {url}", "info")
    return RedirectResponse(url="/seeds", status_code=303)
