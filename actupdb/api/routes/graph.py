"""
ActUp-DB — Route Graphe (visualisation sigma.js)
"""
from fastapi import APIRouter, Request

from api.main import render

router = APIRouter()


@router.get("/graph")
def graph_view(request: Request):
    """Page de visualisation du graphe de connaissances."""
    return render(request, "graph.html", active_page="graph")
