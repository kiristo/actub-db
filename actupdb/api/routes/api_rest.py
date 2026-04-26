"""
ActUp-DB — API REST JSON
Préfixe : /api/
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Body
from pydantic import BaseModel, Field
from typing import Optional

from api.deps import get_conn
import db.acteurs
import db.initiatives
import db.relations
import db.sources
import db.runs
import db.stats
import db.lieux

router = APIRouter(prefix="/api", tags=["api"])


# ── Helpers ─────────────────────────────────────────────────

def row_to_dict(row):
    """Convertit un Row psycopg en dict sérialisable JSON."""
    if row is None:
        return None
    d = dict(row)
    # Convertir les types non-sérialisables
    for k, v in d.items():
        if hasattr(v, "isoformat"):
            d[k] = v.isoformat()
        elif k == "embedding":
            d[k] = None  # On n'expose pas les vecteurs bruts
    return d


def rows_to_list(rows):
    return [row_to_dict(r) for r in rows]


# ══════════════════════════════════════════════════════════════
#  ACTEURS
# ══════════════════════════════════════════════════════════════

class ActeurCreate(BaseModel):
    nom: str
    description: Optional[str] = None
    type: Optional[str] = Field(None, alias="type_")
    statut: Optional[str] = "inconnu"
    site_web: Optional[str] = None
    contact: Optional[str] = None
    date_creation: Optional[str] = None
    data: Optional[dict] = None
    source_url: Optional[str] = None
    lieux: Optional[list] = None

    class Config:
        populate_by_name = True


class ActeurUpdate(BaseModel):
    nom: Optional[str] = None
    description: Optional[str] = None
    type_: Optional[str] = None
    statut: Optional[str] = None
    site_web: Optional[str] = None
    contact: Optional[str] = None
    data: Optional[dict] = None


@router.get("/acteurs")
def api_list_acteurs(
    search: str = Query(default=None),
    type: str = Query(default=None),
    pays: str = Query(default=None),
    limit: int = Query(default=200, le=1000),
    conn=Depends(get_conn),
):
    """Liste les acteurs avec filtres optionnels."""
    acteurs = db.acteurs.list_acteurs(
        conn, search=search, type_filter=type, pays_filter=pays, limit=limit
    )
    # Enrichir avec les lieux
    results = []
    for a in acteurs:
        d = row_to_dict(a)
        lieux = db.lieux.get_entity_lieux(conn, "acteur", a["id"])
        d["lieux"] = rows_to_list(lieux)
        results.append(d)
    return {"count": len(results), "results": results}


@router.get("/acteurs/{acteur_id}")
def api_get_acteur(acteur_id: int, conn=Depends(get_conn)):
    """Détail d'un acteur avec ses initiatives, relations et lieux."""
    acteur = db.acteurs.get_acteur(conn, acteur_id)
    if not acteur:
        raise HTTPException(status_code=404, detail="Acteur non trouvé")

    initiatives = db.acteurs.get_acteur_initiatives(conn, acteur_id)
    relations = db.acteurs.get_acteur_relations(conn, acteur_id)
    lieux = db.lieux.get_entity_lieux(conn, "acteur", acteur_id)
    return {
        "acteur": row_to_dict(acteur),
        "lieux": rows_to_list(lieux),
        "initiatives": rows_to_list(initiatives),
        "relations": rows_to_list(relations),
    }


@router.post("/acteurs", status_code=201)
def api_create_acteur(body: ActeurCreate, conn=Depends(get_conn)):
    """Crée un nouvel acteur."""
    acteur_id = db.acteurs.insert_acteur(
        conn,
        nom=body.nom,
        description=body.description,
        type_=body.type,
        statut=body.statut,
        site_web=body.site_web,
        contact=body.contact,
        date_creation=body.date_creation,
        data=body.data,
        source_url=body.source_url,
    )
    # Insérer les lieux si fournis
    if body.lieux:
        for lieu_data in body.lieux:
            lieu_id = db.lieux.resolve_lieu_from_extraction(conn, lieu_data)
            if lieu_id:
                role = lieu_data.get("role", "intervention")
                db.lieux.add_implantation(conn, "acteur", acteur_id, lieu_id, role)
    conn.commit()
    return {"id": acteur_id, "message": "Acteur créé"}


@router.put("/acteurs/{acteur_id}")
def api_update_acteur(acteur_id: int, body: ActeurUpdate, conn=Depends(get_conn)):
    """Met à jour un acteur existant."""
    existing = db.acteurs.get_acteur(conn, acteur_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Acteur non trouvé")

    updates = body.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="Aucun champ à modifier")

    db.acteurs.update_acteur(conn, acteur_id, **updates)
    conn.commit()
    return {"id": acteur_id, "message": "Acteur mis à jour"}


