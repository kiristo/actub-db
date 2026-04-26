# ActUp-DB — Contexte projet

Base de connaissances intelligente sur les acteurs et initiatives de développement local (pays du Sud). Pipeline autonome : discovery → scrape → extraction IA → stockage structuré.

Auteur : Christophe Tavan (ch.tavan@gmail.com). Projet personnel, développeur solo.

## Stack technique

- **Python 3.10+**, pas de framework web lourd
- **FastAPI** sync + **Jinja2** templates (dark theme). Pas de frontend JS séparé.
- **PostgreSQL** + **pgvector** (extension VECTOR, index HNSW cosine)
- **psycopg 3** sync (pas d'async, pas de pool — `get_db()` ouvre une connexion directe). Raison : `psycopg_pool` utilise des threads async incompatibles avec Windows ProactorEventLoop.
- **Pas d'ORM** — SQL brut partout, `dict_row` pour les résultats
- **Claude** (Anthropic) pour l'extraction structurée, **Voyage AI** pour les embeddings (1024 dim)
- Scraping : httpx+BS4 ou Firecrawl. Discovery : DuckDuckGo ou Exa.

## Arborescence

```
actupdb/
├── __main__.py         # CLI : serve, init, run, seed, query, reindex, eval, status
├── config.py           # Toute la config centralisée + .env
├── api/
│   ├── main.py         # App FastAPI, flash messages, render() helper
│   ├── deps.py         # get_conn() — dependency injection
│   ├── routes/         # Un fichier par page (dashboard, acteurs, sources, globe, graph, lieux…)
│   └── templates/      # Jinja2 HTML, toutes étendent base.html
├── db/
│   ├── connection.py   # get_db() context manager, init_db()
│   ├── init_schema.sql # Schéma complet (CREATE IF NOT EXISTS)
│   ├── seed_lieux.sql  # Référentiel géo (continents, sous-régions, pays)
│   ├── acteurs.py, initiatives.py, relations.py, sources.py, runs.py, stats.py, lieux.py
│   └── models.py       # Pydantic models (peu utilisés)
├── engine/
│   ├── runner.py       # Orchestrateur principal du pipeline
│   ├── discovery.py    # DDG search
│   ├── exa_discovery.py
│   ├── scraper.py      # httpx + BeautifulSoup
│   ├── firecrawl_scraper.py
│   ├── domain_crawler.py  # Crawl intra-domaine (consolide N pages → 1 extraction)
│   ├── extractor.py    # Appel Claude + parsing JSON
│   ├── embeddings.py   # Voyage AI
│   └── evaluator.py    # Comparaison A/B de prompts
├── prompts/extraction.md  # Prompt unifié (mode page + mode domaine)
└── schemas/            # JSON Schema pour acteur, initiative, relation
```

## Modèle de données (tables principales)

- **lieu** : hiérarchie continent → sous_region → pays → region → ville (parent_id récursif). Coordonnées lat/lng.
- **lieu_groupe** : appartenances secondaires (ex: Sénégal → Sahel)
- **acteur** : organisation (association, fondation, réseau, bailleur, institution…). Embedding VECTOR(1024).
- **initiative** : projet/programme, lié à un acteur (acteur_id FK). Embedding VECTOR(1024).
- **implantation** : jonction polymorphe entity_type/entity_id ↔ lieu_id. Rôles : siege, bureau, intervention.
- **relation** : lien polymorphe source_type/source_id ↔ target_type/target_id. Types : partenaire, financeur, porteur, membre_reseau, beneficiaire, issu_de, complementaire, similaire, tutelle, sous_traitant.
- **source** : URL avec status (pending, queued, scraped, failed, excluded, candidate). `is_seed` pour les entrées manuelles.
- **search_query** : requêtes de recherche pour la discovery.
- **scrape_run** / **scrape_page** : traçabilité du pipeline.
- **chunk** : découpage des pages en morceaux ~500 tokens avec embedding pour recherche sémantique.

## Conventions et patterns critiques

### Transactions psycopg3
**PIÈGE MAJEUR** : `conn.rollback()` annule TOUTES les écritures non commitées, pas seulement la dernière. Utiliser `ON CONFLICT … DO NOTHING` au lieu de try/except avec rollback quand on veut ignorer les doublons sans perdre les insertions précédentes dans la même transaction.

### Pattern d'insertion avec déduplication
```python
cur = conn.execute(
    """INSERT INTO table (col) VALUES (%s)
       ON CONFLICT (col) DO NOTHING RETURNING id""",
    (value,),
)
row = cur.fetchone()  # None si doublon
```

### Routes FastAPI
Chaque route utilise le helper `render()` de `api/main.py` qui injecte automatiquement : request, flashes, active_page. Pattern :
```python
from api.main import render
router = APIRouter()
@router.get("/page")
def page_view(request: Request, conn=Depends(get_conn)):
    return render(request, "template.html", context={…}, active_page="page")
```

### Templates Jinja2
Toutes étendent `base.html` (sidebar 220px, dark theme CSS variables). Blocks : `title`, `main_class` (ajouter `full-width` pour enlever le max-width), `content`, `scripts`.

### Grilles avec pagination serveur (pattern Sources)
Pour les pages avec beaucoup de données :
1. Route HTML : ne charge que les compteurs/filtres, pas les données
2. Endpoint API JSON (`/api/sources`) : accepte page, page_size, sort, dir, search, filtres par colonne (f_xxx)
3. JS côté client : fetch AJAX, rendering HTML, debounce 300ms sur les filtres
4. SQL : whitelist de colonnes pour ORDER BY et WHERE (anti-injection), ILIKE pour le texte, LIMIT/OFFSET

### Globe 3D (globe.html)
Globe.gl (WebGL/Three.js). Données via `/api/globe` (points + arcs + meta). Panels (filtres, info, légende) en position absolute au-dessus du canvas. Points = acteurs (vert) + initiatives (orange) avec jitter pour les coordonnées dupliquées. Arcs = relations colorées par type. Zoom adaptatif : taille des points et épaisseur des arcs proportionnelles à l'altitude.

### Graphe (graph.html)
D3.js force-directed. Données via `/api/graph`. Nœuds = acteurs, initiatives, pays, sous-régions. Liens = relations + appartenances géographiques.

## Variables d'environnement (.env)

- `ANTHROPIC_API_KEY` (obligatoire) — extraction IA
- `VOYAGE_API_KEY` — embeddings
- `EXA_API_KEY` — discovery sémantique
- `FIRECRAWL_API_KEY` — scraping avancé
- `DATABASE_URL` — défaut: `postgresql://actupdb:actupdb2024@localhost:5432/actupdb`
- `SECRET_KEY` — session FastAPI

## Pipeline runner.py — flux simplifié

1. Discovery : search_query → DDG/Exa → nouvelles URLs (source status=pending)
2. Scrape : mode page (seeds) ou mode domaine (discovered, consolide N pages internes)
3. Extract : Claude API avec prompts/extraction.md → JSON structuré
4. Store : dédup vectorielle (cosine 0.85=doublon, 0.70=review) → INSERT acteur/initiative/relation/implantation
5. Embed : chunking 500 tokens → Voyage AI → pgvector
6. Candidates : liens sortants → source status=candidate (validation manuelle dans le dashboard)

## Points d'attention pour les modifications

- Le runner utilise une seule connexion par run avec des commits intermédiaires. Ne pas ajouter de `rollback()` entre des insertions et leur commit sans raison.
- Les coordonnées géographiques remontent via la chaîne implantation → lieu → parent lieu. Le endpoint `/api/globe` résout ça avec des JOINs récursifs.
- La recherche sémantique nécessite VOYAGE_API_KEY. Sans cette clé, les features vectorielles sont désactivées silencieusement.
- `config.py` charge `.env` via python-dotenv au import. Toute la config est centralisée là.
- Le schéma SQL est idempotent (CREATE IF NOT EXISTS partout). `python -m actupdb init` peut être relancé sans risque.
