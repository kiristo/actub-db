"""
ActUp-DB — Application FastAPI
"""
import logging
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from config import SECRET_KEY
from db.connection import init_pool, close_pool, init_db

logger = logging.getLogger("actupdb.api")

TEMPLATES_DIR = Path(__file__).parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup / shutdown."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )
    init_pool()
    init_db()
    logger.info("ActUp-DB started")
    yield
    close_pool()
    logger.info("ActUp-DB stopped")


app = FastAPI(
    title="ActUp-DB",
    description="Base de connaissances intelligente — acteurs & initiatives citoyennes",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)


# ── Flash messages (simple, via session) ─────────────────

def flash(request: Request, message: str, category: str = "info"):
    """Ajoute un message flash dans la session."""
    if "_flashes" not in request.session:
        request.session["_flashes"] = []
    request.session["_flashes"].append({"category": category, "message": message})


def get_flashes(request: Request):
    """Récupère et vide les messages flash."""
    flashes = request.session.pop("_flashes", [])
    return flashes


# ── Template helpers ─────────────────────────────────────

def render(request: Request, template_name: str, context: dict = None, **kwargs):
    """Raccourci pour render un template avec flash messages et page active."""
    ctx = {
        "request": request,
        "flashes": get_flashes(request),
        "active_page": kwargs.get("active_page", ""),
    }
    if context:
        ctx.update(context)
    ctx.update(kwargs)
    return templates.TemplateResponse(request, template_name, ctx)


# ── Inclure les routes ───────────────────────────────────

from api.routes import dashboard, acteurs, initiatives, relations, sources, queries, runs, review, candidates, api_rest, graph, globe, lieux

app.include_router(dashboard.router)
app.include_router(acteurs.router)
app.include_router(initiatives.router)
app.include_router(relations.router)
app.include_router(sources.router)
app.include_router(queries.router)
app.include_router(runs.router)
app.include_router(review.router)
app.include_router(candidates.router)
app.include_router(graph.router)
app.include_router(globe.router)
app.include_router(lieux.router)
app.include_router(api_rest.router)
