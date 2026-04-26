"""
ActUp-DB — Crawl intra-domaine intelligent
Collecte les pages internes d'un domaine (1 niveau), filtre les pages
non pertinentes, et prépare un contenu consolidé pour extraction groupée.
Collecte aussi les liens sortants comme seeds candidates.
"""
import re
import logging
import time
from urllib.parse import urlparse, urljoin

from config import DOMAIN_CRAWL_DEFAULTS, DISCOVERY_DEFAULTS

logger = logging.getLogger("actupdb.domain_crawler")


# ── Filtrage des URLs ───────────────────────────────────────

def _compile_patterns():
    """Compile les regex de la config une seule fois."""
    exclude = [re.compile(p, re.IGNORECASE) for p in DOMAIN_CRAWL_DEFAULTS["exclude_path_patterns"]]
    priority = [re.compile(p, re.IGNORECASE) for p in DOMAIN_CRAWL_DEFAULTS["priority_paths"]]
    return exclude, priority


_EXCLUDE_PATTERNS, _PRIORITY_PATTERNS = _compile_patterns()


def is_excluded_path(url):
    """Vérifie si une URL correspond à un pattern d'exclusion."""
    path = urlparse(url).path.lower()
    return any(pat.search(path) for pat in _EXCLUDE_PATTERNS)


def is_priority_path(url):
    """Vérifie si une URL correspond à un chemin prioritaire."""
    path = urlparse(url).path.lower()
    return any(pat.search(path) for pat in _PRIORITY_PATTERNS)


def is_excluded_domain(domain):
    """Vérifie si un domaine est dans la liste d'exclusion."""
    excluded = DISCOVERY_DEFAULTS["excluded_domains"]
    return any(excl in domain for excl in excluded)


def get_domain(url):
    """Extrait le domaine d'une URL."""
    return urlparse(url).netloc


# ── Collecte des liens ──────────────────────────────────────

def classify_links(links, source_domain):
    """Trie les liens d'une page en internes et sortants.

    Args:
        links: liste de dicts {"url": ..., "anchor": ..., "same_domain": ...}
        source_domain: domaine de la page source

    Returns:
        (internal_links, outgoing_links) — deux listes filtrées et déduplicées
    """
    internal = []
    outgoing = []
    seen_urls = set()

    for link in links:
        url = link.get("url", "")
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)

        link_domain = get_domain(url)

        # Lien interne (même domaine)
        if link_domain == source_domain or link.get("same_domain"):
            if not is_excluded_path(url):
                internal.append(link)
        else:
            # Lien sortant (domaine différent, hors exclus)
            if not is_excluded_domain(link_domain):
                outgoing.append(link)

    return internal, outgoing


def prioritize_internal_links(links, max_pages=None):
    """Trie les liens internes par pertinence : prioritaires d'abord.

    Args:
        links: liens internes filtrés
        max_pages: nombre max à retourner

    Returns:
        liste triée, plafonnée à max_pages
    """
    max_pages = max_pages or DOMAIN_CRAWL_DEFAULTS["max_internal_pages"]

    priority = []
    normal = []

    for link in links:
        if is_priority_path(link["url"]):
            priority.append(link)
        else:
            normal.append(link)

    # Prioritaires d'abord, puis les autres
    result = priority + normal
    return result[:max_pages]


def filter_outgoing_candidates(links, max_candidates=None):
    """Filtre les liens sortants pour ne garder que les candidates pertinentes.

    Heuristique : favorise les liens avec des ancres significatives
    (noms d'organisations, partenaires) et ignore les liens génériques.

    Args:
        links: liens sortants bruts
        max_candidates: nombre max de candidates

    Returns:
        liste de candidates
    """
    max_candidates = max_candidates or DOMAIN_CRAWL_DEFAULTS["max_outgoing_candidates"]

    # Mots-clés qui signalent un lien pertinent
    relevance_keywords = [
        "partenaire", "partner", "membre", "member",
        "association", "ong", "ngo", "coopérative", "cooperative",
        "fondation", "foundation", "réseau", "network",
        "organisation", "organization", "collectif",
        "projet", "project", "programme", "program",
        "initiative", "action", "développement", "development",
    ]

    scored = []
    for link in links:
        text = (link.get("anchor", "") + " " + link["url"]).lower()
        score = sum(1 for kw in relevance_keywords if kw in text)

        # Ignorer les liens sans ancre et sans mot-clé
        if score == 0 and not link.get("anchor", "").strip():
            continue

        scored.append((score, link))

    # Trier par score décroissant
    scored.sort(key=lambda x: x[0], reverse=True)
    return [link for _, link in scored[:max_candidates]]


