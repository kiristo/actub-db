"""
ActUp-DB — Routes Review (validation des pages extraites)
"""
from fastapi import APIRouter, Request, Depends, Form
from fastapi.responses import RedirectResponse

from api.main import render, flash
from api.deps import get_conn
import db.runs
import db.acteurs
import db.initiatives

router = APIRouter()


@router.get("/review")
def review_list(request: Request, conn=Depends(get_conn)):
    pages = db.runs.get_pages_for_review(conn)
    return render(
        request,
        "review.html",
        {"pages": pages},
        active_page="review",
    )


@router.get("/review/{page_id}")
def review_detail(request: Request, page_id: int, conn=Depends(get_conn)):
    page = db.runs.get_page(conn, page_id)
    if not page:
        return render(request, "404.html", active_page="review")

    # extracted is already a dict from psycopg JSONB
    extracted = page["extracted"] or {}

    return render(
        request,
        "review_detail.html",
        {
            "page": page,
            "extracted": extracted,
        },
        active_page="review",
    )


@router.post("/review/{page_id}")
def review_action(
    request: Request,
    page_id: int,
    action: str = Form(...),
    note: str = Form(default=None),
    conn=Depends(get_conn),
):
    page = db.runs.get_page(conn, page_id)
    if not page:
        flash(request, "Page introuvable.", "danger")
        return RedirectResponse(url="/review", status_code=303)

    if action == "approve":
        extracted = page["extracted"] or {}
        inserted_ids = {}

        # Insert acteurs from extracted data
        for acteur_data in extracted.get("acteurs", []):
            try:
                aid = db.acteurs.insert_acteur(
                    conn,
                    nom=acteur_data.get("nom", "Inconnu"),
                    description=acteur_data.get("description"),
                    type_=acteur_data.get("type"),
                    statut=acteur_data.get("statut", "inconnu"),
                    pays=acteur_data.get("pays"),
                    region=acteur_data.get("region"),
                    site_web=acteur_data.get("site_web"),
                    contact=acteur_data.get("contact"),
                    data=acteur_data.get("data"),
                    source_url=page.get("url"),
                )
                inserted_ids.setdefault("acteurs", []).append(aid)
            except Exception:
                pass

        # Insert initiatives from extracted data
        for init_data in extracted.get("initiatives", []):
            try:
                iid = db.initiatives.insert_initiative(
                    conn,
                    nom=init_data.get("nom", "Inconnue"),
                    description=init_data.get("description"),
                    acteur_id=init_data.get("acteur_id"),
                    statut=init_data.get("statut", "inconnu"),
                    pays=init_data.get("pays"),
                    region=init_data.get("region"),
                    data=init_data.get("data"),
                    source_url=page.get("url"),
                )
                inserted_ids.setdefault("initiatives", []).append(iid)
            except Exception:
                pass

        conn.commit()
        db.runs.update_page_status(
            conn, page_id, "approved", inserted_id=inserted_ids, review_note=note
        )
        flash(request, "Page approuvée et données insérées.", "success")

    elif action == "reject":
        db.runs.update_page_status(
            conn, page_id, "rejected", review_note=note
        )
        flash(request, "Page rejetée.", "info")

    else:
        flash(request, f"Action inconnue : {action}", "warning")

    return RedirectResponse(url="/review", status_code=303)
