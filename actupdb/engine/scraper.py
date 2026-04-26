"""
ActUp-DB — Moteur de scraping web
Récupère le contenu des pages et le nettoie pour extraction.
"""
import hashlib
import logging
from urllib.parse import urlparse, urljoin

import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger("actupdb.scraper")


class ScrapedPage:
    """Résultat du scraping d'une page."""

    def __init__(self, url, status_code, text, content_hash, links=None, title=None):
        self.url = url
        self.status_code = status_code
        self.text = text
        self.content_hash = content_hash
        self.links = links or []
        self.title = title
        self.content_length = len(text) if text else 0

    @property
    def success(self):
        return self.status_code and 200 <= self.status_code < 400 and self.text


HEADERS = {
    "User-Agent": "ActUp-DB/2.0 (research bot; +https://github.com/actupdb)",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "fr,en;q=0.5",
}


def fetch_page(url, timeout=30):
    """Fetch une page via httpx et retourne un ScrapedPage."""
    try:
        with httpx.Client(
            headers=HEADERS,
            follow_redirects=True,
            timeout=timeout,
            verify=False,
        ) as client:
            response = client.get(url)
            html = response.text
            cleaned = clean_html(html, url)
            content_hash = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
            links = extract_links(html, url)
            title = extract_title(html)

            return ScrapedPage(
                url=str(response.url),
                status_code=response.status_code,
                text=cleaned,
                content_hash=content_hash,
                links=links,
                title=title,
            )
    except httpx.HTTPStatusError as e:
        logger.warning(f"HTTP error {e.response.status_code} fetching {url}")
        return ScrapedPage(url=url, status_code=e.response.status_code, text=None, content_hash=None)
    except httpx.TimeoutException:
        logger.warning(f"Timeout fetching {url}")
        return ScrapedPage(url=url, status_code=408, text=None, content_hash=None)
    except Exception as e:
        logger.error(f"Error fetching {url}: {e}")
        return ScrapedPage(url=url, status_code=0, text=None, content_hash=None)


def clean_html(html, url=None):
    """Extrait le texte principal d'une page HTML, supprime nav/footer/ads."""
    soup = BeautifulSoup(html, "html.parser")

    for tag in soup.find_all(
        ["script", "style", "nav", "footer", "header", "aside", "iframe",
         "noscript", "svg", "form", "button"]
    ):
        tag.decompose()

    for selector in [
        "[class*='cookie']", "[class*='banner']", "[class*='popup']",
        "[class*='modal']", "[class*='ad-']", "[class*='advert']",
        "[id*='cookie']", "[id*='banner']", "[id*='popup']",
    ]:
        for el in soup.select(selector):
            el.decompose()

    main_content = (
        soup.find("main")
        or soup.find("article")
        or soup.find("[role='main']")
        or soup.find("div", class_=lambda c: c and ("content" in c.lower() or "article" in c.lower()))
    )

    target = main_content if main_content else soup.body if soup.body else soup
    text = target.get_text(separator="\n", strip=True)

    lines = [line.strip() for line in text.split("\n") if line.strip()]
    cleaned = "\n".join(lines)

    if len(cleaned) > 8000:
        cleaned = cleaned[:8000] + "\n\n[... contenu tronqué ...]"

    return cleaned


def extract_links(html, base_url):
    """Extrait les liens pertinents d'une page (même domaine + domaines proches)."""
    soup = BeautifulSoup(html, "html.parser")
    base_domain = urlparse(base_url).netloc
    links = []

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue

        full_url = urljoin(base_url, href)
        parsed = urlparse(full_url)

        if any(parsed.path.lower().endswith(ext) for ext in
               [".pdf", ".jpg", ".png", ".gif", ".zip", ".mp4", ".mp3", ".doc", ".xls"]):
            continue

        anchor_text = a.get_text(strip=True)[:200]
        links.append({
            "url": f"{parsed.scheme}://{parsed.netloc}{parsed.path}",
            "anchor": anchor_text,
            "same_domain": parsed.netloc == base_domain,
        })

    seen = set()
    unique_links = []
    for link in links:
        if link["url"] not in seen:
            seen.add(link["url"])
            unique_links.append(link)

    return unique_links


def extract_title(html):
    """Extrait le titre de la page."""
    soup = BeautifulSoup(html, "html.parser")
    if soup.title and soup.title.string:
        return soup.title.string.strip()[:200]
    h1 = soup.find("h1")
    if h1:
        return h1.get_text(strip=True)[:200]
    return None
