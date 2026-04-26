"""
ActUp-DB — Découverte via Exa (recherche sémantique)
Recherche de sources web pertinentes via l'API Exa.
Avantages vs DuckDuckGo :
  - Recherche sémantique (par sens, pas juste par mots-clés)
  - Filtres par date, domaine, langue
  - Résultats plus ciblés pour des thématiques de niche
  - Highlights et contenu directement récupérables

Prérequis : pip install exa-py
"""
import logging
from urllib.parse import urlparse

from config import EXA_API_KEY, EXA_DEFAULTS

logger = logging.getLogger("actupdb.exa_discovery")


def is_available():
    """Vérifie si l'API Exa est configurée."""
    return bool(EXA_API_KEY)


def _get_client():
    """Crée un client Exa."""
    if not EXA_API_KEY:
        raise ValueError("EXA_API_KEY non configurée. Définir la variable d'environnement.")
    from exa_py import Exa
    return Exa(api_key=EXA_API_KEY)


def search_exa(query, num_results=None, start_date=None, include_domains=None):
    """Recherche sémantique via Exa.

    Args:
        query: Requête en langage naturel (ex: "coopératives agricoles femmes Sahel")
        num_results: Nombre de résultats (défaut: EXA_DEFAULTS)
        start_date: Date min de publication (ex: "2023-01-01")
        include_domains: Liste de domaines à inclure (None = tous)

    Returns:
        list[dict]: [{"url": ..., "title": ..., "snippet": ..., "score": ..., "published_date": ...}]
    """
    client = _get_client()
    num = num_results or EXA_DEFAULTS["max_results_per_query"]

    # Construire les paramètres d'exclusion
    exclude = EXA_DEFAULTS["excluded_domains"]

    # Appel Exa
    search_params = {
        "num_results": num,
        "type": EXA_DEFAULTS["type"],
        "exclude_domains": exclude,
    }

    # Filtres optionnels
    if start_date or EXA_DEFAULTS.get("start_published_date"):
        search_params["start_published_date"] = start_date or EXA_DEFAULTS["start_published_date"]

    if include_domains or EXA_DEFAULTS.get("include_domains"):
        search_params["include_domains"] = include_domains or EXA_DEFAULTS["include_domains"]

    try:
        response = client.search(query, **search_params)

        results = []
        for item in response.results:
            url = item.url
            domain = urlparse(url).netloc

            # Double vérification d'exclusion
            if any(excl in domain for excl in exclude):
                continue

            results.append({
                "url": url,
                "title": getattr(item, "title", "") or "",
                "snippet": getattr(item, "author", "") or "",  # Exa n'a pas de snippet classique
                "score": getattr(item, "score", 0) or 0,
                "published_date": getattr(item, "published_date", None),
                "source": "exa",
            })

        logger.info(f"Exa search '{query}': {len(results)} results")
        return results

    except Exception as e:
        logger.error(f"Exa search error for '{query}': {e}")
        return []


def search_exa_with_contents(query, num_results=None, start_date=None):
    """Recherche Exa avec récupération du contenu (highlights).

    Utile pour pré-filtrer la pertinence sans scraper les pages.

    Returns:
        list[dict]: résultats enrichis avec "highlights" (extraits pertinents)
    """
    client = _get_client()
    num = num_results or EXA_DEFAULTS["max_results_per_query"]
    exclude = EXA_DEFAULTS["excluded_domains"]

    search_params = {
        "num_results": num,
        "type": EXA_DEFAULTS["type"],
        "exclude_domains": exclude,
        "contents": {"highlights": True},
    }

    if start_date or EXA_DEFAULTS.get("start_published_date"):
        search_params["start_published_date"] = start_date or EXA_DEFAULTS["start_published_date"]

    try:
        response = client.search(query, **search_params)

        results = []
        for item in response.results:
            url = item.url
            domain = urlparse(url).netloc

            if any(excl in domain for excl in exclude):
                continue

            highlights = []
            if hasattr(item, "highlights") and item.highlights:
                highlights = item.highlights

            results.append({
                "url": url,
                "title": getattr(item, "title", "") or "",
                "snippet": " ".join(highlights[:2]) if highlights else "",
                "highlights": highlights,
                "score": getattr(item, "score", 0) or 0,
                "published_date": getattr(item, "published_date", None),
                "source": "exa",
            })

        logger.info(f"Exa search+contents '{query}': {len(results)} results")
        return results

    except Exception as e:
        logger.error(f"Exa search+contents error for '{query}': {e}")
        return []


def find_similar_sources(url, num_results=10):
    """Trouve des pages similaires à une URL donnée.

    Très utile pour découvrir des organisations/initiatives similaires
    à partir d'une seed connue.

    Args:
        url: URL de référence
        num_results: Nombre de résultats souhaités

    Returns:
        list[dict]: sources similaires
    """
    client = _get_client()
    exclude = EXA_DEFAULTS["excluded_domains"]

    try:
        response = client.find_similar(
            url,
            num_results=num_results,
            exclude_domains=exclude,
        )

        results = []
        for item in response.results:
            result_url = item.url
            domain = urlparse(result_url).netloc

            if any(excl in domain for excl in exclude):
                continue

            results.append({
                "url": result_url,
                "title": getattr(item, "title", "") or "",
                "snippet": "",
                "score": getattr(item, "score", 0) or 0,
                "source": "exa:similar",
            })

        logger.info(f"Exa find_similar '{url}': {len(results)} results")
        return results

    except Exception as e:
        logger.error(f"Exa find_similar error for '{url}': {e}")
        return []
