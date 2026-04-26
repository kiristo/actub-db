"""
ActUp-DB — Scraping via Firecrawl API
Convertit les pages web en Markdown propre via l'API Firecrawl.

Avantages vs httpx + BeautifulSoup :
  - Gère le JavaScript (SPA, pages dynamiques)
  - Markdown propre et structuré (meilleur pour Claude)
  - Extraction du contenu principal automatique
  - Métadonnées riches (titre, description, liens)

Prérequis : pip install firecrawl-py
"""
import hashlib
import logging

from config import FIRECRAWL_API_KEY, FIRECRAWL_DEFAULTS

logger = logging.getLogger("actupdb.firecrawl")


def is_available():
    """Vérifie si l'API Firecrawl est configurée."""
    return bool(FIRECRAWL_API_KEY)


def _get_client():
    """Crée un client Firecrawl."""
    if not FIRECRAWL_API_KEY:
        raise ValueError("FIRECRAWL_API_KEY non configurée.")
    from firecrawl import FirecrawlApp
    return FirecrawlApp(api_key=FIRECRAWL_API_KEY)


class FirecrawlPage:
    """Résultat du scraping Firecrawl, compatible avec ScrapedPage."""

    def __init__(self, url, status_code, markdown, text, content_hash,
                 links=None, title=None, metadata=None):
        self.url = url
        self.status_code = status_code
        self.markdown = markdown          # Markdown brut Firecrawl
        self.text = text                  # Texte pour l'extracteur
        self.content_hash = content_hash
        self.links = links or []
        self.title = title
        self.metadata = metadata or {}
        self.content_length = len(markdown) if markdown else 0

    @property
    def success(self):
        return self.status_code and 200 <= self.status_code < 400 and self.markdown


def fetch_page_firecrawl(url, timeout=None):
    """Scrape une page via Firecrawl et retourne un FirecrawlPage.

    Args:
        url: URL à scraper
        timeout: timeout en ms (défaut: FIRECRAWL_DEFAULTS)

    Returns:
        FirecrawlPage avec le markdown, le texte nettoyé, et les métadonnées
    """
    try:
        client = _get_client()

        # Appel Firecrawl
        doc = client.scrape(url, formats=FIRECRAWL_DEFAULTS["formats"])

        # Extraire le contenu
        markdown = getattr(doc, "markdown", None) or ""

        # Métadonnées
        meta = {}
        if hasattr(doc, "metadata") and doc.metadata:
            if isinstance(doc.metadata, dict):
                meta = doc.metadata
            elif hasattr(doc.metadata, "__dict__"):
                meta = {k: v for k, v in doc.metadata.__dict__.items() if v is not None}

        title = meta.get("title") or meta.get("og_title") or None
        source_url = meta.get("source_url") or meta.get("sourceURL") or url

        # Limiter la taille du markdown (pour rester dans les limites du prompt Claude)
        if len(markdown) > 12000:
            markdown = markdown[:12000] + "\n\n[... contenu tronqué ...]"

        # Hash pour déduplication
        content_hash = hashlib.sha256(markdown.encode("utf-8")).hexdigest() if markdown else None

        # Extraire les liens depuis les métadonnées si disponibles
        from urllib.parse import urlparse
        source_domain = urlparse(url).netloc
        links = []
        if meta.get("links"):
            for link_url in meta["links"]:
                if isinstance(link_url, str):
                    link_domain = urlparse(link_url).netloc
                    links.append({
                        "url": link_url,
                        "anchor": "",
                        "same_domain": link_domain == source_domain,
                    })
        logger.info(f"  Links found: {len(links)} total, {sum(1 for l in links if l['same_domain'])} same-domain")

        logger.info(f"Firecrawl scraped {url}: {len(markdown)} chars, title='{title or 'N/A'}'")

        return FirecrawlPage(
            url=source_url,
            status_code=200,
            markdown=markdown,
            text=markdown,        # Pour l'extracteur, on passe le markdown directement
            content_hash=content_hash,
            links=links,
            title=title,
            metadata=meta,
        )

    except Exception as e:
        logger.error(f"Firecrawl error for {url}: {e}")
        return FirecrawlPage(
            url=url,
            status_code=0,
            markdown=None,
            text=None,
            content_hash=None,
            title=None,
        )
