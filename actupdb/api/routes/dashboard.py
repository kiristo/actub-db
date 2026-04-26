"""
ActUp-DB — Routes Dashboard
"""
from fastapi import APIRouter, Request, Depends
from fastapi.responses import JSONResponse

from api.main import render
from api.deps import get_conn
import db.stats
import db.runs
from engine.runner import get_active_runner

router = APIRouter()


@router.get("/")
def dashboard(request: Request, conn=Depends(get_conn)):
    stats = db.stats.get_dashboard_stats(conn)
    recent_runs = db.runs.list_runs(conn, limit=5)
    recent_pages = db.runs.get_recent_pages(conn, limit=10)
    active = get_active_runner()
    return render(
        request,
        "dashboard.html",
        {
            "stats": stats,
            "runs": recent_runs,
            "recent_pages": recent_pages,
            "runner_active": active is not None,
        },
        active_page="dashboard",
    )


@router.get("/api/stats")
def api_stats(conn=Depends(get_conn)):
    stats = db.stats.get_dashboard_stats(conn)
    if stats.get("last_run"):
        stats["last_run"] = dict(stats["last_run"])
    return JSONResponse(content=stats)


@router.get("/api/status")
def api_status():
    active = get_active_runner()
    if active:
        return JSONResponse(content={
            "running": True,
            "run_id": active.run_id,
            "stats": active.stats.to_dict(),
        })
    return JSONResponse(content={"running": False})
