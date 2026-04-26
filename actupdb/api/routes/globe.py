"""
ActUp-DB — Route Globe 3D (visualisation Globe.gl)
"""
from fastapi import APIRouter, Request

from api.main import render

router = APIRouter()


@router.get("/globe")
def globe_view(request: Request):
    """Page de visualisation du globe 3D."""
    return render(request, "globe.html", active_page="globe")
