"""
ActUp-DB — Moteur de découverte
Recherche automatique de nouvelles sources via DuckDuckGo.
Crawl de liens depuis les pages seeds.
"""
import json
import logging
from urllib.parse import urlparse

try:
    from ddgs import DDGS
except ImportError:
    from duckduckgo_search import DDGS

from config import DISCOVERY_DEFAULTS

logger = logging.getLogger("actupdb.discovery")


def search_web(query, num_results=10):
    """Recherche via DuckDuckGo (gratuit, sans clé API).

    Returns:
        list[dict]: [{"url": ..., "title": ..., "snippet": ...}]
    """
    results = []
    try:
        with DDGS() as ddgs:
            raw = ddgs.text(query, max_results=num_results)
            for item in raw:
                url = item.get("href", "")
                domain = urlparse(url).netloc
                if not any(
                    excl in domain
                    for excl in DISCOVERY_DEFAULTS["excluded_domains"]
                ):
                    results.append({
                        "url": url,
                        "title": item.get("title", ""),
                        "snippet": item.get("body", ""),
                    })
    except Exception as e:
        logger.error(f"DuckDuckGo search error for '{query}': {e}")

    logger.info(f"Search '{query}': {len(results)} results")
    return results


def generate_seed_queries(conn):
    """Génère des requêtes de recherche à partir des tags existants dans la BDD.

    Combine tags_thematique × tags_pays pour créer des requêtes pertinentes.
    Note: en v2 le champ data est JSONB natif, pas besoin de json.loads().
    """
    queries = set()

    # Extraire les tags des acteurs existants
    rows = conn.execute("SELECT data FROM acteur WHERE data IS NOT NULL").fetchall()
    all_themes = set()
    all_pays = set()

    for row in rows:
        data = row["data"]  # JSONB → dict natif en psycopg
        if isinstance(data, str):
            try:
                data = json.loads(data)
            except (json.JSONDecodeError, TypeError):
                continue
        if not isinstance(data, dict):
            continue
        all_themes.update(data.get("tags_thematique", []))
        all_pays.update(data.get("tags_pays", []))

    # Ajouter les pays des acteurs eux-mêmes
    pays_rows = conn.execute("SELECT DISTINCT pays FROM acteur WHERE pays IS NOT NULL").fetchall()
    all_pays.update(row["pays"] for row in pays_rows)

    # Générer les combinaisons
    base_terms = ["association", "ONG", "coopérative", "initiative", "projet"]
    for theme in all_themes:
        for term in base_terms[:2]:
            queries.add(f"{term} {theme}")
        for pays in list(all_pays)[:5]:
            queries.add(f"{theme} {pays}")

    return list(queries)


def filter_relevant_links(links, excluded_domains=None):
    """Filtre les liens découverts pour ne garder que les potentiellement pertinents."""
    excluded = set(excluded_domains or DISCOVERY_DEFAULTS["excluded_domains"])
    relevant = []

    relevance_keywords = [
        "association", "ong", "ngo", "cooperative", "coopérative",
        "initiative", "projet", "project", "community", "communautaire",
        "development", "développement", "agriculture", "eau", "water",
        "education", "santé", "health", "women", "femmes", "youth", "jeunes",
        "about", "qui-sommes-nous", "mission", "partenaire", "partner",
        "programme", "program", "action",
    ]

    for link in links:
        domain = urlparse(link["url"]).netloc
        if any(excl in domain for excl in excluded):
            continue

        text_to_check = (link.get("anchor", "") + " " + link["url"]).lower()
        score = sum(1 for kw in relevance_keywords if kw in text_to_check)

        if score > 0 or link.get("same_domain"):
            link["relevance_score"] = min(score / 3, 1.0)
            relevant.append(link)

    relevant.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)
    return relevant
