# ActUp-DB — Documentation fonctionnelle et technique

> Base de connaissances intelligente sur les acteurs et initiatives de développement local dans les pays du Sud.

ActUp-DB est un pipeline autonome qui découvre, scrape, extrait et structure l'information à partir du web, en s'appuyant sur Claude (Anthropic) pour l'extraction structurée et Voyage AI pour les embeddings vectoriels.

---

## 1. Architecture applicative

```mermaid
graph TB
    subgraph CLI["CLI (__main__.py)"]
        CMD_SERVE[serve]
        CMD_RUN[run]
        CMD_INIT[init]
        CMD_SEED[seed]
        CMD_QUERY[query]
        CMD_REINDEX[reindex]
        CMD_STATUS[status]
        CMD_EVAL[eval]
    end

    subgraph Engine["Engine (pipeline)"]
        RUNNER[runner.py<br/>Orchestrateur]
        DISCOVERY[discovery.py<br/>DDG]
        EXA[exa_discovery.py<br/>Exa sémantique]
        SCRAPER[scraper.py<br/>httpx + BS4]
        FIRECRAWL[firecrawl_scraper.py<br/>Firecrawl API]
        DOMAIN_CRAWL[domain_crawler.py<br/>Crawl intra-domaine]
        EXTRACTOR[extractor.py<br/>Claude API]
        EMBEDDINGS[embeddings.py<br/>Voyage AI]
        EVALUATOR[evaluator.py<br/>Comparaison prompts]
    end

    subgraph Data["Données"]
        PG[(PostgreSQL<br/>+ pgvector)]
        PROMPT[prompts/extraction.md]
        SCHEMAS[schemas/*.json]
    end

    subgraph API["API Web (FastAPI)"]
        DASHBOARD[Dashboard]
        ROUTES[Routes CRUD]
        TEMPLATES[Templates Jinja2]
        GRAPH[Graphe D3.js]
        GLOBE[Globe 3D]
    end

    CMD_RUN --> RUNNER
    CMD_REINDEX --> EMBEDDINGS
    CMD_SERVE --> API

    RUNNER --> DISCOVERY
    RUNNER --> EXA
    RUNNER --> SCRAPER
    RUNNER --> FIRECRAWL
    RUNNER --> DOMAIN_CRAWL
    DOMAIN_CRAWL --> SCRAPER
    RUNNER --> EXTRACTOR
    RUNNER --> EMBEDDINGS

    EXTRACTOR --> PROMPT
    EXTRACTOR --> SCHEMAS
    EXTRACTOR -.->|Claude API| CLAUDE((Anthropic))

    DISCOVERY -.->|DuckDuckGo| DDG((DDG))
    EXA -.->|Exa API| EXAAPI((Exa))
    FIRECRAWL -.->|Firecrawl API| FCAPI((Firecrawl))
    EMBEDDINGS -.->|Voyage AI| VOYAGE((Voyage))

    RUNNER --> PG
    API --> PG
```

### Arborescence du projet

