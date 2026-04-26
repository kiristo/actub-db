"""
ActUp-DB — Modèles Pydantic
Validation des données + documentation Swagger automatique.
"""
from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, Field


# ── Acteur ───────────────────────────────────────────────

class ActeurCreate(BaseModel):
    nom: str
    description: Optional[str] = None
    type: Optional[str] = None
    statut: str = "inconnu"
    pays: Optional[str] = None
    region: Optional[str] = None
    site_web: Optional[str] = None
    contact: Optional[str] = None
    date_creation: Optional[date] = None
    data: dict = Field(default_factory=dict)
    source_url: Optional[str] = None


class ActeurUpdate(BaseModel):
    nom: Optional[str] = None
    description: Optional[str] = None
    type: Optional[str] = None
    statut: Optional[str] = None
    pays: Optional[str] = None
    region: Optional[str] = None
    site_web: Optional[str] = None
    contact: Optional[str] = None
    date_creation: Optional[date] = None
    data: Optional[dict] = None
    source_url: Optional[str] = None


class Acteur(ActeurCreate):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ── Initiative ───────────────────────────────────────────

class InitiativeCreate(BaseModel):
    nom: str
    description: Optional[str] = None
    acteur_id: Optional[int] = None
    statut: str = "inconnu"
    pays: Optional[str] = None
    region: Optional[str] = None
    date_debut: Optional[date] = None
    date_fin: Optional[date] = None
    beneficiaires: Optional[str] = None
    budget: Optional[str] = None
    data: dict = Field(default_factory=dict)
    source_url: Optional[str] = None


class InitiativeUpdate(BaseModel):
    nom: Optional[str] = None
    description: Optional[str] = None
    acteur_id: Optional[int] = None
    statut: Optional[str] = None
    pays: Optional[str] = None
    region: Optional[str] = None
    date_debut: Optional[date] = None
    date_fin: Optional[date] = None
    beneficiaires: Optional[str] = None
    budget: Optional[str] = None
    data: Optional[dict] = None
    source_url: Optional[str] = None


class Initiative(InitiativeCreate):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ── Relation ─────────────────────────────────────────────

class RelationCreate(BaseModel):
    acteur_a: int
    acteur_b: int
    type_lien: str
    intensite: Optional[int] = Field(None, ge=1, le=5)
    note: Optional[str] = None
    source_url: Optional[str] = None


class Relation(RelationCreate):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True


# ── Source ───────────────────────────────────────────────

class SeedCreate(BaseModel):
    url: str
    notes: Optional[str] = None
    max_depth: int = 2


class Source(BaseModel):
    id: int
    url: str
    domain: Optional[str] = None
    is_seed: bool = False
    discovered_via: Optional[str] = None
    status: str = "pending"
    priority: int = 0
    max_depth: int = 2
    notes: Optional[str] = None
    scrape_count: int = 0
    last_scraped_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ── Search Query ─────────────────────────────────────────

class SearchQueryCreate(BaseModel):
    query: str
    category: Optional[str] = None


class SearchQuery(SearchQueryCreate):
    id: int
    active: bool = True
    results_found: int = 0
    run_count: int = 0
    last_run_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


# ── Scrape Run ───────────────────────────────────────────

class ScrapeRun(BaseModel):
    id: int
    started_at: datetime
    finished_at: Optional[datetime] = None
    status: str = "running"
    stop_reason: Optional[str] = None
    config: Optional[dict] = None
    stats: Optional[dict] = None
    pages_scraped: int = 0
    pages_extracted: int = 0
    pages_inserted: int = 0
    pages_failed: int = 0
    tokens_used: int = 0
    api_calls: int = 0

    class Config:
        from_attributes = True


# ── Scrape Page ──────────────────────────────────────────

class ScrapePage(BaseModel):
    id: int
    run_id: Optional[int] = None
    source_id: Optional[int] = None
    url: str
    http_status: Optional[int] = None
    content_length: Optional[int] = None
    content_hash: Optional[str] = None
    extracted: Optional[dict] = None
    confidence: Optional[float] = None
    entity_type: Optional[str] = None
    inserted_id: Optional[dict] = None
    status: str = "pending"
    review_note: Optional[str] = None
    error: Optional[str] = None
    tokens_used: int = 0
    created_at: datetime

    class Config:
        from_attributes = True


# ── Run config (pour lancer un run depuis l'API) ────────

class RunConfig(BaseModel):
    mode: str = "full"  # full / scrape_only / discovery_only
    max_duration_minutes: int = 60
    max_pages: int = 50
    max_api_calls: int = 40
    max_tokens_budget: int = 500_000
    confidence_auto_insert: float = 0.75
