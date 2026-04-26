"""
ActUp-DB — Routes Candidates (seeds à valider)
"""
from fastapi import APIRouter, Request, Depends, Form
from fastapi.responses import RedirectResponse
from typing import List

from api.main import render, flash
from api.deps import get_conn

router = APIRouter()


@router.get("/candidates")
def candidates_list(request: Request, conn=Depends(get_conn)):
    """Liste les sources candidates en attente de validation."""
    cur = conn.execute(
        """SELECT * FROM source
           WHERE status = 'candidate'
           ORDER BY created_at DESC
           LIMIT 200"""
    )
    candidates = cur.fetchall()

    cur_total = conn.execute(
        "SELECT COUNT(*) as cnt FROM source WHERE status = 'candidate'"
    )
    total = cur_total.fetchone()["cnt"]

    return render(
        request,
        "candidates.html",
        {"candidates": candidates, "total": total},
        active_page="candidates",
    )


@router.post("/candidates/bulk")
def candidates_bulk(
    request: Request,
    action: str = Form(...),
    ids: List[int] = Form(default=[]),
    conn=Depends(get_conn),
):
    """Traitement en lot des candidates : approuver ou rejeter."""
    if not ids:
        flash(request, "Aucune candidate sélectionnée.", "warning")
        return RedirectResponse("/candidates", status_code=303)

    if action == "approve":
        # Passer les candidates en "pending" pour qu'elles entrent dans le pipeline
        placeholders = ", ".join(["%s"] * len(ids))
        conn.execute(
            f"UPDATE source SET status = 'pending', priority = 1 WHERE id IN ({placeholders})",
            ids,
        )
        conn.commit()
        flash(request, f"{len(ids)} candidate(s) validée(s) — ajoutées au pipeline.", "success")

    elif action == "reject":
        # Marquer comme exclues
        placeholders = ", ".join(["%s"] * len(ids))
        conn.execute(
            f"UPDATE source SET status = 'excluded' WHERE id IN ({placeholders})",
            ids,
        )
        conn.commit()
        flash(request, f"{len(ids)} candidate(s) rejetée(s).", "info")

    return RedirectResponse("/candidates", status_code=303)