```
actupdb/
├── __main__.py              # Point d'entrée CLI
├── config.py                # Configuration centrale
├── clean_db.py              # Script de nettoyage des tables
├── requirements.txt         # Dépendances Python
├── .env                     # Variables d'environnement (clés API)
├── CLAUDE.md                # Contexte projet pour assistants IA
│
├── engine/                  # Pipeline de traitement
│   ├── runner.py            # Orchestrateur (discovery → scrape → extract → store)
│   ├── discovery.py         # Recherche DuckDuckGo
│   ├── exa_discovery.py     # Recherche sémantique Exa
│   ├── scraper.py           # Scraping httpx + BeautifulSoup
│   ├── firecrawl_scraper.py # Scraping Firecrawl (Markdown)
│   ├── domain_crawler.py    # Crawl intra-domaine (consolide N pages internes)
│   ├── extractor.py         # Extraction structurée via Claude
│   ├── evaluator.py         # Comparaison de prompts A/B
│   └── embeddings.py        # Embeddings Voyage AI + chunking
│
├── db/                      # Couche base de données
│   ├── connection.py        # Connexions psycopg3 directes (sync)
│   ├── init_schema.sql      # Schéma complet PostgreSQL + pgvector
│   ├── seed_lieux.sql       # Référentiel géographique (continents, sous-régions, pays)
│   ├── models.py            # Modèles Pydantic
│   ├── acteurs.py           # CRUD acteurs + recherche sémantique
│   ├── initiatives.py       # CRUD initiatives + recherche sémantique
│   ├── relations.py         # CRUD relations polymorphiques
│   ├── sources.py           # Gestion des URLs sources + pagination serveur
│   ├── lieux.py             # CRUD lieux + implantations
│   ├── runs.py              # Gestion des scrape_run et scrape_page
│   └── stats.py             # Statistiques agrégées
│
├── api/                     # Interface web
│   ├── main.py              # App FastAPI + middleware session + helpers
│   ├── deps.py              # Dépendances (injection connexion BDD)
│   ├── routes/              # Endpoints par domaine
│   │   ├── dashboard.py     # Page d'accueil (compteurs, derniers runs)
│   │   ├── acteurs.py       # Liste + détail acteurs
│   │   ├── initiatives.py   # Liste + détail initiatives
│   │   ├── relations.py     # Liste des relations
│   │   ├── sources.py       # Grille sources (pagination serveur AJAX)
│   │   ├── candidates.py    # Validation en lot des URLs candidates
│   │   ├── queries.py       # Requêtes de recherche
│   │   ├── runs.py          # Historique + détail des runs
│   │   ├── review.py        # Review des extractions
│   │   ├── lieux.py         # Référentiel géographique
│   │   ├── graph.py         # Graphe de relations D3.js
│   │   ├── globe.py         # Globe 3D interactif (Globe.gl)
│   │   └── api_rest.py      # API REST JSON (/api/...)
│   └── templates/           # Templates Jinja2 (HTML dark theme)
│       ├── base.html        # Layout : sidebar + main + flash messages
│       ├── dashboard.html
│       ├── acteurs.html, acteur_detail.html
│       ├── initiatives.html, initiative_detail.html
│       ├── relations.html
│       ├── sources.html     # Grille AJAX avec pagination serveur
│       ├── candidates.html
│       ├── queries.html
│       ├── runs.html, run_detail.html
│       ├── review.html, review_detail.html
│       ├── lieux.html, lieu_detail.html
│       ├── graph.html       # Graphe D3.js force-directed
│       ├── globe.html       # Globe 3D WebGL (Globe.gl)
│       └── seeds.html
│
├── schemas/                 # Schémas JSON d'extraction
│   ├── acteur.schema.json
│   ├── initiative.schema.json
│   └── relation.schema.json
│
├── prompts/                 # Prompts externalisés
│   ├── extraction.md        # Prompt unifié (mode page + mode domaine)
│   └── old/                 # Anciennes versions archivées
│
└── docs/
    └── README.md            # Cette documentation
```

---

## 2. Modèle de données

### Référentiel géographique

ActUp-DB utilise un référentiel géographique hiérarchique stocké dans la table `lieu` :

```
continent → sous_region → pays → region → ville
```

Chaque lieu a un `parent_id` qui pointe vers son parent dans la hiérarchie. Les coordonnées GPS (latitude, longitude) permettent le positionnement sur le globe 3D. La table `lieu_groupe` gère les appartenances secondaires (ex: le Sénégal appartient aussi au groupe "Sahel").