# ── Crawl d'un domaine ──────────────────────────────────────

def crawl_domain(entry_url, scraper_fn, delay=2.0):
    """Crawle un domaine à partir d'une URL d'entrée (1 niveau).

    1. Scrape la page d'entrée
    2. Collecte les liens internes (filtrés, priorisés)
    3. Scrape les pages internes (1 niveau, pas de récursion)
    4. Collecte les liens sortants comme candidates

    Args:
        entry_url: URL découverte par Exa/DDG
        scraper_fn: fonction de scrape (fetch_page ou fetch_page_firecrawl)
        delay: délai entre requêtes

    Returns:
        DomainResult avec les pages scrapées et les candidates
    """
    domain = get_domain(entry_url)
    logger.info(f"Domain crawl: {domain} (entry: {entry_url})")

    result = DomainResult(domain=domain, entry_url=entry_url)

    # 1. Scrape la page d'entrée
    entry_page = scraper_fn(entry_url)
    if not entry_page.success:
        logger.warning(f"  Entry page failed: HTTP {entry_page.status_code}")
        result.failed = True
        return result

    result.add_page(entry_url, entry_page)

    # 2. Classifier les liens
    all_internal, all_outgoing = classify_links(entry_page.links, domain)

    # 3. Prioriser et scraper les pages internes
    internal_to_scrape = prioritize_internal_links(all_internal)
    logger.info(f"  Found {len(all_internal)} internal links, scraping {len(internal_to_scrape)}")

    for link in internal_to_scrape:
        url = link["url"]
        if url == entry_url:
            continue  # Déjà scrapée

        time.sleep(delay)
        page = scraper_fn(url)
        if page.success:
            result.add_page(url, page)
            # Collecter les liens sortants de cette page aussi
            _, page_outgoing = classify_links(page.links, domain)
            all_outgoing.extend(page_outgoing)
        else:
            logger.debug(f"  Internal page failed: {url}")

    # 4. Filtrer les candidates sortantes (dédupliquées)
    seen = set()
    unique_outgoing = []
    for link in all_outgoing:
        if link["url"] not in seen:
            seen.add(link["url"])
            unique_outgoing.append(link)

    result.candidates = filter_outgoing_candidates(unique_outgoing)
    logger.info(f"  Domain crawl done: {len(result.pages)} pages, {len(result.candidates)} candidates")

    return result


class DomainResult:
    """Résultat du crawl d'un domaine."""

    def __init__(self, domain, entry_url):
        self.domain = domain
        self.entry_url = entry_url
        self.pages = []          # list of (url, page_object)
        self.candidates = []     # list of outgoing link dicts
        self.failed = False

    def add_page(self, url, page):
        self.pages.append((url, page))

    def get_consolidated_content(self, max_tokens=None):
        """Concatène le contenu de toutes les pages scrapées.

        Retourne un texte structuré avec séparateurs entre pages,
        prêt pour l'extraction groupée.

        Args:
            max_tokens: budget max en tokens (~4 chars/token)

        Returns:
            tuple: (consolidated_text, is_markdown, page_count)
        """
        max_tokens = max_tokens or DOMAIN_CRAWL_DEFAULTS["max_content_tokens"]
        max_chars = max_tokens * 4  # approximation 1 token ≈ 4 chars

        sections = []
        total_chars = 0
        is_markdown = False

        for url, page in self.pages:
            # Préférer le markdown si disponible
            content = None
            if hasattr(page, "markdown") and page.markdown:
                content = page.markdown
                is_markdown = True
            elif page.text:
                content = page.text

            if not content or len(content) < 50:
                continue

            # Header de section
            title = getattr(page, "title", None) or url
            header = f"\n{'='*60}\nPAGE : {url}\nTITRE : {title}\n{'='*60}\n\n"

            # Vérifier le budget
            section_chars = len(header) + len(content)
            if total_chars + section_chars > max_chars:
                # Tronquer cette section pour rentrer dans le budget
                remaining = max_chars - total_chars - len(header) - 50
                if remaining > 500:
                    content = content[:remaining] + "\n\n[... contenu tronqué ...]"
                    sections.append(header + content)
                break

            sections.append(header + content)
            total_chars += section_chars

        consolidated = "\n".join(sections)
        return consolidated, is_markdown, len(sections)
