"""
ActUp-DB — Configuration centrale
"""
import os
from pathlib import Path

# Charger le .env automatiquement
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass

# ── Chemins ──────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent
SCHEMAS_DIR = BASE_DIR / "schemas"

# ── Base de données ──────────────────────────────────────
DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://actupdb:actupdb2024@localhost:5432/actupdb",
)

# ── API Keys ─────────────────────────────────────────────
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
EXA_API_KEY = os.environ.get("EXA_API_KEY", "")
FIRECRAWL_API_KEY = os.environ.get("FIRECRAWL_API_KEY", "")
VOYAGE_API_KEY = os.environ.get("VOYAGE_API_KEY", "")

# ── Claude API ───────────────────────────────────────────
CLAUDE_MODEL = "claude-sonnet-4-20250514"
CLAUDE_MAX_TOKENS = 4096

# ── FastAPI ──────────────────────────────────────────────
SECRET_KEY = os.environ.get("SECRET_KEY", "actupdb-dev-key-change-me")
FASTAPI_HOST = "0.0.0.0"
FASTAPI_PORT = 8000

# ── Limites du Runner autonome ───────────────────────────
RUNNER_DEFAULTS = {
    "max_duration_minutes": 60,
    "max_pages": 50,
    "max_api_calls": 40,
    "max_tokens_budget": 500_000,
    "confidence_auto_insert": 0.75,
    "confidence_review_min": 0.3,
    "delay_between_requests": 2.0,
    "delay_between_api_calls": 1.0,
}

# ── Discovery ────────────────────────────────────────────
DISCOVERY_DEFAULTS = {
    "max_results_per_query": 10,
    "excluded_domains": [
        "facebook.com", "twitter.com", "x.com", "instagram.com",
        "youtube.com", "linkedin.com", "wikipedia.org", "amazon.com",
        "tiktok.com", "reddit.com",
    ],
}

# ── Exa (Discovery sémantique) ──────────────────────────
EXA_DEFAULTS = {
    "max_results_per_query": 10,
    "type": "auto",                    # "neural" | "keyword" | "auto"
    "start_published_date": None,      # ex: "2023-01-01" pour filtrer les résultats récents
    "include_domains": None,           # None = pas de filtre, ou ["example.org", ...]
    "excluded_domains": [
        "facebook.com", "twitter.com", "x.com", "instagram.com",
        "youtube.com", "linkedin.com", "wikipedia.org", "amazon.com",
        "tiktok.com", "reddit.com",
    ],
}

# ── Firecrawl (Scraping avancé) ─────────────────────────
FIRECRAWL_DEFAULTS = {
    "formats": ["markdown"],
    "only_main_content": True,
    "timeout": 30000,               # ms
}

# ── Crawl intra-domaine ─────────────────────────────────
DOMAIN_CRAWL_DEFAULTS = {
    "max_internal_pages": 8,            # max pages internes à scraper par domaine
    "max_outgoing_candidates": 10,      # max liens sortants à proposer comme candidates
    "max_content_tokens": 20_000,       # budget tokens max pour le contenu concaténé
    "priority_paths": [                 # chemins internes à prioriser (regex)
        r"/a-propos", r"/about",
        r"/qui-sommes", r"/who-we-are",
        r"/nos-projets", r"/projects", r"/programmes",
        r"/partenaires", r"/partners",
        r"/nos-actions", r"/activities",
        r"/nos-membres", r"/members",
        r"/notre-mission", r"/mission",
        r"/histoire", r"/history",
    ],
    "exclude_path_patterns": [          # chemins internes à exclure (regex)
        r"/login", r"/signin", r"/signup", r"/register",
        r"/cgu", r"/cgv", r"/terms", r"/conditions",
        r"/mentions-legales", r"/legal",
        r"/confidentialit", r"/privacy", r"/cookie",
        r"/politique-de-confidentialite",
        r"/contact$", r"/contactez",
        r"/panier", r"/cart", r"/checkout",
        r"/wp-admin", r"/admin",
        r"/feed", r"/rss", r"/sitemap",
        r"/tag/", r"/category/", r"/page/\d",
        r"/wp-content/", r"/wp-includes/",
        r"\.(pdf|jpg|jpeg|png|gif|svg|zip|doc|xls|ppt)$",
        r"/recherche", r"/search",
        r"/emploi", r"/careers", r"/jobs",
        r"/faire-un-don", r"/donate", r"/donation",
        r"/newsletter", r"/subscribe",
    ],
}

# ── Embeddings (Voyage AI) ──────────────────────────────
EMBEDDING_DEFAULTS = {
    "model": "voyage-3",
    "dimension": 1024,
    "chunk_size_tokens": 500,
    "chunk_overlap_tokens": 50,
    "batch_size": 128,              # max textes par appel Voyage
    "dedup_threshold_exact": 0.85,  # cosine sim ≥ 0.85 → doublon auto
    "dedup_threshold_review": 0.70, # cosine sim ≥ 0.70 → review
}