La table `implantation` relie les acteurs et initiatives à leurs lieux avec un rôle (siège, bureau, zone d'intervention).

### Schéma des entités

```mermaid
erDiagram
    lieu {
        serial id PK
        text nom
        text type "continent | sous_region | pays | region | ville"
        int parent_id FK "hiérarchie récursive"
        text code_iso
        real latitude
        real longitude
    }

    acteur {
        serial id PK
        text nom
        text description
        text type "association | coopérative | réseau | fondation | institution | bailleur"
        text statut "actif | inactif | inconnu"
        text site_web
        jsonb data "tags, métadonnées variables"
        vector embedding "VECTOR(1024) Voyage-3"
        text source_url
    }

    initiative {
        serial id PK
        text nom
        text description
        int acteur_id FK
        text statut "actif | terminé | en_pause | inconnu"
        date date_debut
        date date_fin
        text beneficiaires
        text budget
        jsonb data
        vector embedding "VECTOR(1024) Voyage-3"
    }

    implantation {
        serial id PK
        text entity_type "acteur | initiative"
        int entity_id
        int lieu_id FK
        text role "siege | bureau | intervention"
        text precision
    }

    relation {
        serial id PK
        text source_type "acteur | initiative"
        int source_id
        text target_type "acteur | initiative"
        int target_id
        text type_lien
        text role_source
        text role_target
        int intensite "1 à 5"
        text note
    }

    source {
        serial id PK
        text url UK
        text domain
        bool is_seed
        text discovered_via
        text status "pending | queued | scraped | failed | excluded | candidate"
        int priority
    }

    search_query {
        serial id PK
        text query
        text category
        bool active
    }

    scrape_run {
        serial id PK
        text status "running | completed | stopped | failed"
        jsonb config
        jsonb stats
        int pages_scraped
        int tokens_used
    }

    scrape_page {
        serial id PK
        int run_id FK
        int source_id FK
        text url
        text raw_text
        text markdown_content
        jsonb extracted
        real confidence
        text status "pending | extracted | inserted | rejected | error"
    }

    chunk {
        serial id PK
        int scrape_page_id FK
        text content
        vector embedding "VECTOR(1024)"
    }

    lieu ||--o{ lieu : "parent_id"
    lieu ||--o{ implantation : "lieu_id"
    acteur ||--o{ initiative : "porte"
    acteur ||--o{ implantation : "entity_id"
    initiative ||--o{ implantation : "entity_id"
    acteur ||--o{ relation : "source ou cible"
    initiative ||--o{ relation : "source ou cible"
    source ||--o{ scrape_page : "scrape"
    scrape_run ||--o{ scrape_page : "contient"
    scrape_page ||--o{ chunk : "découpe en"
```

### Relations polymorphiques

La table `relation` utilise un modèle polymorphique (source_type/source_id + target_type/target_id) qui permet trois types de liens :

| Combinaison | Exemple |
|---|---|
| acteur ↔ acteur | FERT *finance* Afdi |
| acteur ↔ initiative | Coop de Cacao *porte* Projet TransFert |
| initiative ↔ initiative | Projet A *issu_de* Programme B |

Types de liens disponibles : `partenaire`, `financeur`, `porteur`, `membre_reseau`, `beneficiaire`, `issu_de`, `complementaire`, `similaire`, `tutelle`, `sous_traitant`.

---

## 3. Pipeline de traitement

```mermaid
flowchart LR
    subgraph Discovery
        Q[search_query] --> DDG[DDG Search]
        Q --> EXA[Exa Search]
        S[Seeds] --> CRAWL[Crawl liens]
        DDG --> URLS[Nouvelles URLs]
        EXA --> URLS
        CRAWL --> URLS
    end

    subgraph Scrape["Scrape (2 modes)"]
        URLS --> |seeds| PAGE_MODE[Mode page]
        URLS --> |discovered| DOM_MODE[Mode domaine]
        PAGE_MODE --> HTTPX[httpx + BS4]
        PAGE_MODE --> FC1[Firecrawl]
        DOM_MODE --> DOM_CRAWL[domain_crawler<br/>liens internes 1 niveau]
        HTTPX --> PAGE[scrape_page]
        FC1 --> PAGE
        DOM_CRAWL --> |pages consolidées| PAGE
        DOM_CRAWL --> |liens sortants| CAND[Candidates]
    end

    subgraph Extract
        PAGE --> |texte ou markdown| CLAUDE[Claude API]
        PROMPT[prompts/extraction.md] --> CLAUDE
        SCHEMA[schemas/*.json] --> CLAUDE
        CLAUDE --> JSON[JSON structuré]
    end

    subgraph Store
        JSON --> DEDUP{Dédup vectorielle}
        DEDUP --> |nouveau<br/>cosine < 0.70| INSERT[INSERT<br/>acteur / initiative]
        DEDUP --> |doublon<br/>cosine ≥ 0.85| SKIP[Skip]
        DEDUP --> |similaire<br/>0.70 — 0.85| REVIEW[Review]
        INSERT --> REL[INSERT relations]
        INSERT --> IMPL[INSERT implantations]
        CAND --> |status=candidate| SRC[(source)]
    end

    subgraph Embed
        PAGE --> CHUNK[Chunking<br/>500 tokens]
        CHUNK --> VOYAGE[Voyage AI]
        VOYAGE --> VEC[(pgvector<br/>chunks)]
        INSERT --> EMB_ENT[Embed entité]
        EMB_ENT --> VOYAGE
    end
```

### Déroulement d'un run complet

1. **Discovery** — Le runner parcourt les `search_query` actives et lance des recherches DDG et/ou Exa. Les URLs trouvées sont insérées dans `source` (status=pending). Les seeds existants sont aussi parcourus pour trouver de nouveaux liens.

2. **Scrape** — Deux modes selon l'origine de la source :
   - **Mode page** (seeds) — La page est scrapée individuellement via httpx+BS4 ou Firecrawl. Les liens sortants sont enregistrés comme candidates (status=`candidate`) pour validation manuelle.
   - **Mode domaine** (sources découvertes) — Les sources du même domaine sont groupées. Le `domain_crawler` explore les liens internes (1 niveau) en privilégiant les pages prioritaires (about, projets, équipe, partenaires) et en excluant les pages non pertinentes (CGU, login, admin, etc.). Le contenu de toutes les pages est consolidé en un texte unique avec un budget de tokens.

3. **Extract** — Le texte est envoyé à Claude avec `prompts/extraction.md`. En mode domaine, Claude produit une fiche unique par organisation en croisant les informations de toutes les pages, éliminant les doublons intra-domaine à la source.

4. **Store** — Pour chaque entité extraite, le runner vérifie si elle existe déjà (nom exact, puis partiel via fuzzy matching, puis similarité vectorielle cosinus). Au-dessus de 0.85 de similarité, c'est un doublon. Entre 0.70 et 0.85, l'entité est marquée pour review. En dessous, elle est insérée. Les relations sont résolues par nom puis insérées.

5. **Embed** — Le contenu de la page est découpé en chunks de ~500 tokens (avec chevauchement de 50 tokens) et chaque chunk reçoit un embedding Voyage AI stocké dans la table `chunk`. Les entités insérées reçoivent aussi leur propre embedding pour la recherche sémantique.

6. **Candidates** — Les liens sortants découverts lors du scraping sont enregistrés dans `source` avec `status='candidate'`. Ils apparaissent dans le dashboard (écran Candidates) pour validation manuelle en lot : approuver (passe en `pending` pour entrer dans le pipeline) ou rejeter (passe en `excluded`).

### Budgets et limites

Le runner respecte des limites configurables (voir `RUNNER_DEFAULTS` dans config.py) :

| Paramètre | Défaut | Description |
|---|---|---|
| `max_duration_minutes` | 60 | Durée max d'un run |
| `max_pages` | 50 | Nombre max de pages scrapées |
| `max_api_calls` | 40 | Appels Claude max |
| `max_tokens_budget` | 500 000 | Budget tokens Claude |
| `confidence_auto_insert` | 0.75 | Seuil d'insertion automatique |
| `confidence_review_min` | 0.30 | Seuil minimum de review |
| `delay_between_requests` | 2.0 s | Délai entre scrapes |
| `delay_between_api_calls` | 1.0 s | Délai entre appels Claude |

---

## 4. Installation et configuration

### Prérequis

- Python 3.10+
- PostgreSQL 14+ avec l'extension pgvector
- Clé API Anthropic (obligatoire pour l'extraction)

### Installation

```bash
# Cloner le projet
cd actupdb

# Installer les dépendances
pip install -r requirements.txt

# Configurer les variables d'environnement
cp .env.example .env
# Éditer .env avec vos clés API

# Initialiser la base de données
python -m actupdb init
```

### Variables d'environnement (.env)

| Variable | Obligatoire | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | Oui | Clé API Anthropic (Claude) pour l'extraction |
| `VOYAGE_API_KEY` | Non | Clé API Voyage AI pour les embeddings et la recherche sémantique |
| `EXA_API_KEY` | Non | Clé API Exa pour la discovery sémantique |
| `FIRECRAWL_API_KEY` | Non | Clé API Firecrawl pour le scraping en Markdown |
| `DATABASE_URL` | Non | URL PostgreSQL (défaut : `postgresql://actupdb:actupdb2024@localhost:5432/actupdb`) |
| `SECRET_KEY` | Non | Clé secrète pour les sessions FastAPI |

### Prompt d'extraction

Le prompt `prompts/extraction.md` définit la mission de Claude lors de l'extraction. Il est chargé dynamiquement par `extractor.py` et accepte les placeholders `{acteur_schema}`, `{initiative_schema}`, `{relation_schema}`, `{content_note}`, `{page_url}`, `{page_title}`, `{page_text}`. L'extractor convertit automatiquement chaque schéma JSON en description lisible. Pour modifier le périmètre d'extraction, éditer directement ce fichier sans toucher au code.

---

## 5. Commandes CLI

Toutes les commandes s'exécutent depuis le répertoire parent :

```bash
python -m actupdb <commande> [options]
```

### `init` — Initialiser la base

```bash
python -m actupdb init
```

Exécute `db/init_schema.sql` (tables, extensions pgvector, index HNSW, triggers) puis `db/seed_lieux.sql` (référentiel géographique). Idempotent : peut être relancé sans risque.

### `serve` — Lancer le dashboard

```bash
python -m actupdb serve [--port 8000] [--debug]
```

Lance FastAPI/Uvicorn. Le dashboard est accessible sur `http://localhost:8000`. Le flag `--debug` active le rechargement automatique.

### `seed` — Ajouter une URL source

```bash
python -m actupdb seed https://example.org [--notes "ONG agriculture"] [--depth 2]
```

Insère une URL manuelle dans la table `source` avec `is_seed=True`.

### `query` — Ajouter une requête de recherche

```bash
python -m actupdb query "coopératives agricoles Afrique de l'Ouest" [--category agriculture]
```

### `run` — Lancer le pipeline

```bash
python -m actupdb run [--mode full|scrape_only|discovery_only] [--engine auto|ddg|exa|both] [--scraper auto|httpx|firecrawl] [--max-pages N] [--max-api N] [--max-duration N]
```

Exemples :

```bash
# Run complet avec Exa + Firecrawl
python -m actupdb run --engine exa --scraper firecrawl

# Discovery seule
python -m actupdb run --mode discovery_only --engine both

# Scrape limité
python -m actupdb run --mode scrape_only --max-pages 10
```

### `reindex` — Générer les embeddings manquants

```bash
python -m actupdb reindex [--skip-pages] [--skip-acteurs] [--skip-initiatives]
```

Parcourt les pages, acteurs et initiatives sans embedding et génère les vecteurs Voyage AI.

### `eval` — Comparer des variantes de prompt

```bash
python -m actupdb eval --prompts extraction.md extraction_v2.md [--pages 42 55] [--max-pages 10] [--output report.json]
```

Rejoue l'extraction sur des pages déjà scrapées avec chaque variante de prompt et affiche un comparatif.

### `status` — Statistiques

```bash
python -m actupdb status
```

---

## 6. Dashboard web

Le dashboard FastAPI (port 8000) offre une interface complète pour consulter et piloter ActUp-DB.

### Pages principales

| Route | Description |
|---|---|
| `/` | Dashboard principal (compteurs, derniers runs, stats) |
| `/acteurs` | Liste des acteurs avec filtres type/pays et recherche sémantique |
| `/acteurs/{id}` | Détail acteur (description, tags, initiatives, relations, implantations) |
| `/initiatives` | Liste des initiatives avec filtres et recherche sémantique |
| `/initiatives/{id}` | Détail initiative |
| `/relations` | Liste des relations (filtres type_lien, type d'entités) |
| `/lieux` | Référentiel géographique hiérarchique |
| `/lieux/{id}` | Détail lieu (sous-lieux, entités implantées) |

### Pipeline et sources

| Route | Description |
|---|---|
| `/sources` | Grille des URLs sources avec pagination serveur, filtres par colonne, tri |
| `/candidates` | URLs candidates à valider (approuver/rejeter en lot) |
| `/seeds` | URLs seeds (entrées manuelles) |
| `/queries` | Requêtes de recherche (activer/désactiver/créer) |
| `/runs` | Historique des runs du pipeline |
| `/runs/{id}` | Détail d'un run (stats, pages traitées) |
| `/review` | Pages extraites à valider manuellement |

### Visualisations

| Route | Description |
|---|---|
| `/graph` | Graphe de relations interactif (D3.js force-directed). Nœuds : acteurs, initiatives, pays, sous-régions. Liens : relations + appartenances géo. |
| `/globe` | Globe 3D interactif (Globe.gl/WebGL). Points : acteurs (vert) et initiatives (orange) positionnés par leurs implantations GPS. Arcs : relations colorées par type. Fonctionnalités : filtres (type d'entité, d'acteur, de relation, pays), recherche, zoom adaptatif, panel info au clic, bascule mode Pays/Satellite, zoom au clic sur le globe. |

### Actions depuis le dashboard

- **Lancer un run** : depuis le dashboard (`/run/start`), avec choix du mode, moteur de discovery et scraper
- **Arrêter un run** : `/run/stop`
- **Valider des candidates** : sélection en lot sur `/candidates`, approuver ou rejeter
- **Recherche sémantique** : disponible sur les pages acteurs et initiatives (nécessite VOYAGE_API_KEY)

---

## 7. API REST

ActUp-DB expose une API REST JSON sous le préfixe `/api/`. La documentation interactive Swagger est accessible sur `/docs`.

### Acteurs

| Méthode | Endpoint | Description |
|---|---|---|
| GET | `/api/acteurs` | Liste (filtres : `search`, `type`, `pays`, `limit`) |
| GET | `/api/acteurs/{id}` | Détail + initiatives + relations |
| POST | `/api/acteurs` | Créer un acteur |
| PUT | `/api/acteurs/{id}` | Modifier un acteur |
| DELETE | `/api/acteurs/{id}` | Supprimer un acteur |

### Initiatives

| Méthode | Endpoint | Description |
|---|---|---|
| GET | `/api/initiatives` | Liste (filtres : `search`, `pays`, `statut`, `limit`) |
| GET | `/api/initiatives/{id}` | Détail + relations |
| POST | `/api/initiatives` | Créer une initiative |
| PUT | `/api/initiatives/{id}` | Modifier une initiative |
| DELETE | `/api/initiatives/{id}` | Supprimer une initiative |

### Relations

| Méthode | Endpoint | Description |
|---|---|---|
| GET | `/api/relations` | Liste (filtres : `type`, `entity`, `limit`) |
| POST | `/api/relations` | Créer une relation |
| DELETE | `/api/relations/{id}` | Supprimer une relation |

### Sources (pagination serveur)

| Méthode | Endpoint | Description |
|---|---|---|
| GET | `/api/sources` | Liste paginée (params : `page`, `page_size`, `sort`, `dir`, `search`, `f_id`, `f_url`, `f_domain`, `f_status`, etc.) |
| POST | `/api/sources` | Ajouter une URL seed |

### Autres endpoints

| Méthode | Endpoint | Description |
|---|---|---|
| GET | `/api/queries` | Liste des requêtes de recherche |
| POST | `/api/queries` | Ajouter une requête |
| GET | `/api/candidates` | Liste des candidates |
| POST | `/api/candidates/approve` | Approuver (body : `{"ids": [1,2,3]}`) |
| POST | `/api/candidates/reject` | Rejeter (body : `{"ids": [1,2,3]}`) |
| GET | `/api/runs` | Liste des runs |
| GET | `/api/runs/{id}` | Détail run |
| GET | `/api/stats` | Statistiques globales |
| GET | `/api/search?q=...` | Recherche sémantique cross-entités |
| GET | `/api/graph` | Données du graphe (nœuds + liens) |
| GET | `/api/globe` | Données du globe (points + arcs + meta) |
| GET | `/api/status` | Statut du runner en cours |

---

## 8. Stack technique

| Composant | Technologie |
|---|---|
| Langage | Python 3.10+ |
| BDD | PostgreSQL + pgvector |
| API Web | FastAPI + Uvicorn + Jinja2 |
| Extraction IA | Claude (Anthropic) — modèle configurable dans config.py |
| Embeddings | Voyage AI (voyage-3, 1024 dimensions) |
| Discovery | DuckDuckGo (ddgs) + Exa API |
| Scraping | httpx + BeautifulSoup / Firecrawl |
| Index vectoriel | HNSW (cosine) via pgvector |
| Graphe | D3.js (force-directed) |
| Globe 3D | Globe.gl (WebGL / Three.js) |
| Fuzzy matching | thefuzz + python-Levenshtein |

### Dépendances principales

```
fastapi, uvicorn, jinja2, python-multipart
psycopg[binary], psycopg-pool, pgvector
anthropic
httpx, beautifulsoup4
ddgs
python-dotenv, thefuzz, python-Levenshtein
```

Optionnelles : `exa-py`, `firecrawl-py`, `voyageai`