@router.delete("/acteurs/{acteur_id}")
def api_delete_acteur(acteur_id: int, conn=Depends(get_conn)):
    """Supprime un acteur."""
    existing = db.acteurs.get_acteur(conn, acteur_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Acteur non trouvé")

    db.acteurs.delete_acteur(conn, acteur_id)
    conn.commit()
    return {"id": acteur_id, "message": "Acteur supprimé"}


# ══════════════════════════════════════════════════════════════
#  INITIATIVES
# ══════════════════════════════════════════════════════════════

class InitiativeCreate(BaseModel):
    nom: str
    description: Optional[str] = None
    acteur_id: Optional[int] = None
    statut: Optional[str] = "inconnu"
    date_debut: Optional[str] = None
    date_fin: Optional[str] = None
    beneficiaires: Optional[str] = None
    budget: Optional[str] = None
    data: Optional[dict] = None
    source_url: Optional[str] = None
    lieux: Optional[list] = None


class InitiativeUpdate(BaseModel):
    nom: Optional[str] = None
    description: Optional[str] = None
    acteur_id: Optional[int] = None
    statut: Optional[str] = None
    date_debut: Optional[str] = None
    date_fin: Optional[str] = None
    beneficiaires: Optional[str] = None
    budget: Optional[str] = None
    data: Optional[dict] = None


@router.get("/initiatives")
def api_list_initiatives(
    search: str = Query(default=None),
    pays: str = Query(default=None),
    statut: str = Query(default=None),
    limit: int = Query(default=200, le=1000),
    conn=Depends(get_conn),
):
    """Liste les initiatives avec filtres optionnels."""
    initiatives = db.initiatives.list_initiatives(
        conn, search=search, pays_filter=pays, statut_filter=statut, limit=limit
    )
    results = []
    for i in initiatives:
        d = row_to_dict(i)
        lieux = db.lieux.get_entity_lieux(conn, "initiative", i["id"])
        d["lieux"] = rows_to_list(lieux)
        results.append(d)
    return {"count": len(results), "results": results}


@router.get("/initiatives/{init_id}")
def api_get_initiative(init_id: int, conn=Depends(get_conn)):
    """Détail d'une initiative avec ses relations et lieux."""
    initiative = db.initiatives.get_initiative(conn, init_id)
    if not initiative:
        raise HTTPException(status_code=404, detail="Initiative non trouvée")

    from db.relations import get_entity_relations
    relations = get_entity_relations(conn, "initiative", init_id)
    lieux = db.lieux.get_entity_lieux(conn, "initiative", init_id)
    return {
        "initiative": row_to_dict(initiative),
        "lieux": rows_to_list(lieux),
        "relations": rows_to_list(relations),
    }


@router.post("/initiatives", status_code=201)
def api_create_initiative(body: InitiativeCreate, conn=Depends(get_conn)):
    """Crée une nouvelle initiative."""
    init_id = db.initiatives.insert_initiative(
        conn,
        nom=body.nom,
        description=body.description,
        acteur_id=body.acteur_id,
        statut=body.statut,
        date_debut=body.date_debut,
        date_fin=body.date_fin,
        beneficiaires=body.beneficiaires,
        budget=body.budget,
        data=body.data,
        source_url=body.source_url,
    )
    # Insérer les lieux si fournis
    if body.lieux:
        for lieu_data in body.lieux:
            lieu_id = db.lieux.resolve_lieu_from_extraction(conn, lieu_data)
            if lieu_id:
                role = lieu_data.get("role", "intervention")
                db.lieux.add_implantation(conn, "initiative", init_id, lieu_id, role)
    conn.commit()
    return {"id": init_id, "message": "Initiative créée"}


@router.put("/initiatives/{init_id}")
def api_update_initiative(init_id: int, body: InitiativeUpdate, conn=Depends(get_conn)):
    """Met à jour une initiative existante."""
    existing = db.initiatives.get_initiative(conn, init_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Initiative non trouvée")

    updates = body.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(status_code=400, detail="Aucun champ à modifier")

    db.initiatives.update_initiative(conn, init_id, **updates)
    conn.commit()
    return {"id": init_id, "message": "Initiative mise à jour"}


@router.delete("/initiatives/{init_id}")
def api_delete_initiative(init_id: int, conn=Depends(get_conn)):
    """Supprime une initiative."""
    existing = db.initiatives.get_initiative(conn, init_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Initiative non trouvée")

    db.initiatives.delete_initiative(conn, init_id)
    conn.commit()
    return {"id": init_id, "message": "Initiative supprimée"}


# ══════════════════════════════════════════════════════════════
#  RELATIONS
# ══════════════════════════════════════════════════════════════

class RelationCreate(BaseModel):
    source_type: str
    source_id: int
    target_type: str
    target_id: int
    type_lien: str
    role_source: Optional[str] = None
    role_target: Optional[str] = None
    intensite: Optional[int] = Field(None, ge=1, le=5)
    note: Optional[str] = None
    source_url: Optional[str] = None


@router.get("/relations")
def api_list_relations(
    type: str = Query(default=None),
    entity: str = Query(default=None),
    limit: int = Query(default=200, le=1000),
    conn=Depends(get_conn),
):
    """Liste les relations avec filtres optionnels."""
    relations = db.relations.list_relations(
        conn, type_filter=type, entity_filter=entity, limit=limit
    )
    return {"count": len(relations), "results": rows_to_list(relations)}


@router.post("/relations", status_code=201)
def api_create_relation(body: RelationCreate, conn=Depends(get_conn)):
    """Crée une nouvelle relation entre deux entités."""
    rel_id = db.relations.insert_relation(
        conn,
        source_type=body.source_type,
        source_id=body.source_id,
        target_type=body.target_type,
        target_id=body.target_id,
        type_lien=body.type_lien,
        role_source=body.role_source,
        role_target=body.role_target,
        intensite=body.intensite,
        note=body.note,
        source_url=body.source_url,
    )
    conn.commit()
    if rel_id is None:
        raise HTTPException(status_code=409, detail="Relation déjà existante")
    return {"id": rel_id, "message": "Relation créée"}


@router.delete("/relations/{rel_id}")
def api_delete_relation(rel_id: int, conn=Depends(get_conn)):
    """Supprime une relation."""
    conn.execute("DELETE FROM relation WHERE id = %s", (rel_id,))
    conn.commit()
    return {"id": rel_id, "message": "Relation supprimée"}


# ══════════════════════════════════════════════════════════════
#  LIEUX
# ══════════════════════════════════════════════════════════════

@router.get("/lieux")
def api_list_lieux(
    type: str = Query(default=None),
    search: str = Query(default=None),
    parent_id: int = Query(default=None),
    limit: int = Query(default=500, le=2000),
    conn=Depends(get_conn),
):
    """Liste les lieux avec filtres optionnels."""
    lieux = db.lieux.list_lieux(
        conn, type_filter=type, parent_id=parent_id, search=search, limit=limit
    )
    return {"count": len(lieux), "results": rows_to_list(lieux)}


@router.get("/lieux/pays")
def api_list_pays(conn=Depends(get_conn)):
    """Liste tous les pays."""
    pays = db.lieux.get_pays_list(conn)
    return {"count": len(pays), "results": rows_to_list(pays)}


@router.get("/lieux/stats")
def api_lieux_stats(conn=Depends(get_conn)):
    """Statistiques du référentiel géographique."""
    return db.lieux.get_lieux_stats(conn)


@router.get("/lieux/{lieu_id}")
def api_get_lieu(lieu_id: int, conn=Depends(get_conn)):
    """Détail d'un lieu avec sa hiérarchie et ses entités."""
    lieu = db.lieux.get_lieu(conn, lieu_id)
    if not lieu:
        raise HTTPException(status_code=404, detail="Lieu non trouvé")

    hierarchy = db.lieux.get_lieu_hierarchy(conn, lieu_id)
    children = db.lieux.get_lieu_children(conn, lieu_id)
    entities = db.lieux.get_entities_in_lieu(conn, lieu_id)

    return {
        "lieu": row_to_dict(lieu),
        "hierarchy": rows_to_list(hierarchy),
        "children": rows_to_list(children),
        "entities": rows_to_list(entities),
    }


# ══════════════════════════════════════════════════════════════
#  SOURCES
# ══════════════════════════════════════════════════════════════

class SourceCreate(BaseModel):
    url: str
    notes: Optional[str] = None
    max_depth: int = 2
    priority: int = 1


@router.get("/sources")
def api_list_sources(
    status: str = Query(default=None),
    limit: int = Query(default=200, le=1000),
    conn=Depends(get_conn),
):
    """Liste les sources avec filtre par statut."""
    sources = db.sources.list_sources(conn, status_filter=status, limit=limit)
    counts = db.sources.get_source_counts(conn)
    return {
        "count": len(sources),
        "by_status": counts,
        "results": rows_to_list(sources),
    }


@router.post("/sources", status_code=201)
def api_add_source(body: SourceCreate, conn=Depends(get_conn)):
    """Ajoute une URL seed."""
    is_new = db.sources.add_seed_url(
        conn, body.url, notes=body.notes,
        max_depth=body.max_depth, priority=body.priority,
    )
    return {
        "url": body.url,
        "is_new": is_new,
        "message": "Source ajoutée" if is_new else "Source mise à jour",
    }


# ══════════════════════════════════════════════════════════════
#  SEARCH QUERIES
# ══════════════════════════════════════════════════════════════

class SearchQueryCreate(BaseModel):
    query: str
    category: Optional[str] = None


@router.get("/queries")
def api_list_queries(
    active_only: bool = Query(default=False),
    conn=Depends(get_conn),
):
    """Liste les requêtes de recherche."""
    queries = db.sources.list_queries(conn, active_only=active_only)
    return {"count": len(queries), "results": rows_to_list(queries)}


@router.post("/queries", status_code=201)
def api_add_query(body: SearchQueryCreate, conn=Depends(get_conn)):
    """Ajoute une requête de recherche."""
    is_new = db.sources.add_search_query(conn, body.query, category=body.category)
    if not is_new:
        raise HTTPException(status_code=409, detail="Requête déjà existante")
    return {"query": body.query, "message": "Requête ajoutée"}


@router.put("/queries/{query_id}/toggle")
def api_toggle_query(query_id: int, conn=Depends(get_conn)):
    """Active ou désactive une requête de recherche."""
    db.sources.toggle_query(conn, query_id)
    return {"id": query_id, "message": "Requête basculée"}


@router.delete("/queries/{query_id}")
def api_delete_query(query_id: int, conn=Depends(get_conn)):
    """Supprime une requête de recherche."""
    conn.execute("DELETE FROM search_query WHERE id = %s", (query_id,))
    conn.commit()
    return {"id": query_id, "message": "Requête supprimée"}


# ══════════════════════════════════════════════════════════════
#  RUNS
# ══════════════════════════════════════════════════════════════

@router.get("/runs")
def api_list_runs(
    limit: int = Query(default=50, le=200),
    conn=Depends(get_conn),
):
    """Liste les runs de scraping."""
    runs = db.runs.list_runs(conn, limit=limit)
    return {"count": len(runs), "results": rows_to_list(runs)}


@router.get("/runs/{run_id}")
def api_get_run(run_id: int, conn=Depends(get_conn)):
    """Détail d'un run avec ses pages traitées."""
    run = db.runs.get_run(conn, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run non trouvé")

    pages = db.runs.get_run_pages(conn, run_id)

    # Sources découvertes pendant ce run
    cur = conn.execute(
        """SELECT * FROM source
           WHERE discovered_via LIKE %s
           ORDER BY created_at""",
        (f"%run:{run_id}%",),
    )
    discovered = cur.fetchall()

    return {
        "run": row_to_dict(run),
        "pages": rows_to_list(pages),
        "discovered_sources": rows_to_list(discovered),
    }


# ══════════════════════════════════════════════════════════════
#  DASHBOARD / STATS
# ══════════════════════════════════════════════════════════════

@router.get("/stats")
def api_stats(conn=Depends(get_conn)):
    """Statistiques globales du système."""
    stats = db.stats.get_dashboard_stats(conn)
    # Sérialiser le last_run
    if stats.get("last_run"):
        stats["last_run"] = row_to_dict(stats["last_run"])
    return stats


# ══════════════════════════════════════════════════════════════
#  CANDIDATES
# ══════════════════════════════════════════════════════════════

@router.get("/candidates")
def api_list_candidates(
    limit: int = Query(default=200, le=1000),
    conn=Depends(get_conn),
):
    """Liste les sources candidates en attente de validation."""
    cur = conn.execute(
        "SELECT * FROM source WHERE status = 'candidate' ORDER BY created_at DESC LIMIT %s",
        (limit,),
    )
    candidates = cur.fetchall()
    return {"count": len(candidates), "results": rows_to_list(candidates)}


@router.post("/candidates/approve")
def api_approve_candidates(ids: list[int] = Body(...), conn=Depends(get_conn)):
    """Approuve des candidates (passe en pending)."""
    if not ids:
        raise HTTPException(status_code=400, detail="Liste d'IDs vide")
    placeholders = ", ".join(["%s"] * len(ids))
    conn.execute(
        f"UPDATE source SET status = 'pending', priority = 1 WHERE id IN ({placeholders}) AND status = 'candidate'",
        ids,
    )
    conn.commit()
    return {"approved": len(ids), "message": "Candidates approuvées"}


@router.post("/candidates/reject")
def api_reject_candidates(ids: list[int] = Body(...), conn=Depends(get_conn)):
    """Rejette des candidates (passe en excluded)."""
    if not ids:
        raise HTTPException(status_code=400, detail="Liste d'IDs vide")
    placeholders = ", ".join(["%s"] * len(ids))
    conn.execute(
        f"UPDATE source SET status = 'excluded' WHERE id IN ({placeholders}) AND status = 'candidate'",
        ids,
    )
    conn.commit()
    return {"rejected": len(ids), "message": "Candidates rejetées"}


# ══════════════════════════════════════════════════════════════
#  RECHERCHE SÉMANTIQUE
# ══════════════════════════════════════════════════════════════

@router.get("/search")
def api_semantic_search(
    q: str = Query(..., min_length=2),
    type: str = Query(default="all", pattern="^(all|acteur|initiative)$"),
    limit: int = Query(default=20, le=100),
    conn=Depends(get_conn),
):
    """Recherche sémantique cross-entités via Voyage AI."""
    from engine import embeddings as emb_module

    if not emb_module.is_available():
        raise HTTPException(
            status_code=503,
            detail="Voyage AI non configuré (VOYAGE_API_KEY manquante)",
        )

    query_embedding = emb_module.embed_text(q, input_type="query")
    results = {"query": q, "acteurs": [], "initiatives": []}

    if type in ("all", "acteur"):
        acteurs = db.acteurs.search_acteurs_semantic(conn, query_embedding, limit=limit)
        results["acteurs"] = rows_to_list(acteurs)

    if type in ("all", "initiative"):
        initiatives = db.initiatives.search_initiatives_semantic(conn, query_embedding, limit=limit)
        results["initiatives"] = rows_to_list(initiatives)

    return results


# ══════════════════════════════════════════════════════════════
#  GRAPHE (données pour sigma.js)
# ══════════════════════════════════════════════════════════════

@router.get("/graph")
def api_graph(conn=Depends(get_conn)):
    """Retourne le graphe complet : nœuds (acteurs, initiatives, pays) + arêtes (relations + implantations).

    Format optimisé pour graphology / sigma.js.
    Les pays sont désormais tirés du référentiel lieu via implantation.
    """
    # ── Nœuds : acteurs ──
    acteurs = db.acteurs.list_acteurs(conn, limit=2000)
    # ── Nœuds : initiatives ──
    initiatives = db.initiatives.list_initiatives(conn, limit=2000)
    # ── Arêtes : relations ──
    relations = db.relations.list_relations(conn, limit=5000)

    nodes = []
    edges = []
    pays_set = set()  # (pays_nom, lieu_id)

    # Pré-charger les implantations pour tous les acteurs et initiatives
    acteur_lieux = {}
    initiative_lieux = {}

    for a in acteurs:
        d = dict(a)
        aid = d["id"]
        lieux = db.lieux.get_entity_lieux(conn, "acteur", aid)
        acteur_lieux[aid] = [dict(l) for l in lieux]

        # Déterminer le pays principal (siège, ou premier lieu pays)
        pays_principal = ""
        for l in acteur_lieux[aid]:
            if l["lieu_type"] == "pays":
                pays_set.add((l["lieu_nom"], l["lieu_id"]))
                if l["role"] == "siege" or not pays_principal:
                    pays_principal = l["lieu_nom"]
            # Si c'est une ville/region, remonter au pays parent
            elif l.get("parent_id"):
                parent = db.lieux.get_lieu(conn, l["parent_id"])
                if parent and parent["type"] == "pays":
                    pays_set.add((parent["nom"], parent["id"]))
                    if not pays_principal:
                        pays_principal = parent["nom"]

        data = d.get("data") or {}
        nodes.append({
            "key": f"a:{aid}",
            "type": "acteur",
            "label": d["nom"],
            "attributes": {
                "entity_type": "acteur",
                "acteur_type": d.get("type") or "inconnu",
                "pays": pays_principal,
                "statut": d.get("statut") or "inconnu",
                "description": data.get("description") or d.get("description") or "",
                "url": f"/acteurs/{aid}",
            },
        })

    for ini in initiatives:
        d = dict(ini)
        iid = d["id"]
        lieux = db.lieux.get_entity_lieux(conn, "initiative", iid)
        initiative_lieux[iid] = [dict(l) for l in lieux]

        pays_principal = ""
        for l in initiative_lieux[iid]:
            if l["lieu_type"] == "pays":
                pays_set.add((l["lieu_nom"], l["lieu_id"]))
                if not pays_principal:
                    pays_principal = l["lieu_nom"]
            elif l.get("parent_id"):
                parent = db.lieux.get_lieu(conn, l["parent_id"])
                if parent and parent["type"] == "pays":
                    pays_set.add((parent["nom"], parent["id"]))
                    if not pays_principal:
                        pays_principal = parent["nom"]

        data = d.get("data") or {}
        nodes.append({
            "key": f"i:{iid}",
            "type": "initiative",
            "label": d["nom"],
            "attributes": {
                "entity_type": "initiative",
                "pays": pays_principal,
                "statut": d.get("statut") or "inconnu",
                "description": data.get("description") or d.get("description") or "",
                "acteur_nom": d.get("acteur_nom") or "",
                "url": f"/initiatives/{iid}",
            },
        })

    # ── Nœuds pays (tirés du référentiel lieu) ──
    lieu_ids_in_graph = set()
    for pays_nom, lieu_id in sorted(pays_set):
        nodes.append({
            "key": f"p:{lieu_id}",
            "type": "pays",
            "label": pays_nom,
            "attributes": {
                "entity_type": "pays",
                "lieu_id": lieu_id,
                "url": f"/lieux/{lieu_id}",
            },
        })
        lieu_ids_in_graph.add(lieu_id)

    # ── Nœuds hiérarchiques : remonter vers sous-régions et continents ──
    parents_to_add = {}  # lieu_id → dict(row)
    for _, lieu_id in pays_set:
        parent_row = db.lieux.get_lieu(conn, lieu_id)
        if parent_row and parent_row["parent_id"]:
            pid = parent_row["parent_id"]
            if pid not in lieu_ids_in_graph and pid not in parents_to_add:
                pr = db.lieux.get_lieu(conn, pid)
                if pr:
                    parents_to_add[pid] = dict(pr)
                    # Remonter encore (sous_region → continent)
                    if pr["parent_id"] and pr["parent_id"] not in lieu_ids_in_graph and pr["parent_id"] not in parents_to_add:
                        gpr = db.lieux.get_lieu(conn, pr["parent_id"])
                        if gpr:
                            parents_to_add[gpr["id"]] = dict(gpr)

    for lid, lr in parents_to_add.items():
        lieu_type = lr["type"]
        nodes.append({
            "key": f"l:{lid}",
            "type": lieu_type,
            "label": lr["nom"],
            "attributes": {
                "entity_type": lieu_type,
                "lieu_id": lid,
                "url": f"/lieux/{lid}",
            },
        })
        lieu_ids_in_graph.add(lid)

    # ── Arêtes hiérarchiques : pays → sous_region → continent ──
    for _, lieu_id in pays_set:
        row = db.lieux.get_lieu(conn, lieu_id)
        if row and row["parent_id"] and row["parent_id"] in lieu_ids_in_graph:
            edges.append({
                "key": f"lh:{lieu_id}:{row['parent_id']}",
                "source": f"p:{lieu_id}",
                "target": f"l:{row['parent_id']}",
                "attributes": {"type_lien": "hiérarchie", "label": "hiérarchie"},
            })
    for lid, lr in parents_to_add.items():
        if lr["parent_id"] and lr["parent_id"] in lieu_ids_in_graph:
            edges.append({
                "key": f"lh:{lid}:{lr['parent_id']}",
                "source": f"l:{lid}",
                "target": f"l:{lr['parent_id']}",
                "attributes": {"type_lien": "hiérarchie", "label": "hiérarchie"},
            })

    # ── Arêtes lieu_groupe ──
    for _, lieu_id in pays_set:
        groupes = db.lieux.get_lieu_groupes(conn, lieu_id)
        for g in groupes:
            gid = g["id"]
            # Ajouter le nœud groupe s'il n'existe pas
            if gid not in lieu_ids_in_graph:
                nodes.append({
                    "key": f"l:{gid}",
                    "type": "sous_region",
                    "label": g["nom"],
                    "attributes": {
                        "entity_type": "sous_region",
                        "lieu_id": gid,
                        "url": f"/lieux/{gid}",
                    },
                })
                lieu_ids_in_graph.add(gid)
                # Relier le groupe à son continent parent
                if g["parent_id"] and g["parent_id"] in lieu_ids_in_graph:
                    edges.append({
                        "key": f"lh:{gid}:{g['parent_id']}",
                        "source": f"l:{gid}",
                        "target": f"l:{g['parent_id']}",
                        "attributes": {"type_lien": "hiérarchie", "label": "hiérarchie"},
                    })
            edges.append({
                "key": f"lg:{lieu_id}:{gid}",
                "source": f"p:{lieu_id}",
                "target": f"l:{gid}",
                "attributes": {"type_lien": "groupe", "label": "groupe"},
            })

    # ── Arêtes : relations explicites ──
    for r in relations:
        d = dict(r)
        src_prefix = "a" if d["source_type"] == "acteur" else "i"
        tgt_prefix = "a" if d["target_type"] == "acteur" else "i"
        edges.append({
            "key": f"r:{d['id']}",
            "source": f"{src_prefix}:{d['source_id']}",
            "target": f"{tgt_prefix}:{d['target_id']}",
            "attributes": {
                "type_lien": d.get("type_lien") or "",
                "label": d.get("type_lien") or "",
                "note": d.get("note") or "",
            },
        })

    # ── Arêtes : acteur → pays (via implantation, siège prioritaire) ──
    for aid, lieux_list in acteur_lieux.items():
        seen_pays = set()
        for l in lieux_list:
            pays_id = None
            role_label = l.get("role", "intervention")
            if l["lieu_type"] == "pays":
                pays_id = l["lieu_id"]
            elif l.get("parent_id"):
                parent = db.lieux.get_lieu(conn, l["parent_id"])
                if parent and parent["type"] == "pays":
                    pays_id = parent["id"]
            if pays_id and pays_id not in seen_pays:
                seen_pays.add(pays_id)
                label = "siège" if role_label == "siege" else ("bureau" if role_label == "bureau" else "intervention")
                edges.append({
                    "key": f"ap:{aid}:{pays_id}",
                    "source": f"a:{aid}",
                    "target": f"p:{pays_id}",
                    "attributes": {
                        "type_lien": label,
                        "label": label,
                    },
                })

    # ── Arêtes : initiative → pays (via implantation) ──
    for iid, lieux_list in initiative_lieux.items():
        seen_pays = set()
        for l in lieux_list:
            pays_id = None
            if l["lieu_type"] == "pays":
                pays_id = l["lieu_id"]
            elif l.get("parent_id"):
                parent = db.lieux.get_lieu(conn, l["parent_id"])
                if parent and parent["type"] == "pays":
                    pays_id = parent["id"]
            if pays_id and pays_id not in seen_pays:
                seen_pays.add(pays_id)
                edges.append({
                    "key": f"ip:{iid}:{pays_id}",
                    "source": f"i:{iid}",
                    "target": f"p:{pays_id}",
                    "attributes": {
                        "type_lien": "localisation",
                        "label": "localisation",
                    },
                })

    return {
        "nodes": nodes,
        "edges": edges,
        "meta": {
            "acteurs": len(acteurs),
            "initiatives": len(initiatives),
            "relations": len(relations),
            "pays": len(pays_set),
            "lieux": len(lieu_ids_in_graph),
        },
    }


# ── Globe 3D API ─────────────────────────────────────────────
@router.get("/globe")
def api_globe(conn=Depends(get_conn)):
    """Retourne les données pour le globe 3D : points géolocalisés + arcs de relations.

    Requêtes SQL optimisées (pas de N+1) :
    - Points : acteurs/initiatives avec leurs coordonnées via implantation → lieu
    - Arcs : relations entre entités avec coordonnées source/target
    - Meta : types uniques pour les filtres
    """
    # ── 1. Points : entités géolocalisées ──
    # Acteurs avec leurs lieux (join direct)
    cur = conn.execute("""
        SELECT
            a.id, a.nom, a.type AS acteur_type, a.description, a.statut,
            a.site_web, a.source_url,
            imp.role,
            l.id AS lieu_id, l.nom AS lieu_nom, l.type AS lieu_type,
            l.latitude, l.longitude,
            l.parent_id,
            lp.nom AS parent_nom, lp.type AS parent_type,
            lp.latitude AS parent_lat, lp.longitude AS parent_lng
        FROM acteur a
        JOIN implantation imp ON imp.entity_type = 'acteur' AND imp.entity_id = a.id
        JOIN lieu l ON l.id = imp.lieu_id
        LEFT JOIN lieu lp ON lp.id = l.parent_id
        ORDER BY a.id, imp.role
    """)
    acteur_rows = cur.fetchall()

    # Initiatives avec leurs lieux
    cur = conn.execute("""
        SELECT
            i.id, i.nom, i.description, i.statut,
            i.acteur_id, i.source_url,
            COALESCE(act.nom, '') AS acteur_nom,
            imp.role,
            l.id AS lieu_id, l.nom AS lieu_nom, l.type AS lieu_type,
            l.latitude, l.longitude,
            l.parent_id,
            lp.nom AS parent_nom, lp.type AS parent_type,
            lp.latitude AS parent_lat, lp.longitude AS parent_lng
        FROM initiative i
        JOIN implantation imp ON imp.entity_type = 'initiative' AND imp.entity_id = i.id
        JOIN lieu l ON l.id = imp.lieu_id
        LEFT JOIN lieu lp ON lp.id = l.parent_id
        LEFT JOIN acteur act ON act.id = i.acteur_id
        ORDER BY i.id, imp.role
    """)
    initiative_rows = cur.fetchall()

    # ── 2. Construire les points ──
    points = []
    acteur_coords = {}    # aid → {lat, lng} (premier lieu trouvé, siège prioritaire)
    initiative_coords = {}

    # Helper : coordonnées avec fallback vers parent si ville/region sans coords
    def get_coords(row):
        if row["latitude"] is not None and row["longitude"] is not None:
            return row["latitude"], row["longitude"]
        if row["parent_lat"] is not None and row["parent_lng"] is not None:
            return row["parent_lat"], row["parent_lng"]
        return None, None

    # Acteurs — un point par implantation (lieu unique)
    seen_acteur_lieux = set()
    acteur_types = set()
    for r in acteur_rows:
        at = r["acteur_type"] or "inconnu"
        acteur_types.add(at)
        key = (r["id"], r["lieu_id"])
        if key in seen_acteur_lieux:
            continue
        seen_acteur_lieux.add(key)
        lat, lng = get_coords(r)
        if lat is None:
            continue
        aid = r["id"]
        # Stocker coords pour les arcs (siège > bureau > intervention)
        if aid not in acteur_coords or r["role"] == "siege":
            acteur_coords[aid] = {"lat": lat, "lng": lng}

        points.append({
            "id": f"a:{aid}",
            "entity_type": "acteur",
            "entity_id": aid,
            "name": r["nom"],
            "sub_type": at,
            "statut": r["statut"] or "inconnu",
            "description": (r["description"] or "")[:300],
            "site_web": r["site_web"] or "",
            "role": r["role"],
            "lieu_nom": r["lieu_nom"],
            "lieu_type": r["lieu_type"],
            "lat": lat,
            "lng": lng,
            "url": f"/acteurs/{aid}",
        })

    # Initiatives
    seen_init_lieux = set()
    for r in initiative_rows:
        key = (r["id"], r["lieu_id"])
        if key in seen_init_lieux:
            continue
        seen_init_lieux.add(key)
        lat, lng = get_coords(r)
        if lat is None:
            continue
        iid = r["id"]
        if iid not in initiative_coords or r["role"] == "siege":
            initiative_coords[iid] = {"lat": lat, "lng": lng}

        points.append({
            "id": f"i:{iid}",
            "entity_type": "initiative",
            "entity_id": iid,
            "name": r["nom"],
            "sub_type": "initiative",
            "statut": r["statut"] or "inconnu",
            "description": (r["description"] or "")[:300],
            "acteur_nom": r["acteur_nom"],
            "role": r["role"],
            "lieu_nom": r["lieu_nom"],
            "lieu_type": r["lieu_type"],
            "lat": lat,
            "lng": lng,
            "url": f"/initiatives/{iid}",
        })

    # ── 3. Arcs : relations avec coordonnées ──
    cur = conn.execute("""
        SELECT id, source_type, source_id, target_type, target_id,
               type_lien, role_source, role_target, note
        FROM relation
        ORDER BY id
    """)
    relation_rows = cur.fetchall()

    arcs = []
    relation_types = set()
    for r in relation_rows:
        relation_types.add(r["type_lien"])
        # Trouver les coordonnées source et target
        src_coords = (acteur_coords.get(r["source_id"]) if r["source_type"] == "acteur"
                      else initiative_coords.get(r["source_id"]))
        tgt_coords = (acteur_coords.get(r["target_id"]) if r["target_type"] == "acteur"
                      else initiative_coords.get(r["target_id"]))
        if not src_coords or not tgt_coords:
            continue
        # Skip self-loops (même coordonnées exactes)
        if src_coords["lat"] == tgt_coords["lat"] and src_coords["lng"] == tgt_coords["lng"]:
            continue
        arcs.append({
            "id": r["id"],
            "source_type": r["source_type"],
            "source_id": r["source_id"],
            "target_type": r["target_type"],
            "target_id": r["target_id"],
            "type_lien": r["type_lien"],
            "note": (r["note"] or "")[:200],
            "startLat": src_coords["lat"],
            "startLng": src_coords["lng"],
            "endLat": tgt_coords["lat"],
            "endLng": tgt_coords["lng"],
        })

    # ── 4. Pays list for filters ──
    cur = conn.execute("""
        SELECT DISTINCT l.nom
        FROM lieu l
        JOIN implantation imp ON imp.lieu_id = l.id
        WHERE l.type = 'pays'
        ORDER BY l.nom
    """)
    pays_with_entities = [r["nom"] for r in cur.fetchall()]

    # Also include parent pays for villes/regions
    cur = conn.execute("""
        SELECT DISTINCT lp.nom
        FROM lieu l
        JOIN implantation imp ON imp.lieu_id = l.id
        JOIN lieu lp ON lp.id = l.parent_id
        WHERE lp.type = 'pays'
        ORDER BY lp.nom
    """)
    for r in cur.fetchall():
        if r["nom"] not in pays_with_entities:
            pays_with_entities.append(r["nom"])
    pays_with_entities.sort()

    return {
        "points": points,
        "arcs": arcs,
        "meta": {
            "total_points": len(points),
            "total_arcs": len(arcs),
            "acteurs": len(acteur_coords),
            "initiatives": len(initiative_coords),
            "acteur_types": sorted(acteur_types),
            "relation_types": sorted(relation_types),
            "pays": pays_with_entities,
        },
    }
