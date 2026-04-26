"""
ActUp-DB — Routes Runs
"""
import threading
import logging

from fastapi import APIRouter, Request, Depends, Form
from fastapi.responses import RedirectResponse

from api.main import render, flash
from api.deps import get_conn
import db.runs
from engine.runner import run_once, stop_active_runner, get_active_runner

logger = logging.getLogger("actupdb.routes.runs")
router = APIRouter()


@router.get("/runs")
def runs_list(request: Request, conn=Depends(get_conn)):
    runs = db.runs.list_runs(conn)
    active = get_active_runner()
    return render(
        request,
        "runs.html",
        {
            "runs": runs,
            "active_runner": active,
            "active_stats": active.stats.to_dict() if active else None,
        },
        active_page="runs",
    )


@router.get("/runs/{run_id}")
def run_detail(request: Request, run_id: int, conn=Depends(get_conn)):
    run = db.runs.get_run(conn, run_id)
    if not run:
        return render(request, "404.html", active_page="runs")

    pages = db.runs.get_run_pages(conn, run_id)

    # Stats du run (stockées en JSONB)
    stats = run["stats"] or {}
    if isinstance(stats, str):
        import json
        stats = json.loads(stats)

    # Sources découvertes pendant ce run (par timestamp)
    discovered_sources = []
    if run["started_at"]:
        cur = conn.execute(
            """SELECT * FROM source
               WHERE created_at >= %s
               AND created_at <= COALESCE(%s, NOW())
               ORDER BY created_at DESC
               LIMIT 200""",
            (run["started_at"], run["finished_at"]),
        )
        discovered_sources = cur.fetchall()

    return render(
        request,
        "run_detail.html",
        {
            "run": run,
            "pages": pages,
            "stats": stats,
            "discovered_sources": discovered_sources,
        },
        active_page="runs",
    )


@router.post("/run/start")
def start_run(
    request: Request,
    mode: str = Form(default="full"),
    discovery_engine: str = Form(default="auto"),
    scraper_engine: str = Form(default="auto"),
    discovery_results: int = Form(default=10),
    max_pages: int = Form(default=20),
    max_api_calls: int = Form(default=40),
    max_tokens: int = Form(default=500000),
    max_duration: int = Form(default=60),
    confidence: float = Form(default=0.75),
    conn=Depends(get_conn),
):
    # Vérifier qu'aucun run n'est déjà actif
    if get_active_runner():
        flash(request, "Un run est déjà en cours. Arrêtez-le d'abord.", "warning")
        return RedirectResponse(url="/runs", status_code=303)

    config = {
        "max_pages": max_pages,
        "max_api_calls": max_api_calls,
        "max_tokens_budget": max_tokens,
        "max_duration_minutes": max_duration,
        "confidence_auto_insert": confidence,
        "discovery_engine": discovery_engine,
        "scraper_engine": scraper_engine,
        "discovery_results_per_query": discovery_results,
    }

    # Lancer dans un thread séparé pour ne pas bloquer FastAPI
    thread = threading.Thread(
        target=run_once,
        kwargs={"mode": mode, "config_overrides": config},
        daemon=True,
        name="actupdb-runner",
    )
    thread.start()

    flash(request, f"Run démarré (mode={mode}, max_pages={max_pages})", "success")
    return RedirectResponse(url="/runs", status_code=303)


@router.post("/run/stop")
def stop_run(request: Request):
    stopped = stop_active_runner()
    if stopped:
        flash(request, "Arrêt demandé — le run va se terminer proprement.", "info")
    else:
        flash(request, "Aucun run actif à arrêter.", "warning")
    return RedirectResponse(url="/runs", status_code=303)
