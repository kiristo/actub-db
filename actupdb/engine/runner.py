"""
ActUp-DB — Runner autonome
Orchestre le pipeline discovery → scrape → extract → store
avec gestion du budget (temps, pages, tokens, appels API).

Adapté pour PostgreSQL via les modules db.* (psycopg sync).
"""
import json
import time
import logging
from datetime import datetime

from config import RUNNER_DEFAULTS, DISCOVERY_DEFAULTS
from db.connection import get_db
from db.sources import (
    get_pending_sources, get_seeds, mark_source,
    add_discovered_url, get_active_queries,
)
from db.runs import (
    create_run, finish_run, insert_scrape_page, check_content_hash,
)
from db.acteurs import insert_acteur, find_similar_acteur
from db.initiatives import insert_initiative
from db.relations import insert_relation
from db.lieux import resolve_lieu_from_extraction, add_implantation
from engine.scraper import fetch_page
from engine.extractor import extract_from_page, extract_from_domain
from engine.discovery import search_web, filter_relevant_links
from engine import exa_discovery
from engine import firecrawl_scraper
from engine import embeddings as emb_module
from engine.domain_crawler import crawl_domain, classify_links, filter_outgoing_candidates

logger = logging.getLogger("actupdb.runner")


class BudgetExhausted(Exception):
    """Levée quand un budget est dépassé."""
    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


class RunStats:
    """Compteurs en temps réel d'un run."""

    def __init__(self):
        self.pages_scraped = 0
        self.pages_extracted = 0
        self.pages_inserted = 0
        self.pages_failed = 0
        self.pages_skipped = 0
        self.tokens_used = 0
        self.api_calls = 0
        self.new_sources_found = 0
        self.acteurs_created = 0
        self.initiatives_created = 0
        # Compteurs discovery
        self.exa_searches = 0          # nb d'appels exa.search()
        self.exa_similar = 0           # nb d'appels exa.find_similar()
        self.exa_results_total = 0     # nb total de résultats Exa reçus
        self.ddg_searches = 0          # nb d'appels DuckDuckGo
        self.ddg_results_total = 0     # nb total de résultats DDG reçus
        # Compteurs scraping
        self.firecrawl_scrapes = 0     # nb d'appels Firecrawl
        self.httpx_scrapes = 0         # nb d'appels httpx (fallback)
        self.relations_created = 0     # nb de relations créées
        # Compteurs embeddings
        self.embeddings_generated = 0  # nb d'embeddings générés
        self.chunks_created = 0        # nb de chunks créés
        self.started_at = datetime.now()

    def to_dict(self):
        elapsed = (datetime.now() - self.started_at).total_seconds()
        return {
            "pages_scraped": self.pages_scraped,
            "pages_extracted": self.pages_extracted,
            "pages_inserted": self.pages_inserted,
            "pages_failed": self.pages_failed,
            "pages_skipped": self.pages_skipped,
            "tokens_used": self.tokens_used,
            "api_calls": self.api_calls,
            "new_sources_found": self.new_sources_found,
            "acteurs_created": self.acteurs_created,
            "initiatives_created": self.initiatives_created,
            "exa_searches": self.exa_searches,
            "exa_similar": self.exa_similar,
            "exa_results_total": self.exa_results_total,
            "ddg_searches": self.ddg_searches,
            "ddg_results_total": self.ddg_results_total,
            "relations_created": self.relations_created,
            "firecrawl_scrapes": self.firecrawl_scrapes,
            "httpx_scrapes": self.httpx_scrapes,
            "embeddings_generated": self.embeddings_generated,
            "chunks_created": self.chunks_created,
            "elapsed_seconds": int(elapsed),
        }


class Runner:
    """Orchestrateur d'un run de scraping autonome."""

    def __init__(self, config_overrides=None):
        self.config = {**RUNNER_DEFAULTS, **(config_overrides or {})}
        self.stats = RunStats()
        self.run_id = None
        self._stop_requested = False

    def stop(self):
        """Demande d'arrêt propre (depuis le dashboard ou la CLI)."""
        self._stop_requested = True

    def check_budget(self):
        """Vérifie si un budget est épuisé et lève BudgetExhausted si oui."""
        if self._stop_requested:
            raise BudgetExhausted("manual")

        elapsed = (datetime.now() - self.stats.started_at).total_seconds()
        if elapsed > self.config["max_duration_minutes"] * 60:
            raise BudgetExhausted("budget_time")

        if self.stats.pages_scraped >= self.config["max_pages"]:
            raise BudgetExhausted("budget_pages")

        if self.stats.api_calls >= self.config["max_api_calls"]:
            raise BudgetExhausted("budget_api_calls")

        if self.stats.tokens_used >= self.config["max_tokens_budget"]:
            raise BudgetExhausted("budget_tokens")

    def run(self, mode="full"):
        """Lance un run complet.

        Args:
            mode: "full" (discovery + scrape + extract),
                  "scrape_only" (scrape sources pending),
                  "discovery_only" (recherche de nouvelles sources)

        Returns:
            dict: stats du run
        """
        with get_db() as conn:
            self.run_id = create_run(conn, self.config)
            logger.info(f"=== Run #{self.run_id} started (mode={mode}) ===")
            logger.info(f"    Budget: {self.config['max_duration_minutes']}min, "
                        f"{self.config['max_pages']} pages, "
                        f"{self.config['max_api_calls']} API calls, "
                        f"{self.config['max_tokens_budget']} tokens")

            stop_reason = "completed"
            status = "completed"

            try:
                # Phase 1 : Découverte
                if mode in ("full", "discovery_only"):
                    self._run_discovery(conn)

                # Phase 2 : Scraping + Extraction
                if mode in ("full", "scrape_only"):
                    self._run_scrape_extract(conn)

            except BudgetExhausted as e:
                stop_reason = e.reason
                status = "stopped"
                logger.info(f"Run stopped: {e.reason}")
            except Exception as e:
                stop_reason = f"error: {e}"
                status = "failed"
                logger.error(f"Run failed: {e}", exc_info=True)
            finally:
                # Rollback si la transaction est cassée, pour pouvoir écrire finish_run
                try:
                    conn.rollback()
                except Exception:
                    pass
                finish_run(conn, self.run_id, status, stop_reason, self.stats.to_dict())
                logger.info(f"=== Run #{self.run_id} finished: {status} ({stop_reason}) ===")
                logger.info(f"    Stats: {json.dumps(self.stats.to_dict(), indent=2)}")

        return self.stats.to_dict()

    def _run_discovery(self, conn):
        """Phase de découverte de nouvelles sources.

        Moteur configurable via self.config["discovery_engine"]:
          - "ddg"  : DuckDuckGo uniquement (gratuit)
          - "exa"  : Exa uniquement (sémantique, payant)
          - "both" : Exa + DuckDuckGo combinés (défaut si Exa dispo)
        """
        engine = self.config.get("discovery_engine", "auto")

        # Auto-detect: utilise Exa si la clé est configurée, sinon DDG
        if engine == "auto":
            engine = "both" if exa_discovery.is_available() else "ddg"

        logger.info(f"--- Discovery phase (engine={engine}) ---")
        queries = get_active_queries(conn)

        if not queries:
            logger.info("No active search queries, skipping discovery")
            return

        for query_row in queries:
            self.check_budget()
            query_text = query_row["query"]
            all_results = []

            # Nombre de résultats par requête (configurable)
            num_results = self.config.get("discovery_results_per_query", None)

            # 1. Recherche Exa (sémantique)
            if engine in ("exa", "both"):
                logger.info(f"Exa search: '{query_text}'")
                exa_results = exa_discovery.search_exa(query_text, num_results=num_results)
                self.stats.exa_searches += 1
                self.stats.exa_results_total += len(exa_results)
                for r in exa_results:
                    r["discovered_via"] = f"exa:query_id:{query_row['id']}"
                all_results.extend(exa_results)

            # 2. Recherche DuckDuckGo (mots-clés)
            if engine in ("ddg", "both"):
                logger.info(f"DDG search: '{query_text}'")
                ddg_results = search_web(
                    query_text,
                    num_results=num_results or DISCOVERY_DEFAULTS["max_results_per_query"],
                )
                self.stats.ddg_searches += 1
                self.stats.ddg_results_total += len(ddg_results)
                for r in ddg_results:
                    r["discovered_via"] = f"ddg:query_id:{query_row['id']}"
                all_results.extend(ddg_results)

            # 3. Dédupliquer par URL
            seen_urls = set()
            unique_results = []
            for r in all_results:
                if r["url"] not in seen_urls:
                    seen_urls.add(r["url"])
                    unique_results.append(r)

            # 4. Insérer les sources
            for result in unique_results:
                added = add_discovered_url(
                    conn, result["url"],
                    discovered_via=result.get("discovered_via", f"search:query_id:{query_row['id']}"),
                )
                if added:
                    self.stats.new_sources_found += 1

            # Mettre à jour la query (PostgreSQL syntax)
            conn.execute(
                "UPDATE search_query SET last_run_at=NOW(), run_count=run_count+1, results_found=%s WHERE id=%s",
                (len(unique_results), query_row["id"]),
            )
            conn.commit()
            logger.info(f"  → {len(unique_results)} unique results ({engine})")
            time.sleep(self.config["delay_between_requests"])

        # 5. Bonus Exa : find_similar sur les seeds existantes
        if engine in ("exa", "both"):
            self._run_exa_similar(conn)

    def _run_exa_similar(self, conn):
        """Découverte par similarité Exa : trouve des sites similaires aux seeds."""
        seeds = get_seeds(conn)
        if not seeds:
            return

        logger.info(f"--- Exa find_similar on {len(seeds)} seeds ---")
        for seed in seeds[:5]:  # Limiter à 5 seeds pour le budget
            self.check_budget()
            url = seed["url"]
            logger.info(f"Finding similar to: {url}")

            similar = exa_discovery.find_similar_sources(url, num_results=5)
            self.stats.exa_similar += 1
            self.stats.exa_results_total += len(similar)
            for result in similar:
                added = add_discovered_url(
                    conn, result["url"],
                    discovered_via=f"exa:similar:{seed['id']}",
                )
                if added:
                    self.stats.new_sources_found += 1

            conn.commit()
            time.sleep(self.config["delay_between_requests"])

    def _get_scraper_fn(self):
        """Retourne la fonction de scrape selon la config."""
        scraper = self.config.get("scraper_engine", "auto")
        if scraper == "auto":
            scraper = "firecrawl" if firecrawl_scraper.is_available() else "httpx"
        self._scraper_name = scraper
        if scraper == "firecrawl":
            return firecrawl_scraper.fetch_page_firecrawl
        return fetch_page

    def _count_scrape(self, scraper_name=None):
        """Incrémente le compteur de scrape selon le scraper."""
        name = scraper_name or self._scraper_name
        if name == "firecrawl":
            self.stats.firecrawl_scrapes += 1
        else:
            self.stats.httpx_scrapes += 1

    def _run_scrape_extract(self, conn):
        """Phase de scraping et extraction.

        Deux modes :
          - **domain** (par défaut pour sources discovery) : regroupe les pages
            d'un même domaine, crawle les liens internes (1 niveau), et fait
            une extraction consolidée par domaine.
          - **page** (pour seeds et fallback) : extraction page par page classique.
        """
        scraper_fn = self._get_scraper_fn()
        logger.info(f"--- Scrape & Extract phase (scraper={self._scraper_name}) ---")

        sources = get_pending_sources(conn, limit=self.config["max_pages"])
        if not sources:
            logger.info("No pending sources to scrape")
            return

        # Séparer les seeds (mode page) et les découvertes (mode domaine)
        seeds = [s for s in sources if s["is_seed"]]
        discovered = [s for s in sources if not s["is_seed"]]

        # 1. Traiter les seeds en mode page-par-page (comportement classique)
        for source in seeds:
            self.check_budget()
            self._process_single_page(conn, source, scraper_fn)

        # 2. Traiter les sources découvertes en mode domaine
        if discovered:
            # Regrouper par domaine
            from urllib.parse import urlparse
            domains = {}
            for source in discovered:
                domain = urlparse(source["url"]).netloc
                domains.setdefault(domain, []).append(source)

            for domain, domain_sources in domains.items():
                self.check_budget()
                self._process_domain(conn, domain, domain_sources, scraper_fn)

    def _process_single_page(self, conn, source, scraper_fn):
        """Traite une source en mode page-par-page (seeds et fallback)."""
        url = source["url"]
        source_id = source["id"]
        logger.info(f"Processing page [{self.stats.pages_scraped + 1}]: {url}")

        conn.execute("UPDATE source SET status='queued' WHERE id=%s", (source_id,))
        conn.commit()

        # 1. Fetch
        page = scraper_fn(url)
        self._count_scrape()
        self.stats.pages_scraped += 1

        if not page.success:
            mark_source(conn, source_id, "failed")
            insert_scrape_page(
                conn, run_id=self.run_id, source_id=source_id,
                url=url, http_status=page.status_code,
                status="error", error=f"HTTP {page.status_code}",
            )
            conn.commit()
            self.stats.pages_failed += 1
            time.sleep(self.config["delay_between_requests"])
            return

        # 2. Découvrir des liens (seeds : TOUJOURS, même si contenu déjà vu)
        #    On le fait avant la vérif du hash pour ne pas rater les liens internes
        if source["is_seed"]:
            # Si Firecrawl n'a pas renvoyé de liens, fallback vers httpx pour en extraire
            links = page.links
            if not links:
                logger.info(f"  No links from scraper, falling back to httpx for link extraction")
                try:
                    fallback_page = fetch_page(url, timeout=20)
                    links = fallback_page.links
                    logger.info(f"  Httpx fallback found {len(links)} links")
                except Exception as e:
                    logger.warning(f"  Httpx fallback failed: {e}")

            from engine.domain_crawler import get_domain
            seed_domain = get_domain(url)
            internal, outgoing = classify_links(links, seed_domain)
            logger.info(f"  Seed link discovery: {len(links)} total links, "
                         f"{len(internal)} internal, {len(outgoing)} outgoing")

            # Pour les seeds, on garde TOUS les liens internes + les liens pertinents externes
            relevant_external = filter_relevant_links(outgoing)
            seed_links = internal + relevant_external
            added_count = 0
            skipped_count = 0
            for link in seed_links[:50]:
                try:
                    added = add_discovered_url(
                        conn, link["url"],
                        discovered_via=f"crawl:source_id:{source_id}",
                    )
                    if added:
                        added_count += 1
                        self.stats.new_sources_found += 1
                        logger.debug(f"    + {link['url']}")
                    else:
                        skipped_count += 1
                        logger.debug(f"    = {link['url']} (already exists)")
                except Exception as e:
                    logger.error(f"    ! Error adding {link['url']}: {e}")
            logger.info(f"  Seed links: {added_count} added, {skipped_count} already existed, "
                         f"from {len(internal)} internal + {len(relevant_external)} relevant external")

            # Liens sortants → candidates
            candidates = filter_outgoing_candidates(outgoing)
            for link in candidates:
                self._add_candidate(conn, link["url"], f"outgoing:source_id:{source_id}")

            conn.commit()

            # Vérification post-commit
            cur = conn.execute(
                "SELECT COUNT(*) as cnt FROM source WHERE discovered_via = %s",
                (f"crawl:source_id:{source_id}",)
            )
            db_count = cur.fetchone()["cnt"]
            logger.info(f"  POST-COMMIT verification: {db_count} sources in DB for this seed")

        # 3. Vérifier le hash (skip extraction si contenu déjà traité)
        existing = check_content_hash(conn, page.content_hash)
        if existing:
            logger.info(f"  Content already processed (page #{existing['id']}), skipping extraction")
            mark_source(conn, source_id, "scraped")
            insert_scrape_page(
                conn, run_id=self.run_id, source_id=source_id,
                url=url, http_status=page.status_code,
                content_hash=page.content_hash, status="duplicate",
            )
            conn.commit()
            self.stats.pages_skipped += 1
            return

        # 4. Extraction page unique
        self.check_budget()
        time.sleep(self.config["delay_between_api_calls"])

        is_md = hasattr(page, "markdown") and bool(page.markdown)
        result, tokens = extract_from_page(page.text, url, page.title, is_markdown=is_md)
        self.stats.api_calls += 1
        self.stats.tokens_used += tokens

        entity_type = result.get("entity_type", "error")
        confidence = result.get("confidence", 0)

        page_status = "extracted"
        if entity_type == "none":
            page_status = "rejected"
        elif entity_type == "error":
            page_status = "error"
            self.stats.pages_failed += 1

        page_kwargs = dict(
            run_id=self.run_id, source_id=source_id,
            url=url, http_status=page.status_code,
            content_length=page.content_length,
            content_hash=page.content_hash,
            raw_text=page.text[:5000],
            extracted=result, confidence=confidence,
            entity_type=entity_type, tokens_used=tokens,
            status=page_status,
        )
        if hasattr(page, "markdown") and page.markdown:
            page_kwargs["markdown_content"] = page.markdown

        page_id = insert_scrape_page(conn, **page_kwargs)
        self.stats.pages_extracted += 1

        if confidence >= self.config["confidence_auto_insert"] and entity_type != "none":
            inserted_ids = self._auto_insert(conn, result, url)
            if inserted_ids:
                conn.execute(
                    "UPDATE scrape_page SET status='inserted', inserted_id=%s WHERE id=%s",
                    (json.dumps(inserted_ids), page_id),
                )
                self.stats.pages_inserted += 1

        if emb_module.is_available():
            self._generate_embeddings(conn, page, page_id, result)

        mark_source(conn, source_id, "scraped")
        conn.commit()
        time.sleep(self.config["delay_between_requests"])

    def _process_domain(self, conn, domain, sources, scraper_fn):
        """Traite un domaine entier : crawl intra-domaine + extraction consolidée."""
        logger.info(f"\n=== Domain mode: {domain} ({len(sources)} source(s)) ===")

        # Marquer toutes les sources du domaine comme en cours
        source_ids = [s["id"] for s in sources]
        for sid in source_ids:
            conn.execute("UPDATE source SET status='queued' WHERE id=%s", (sid,))
        conn.commit()

        # Utiliser la première source comme point d'entrée
        entry_url = sources[0]["url"]

        # 1. Crawl du domaine (1 niveau)
        delay = self.config["delay_between_requests"]
        domain_result = crawl_domain(entry_url, scraper_fn, delay=delay)

        if domain_result.failed:
            logger.warning(f"  Domain crawl failed for {domain}")
            for sid in source_ids:
                mark_source(conn, sid, "failed")
                insert_scrape_page(
                    conn, run_id=self.run_id, source_id=sid,
                    url=entry_url, http_status=0,
                    status="error", error="Domain crawl failed",
                )
            conn.commit()
            self.stats.pages_failed += len(source_ids)
            return

        # Comptabiliser les scrapes
        for _ in domain_result.pages:
            self._count_scrape()
            self.stats.pages_scraped += 1

        # 2. Stocker les candidates (liens sortants)
        for link in domain_result.candidates:
            self._add_candidate(conn, link["url"], f"outgoing:domain:{domain}")

        # 3. Concaténer le contenu et extraire
        consolidated, is_markdown, page_count = domain_result.get_consolidated_content()

        if not consolidated or page_count == 0:
            logger.warning(f"  No content to extract for {domain}")
            for sid in source_ids:
                mark_source(conn, sid, "scraped")
            conn.commit()
            return

        logger.info(f"  Consolidated {page_count} pages ({len(consolidated)} chars), extracting...")

        self.check_budget()
        time.sleep(self.config["delay_between_api_calls"])

        result, tokens = extract_from_domain(consolidated, domain, page_count, is_markdown=is_markdown)
        self.stats.api_calls += 1
        self.stats.tokens_used += tokens

        entity_type = result.get("entity_type", "error")
        confidence = result.get("confidence", 0)

        page_status = "extracted"
        if entity_type == "none":
            page_status = "rejected"
        elif entity_type == "error":
            page_status = "error"
            self.stats.pages_failed += 1

        # 4. Stocker le résultat (une scrape_page pour le domaine entier)
        page_kwargs = dict(
            run_id=self.run_id, source_id=sources[0]["id"],
            url=f"https://{domain}", http_status=200,
            content_length=len(consolidated),
            raw_text=consolidated[:5000],
            extracted=result, confidence=confidence,
            entity_type=entity_type, tokens_used=tokens,
            status=page_status,
        )
        if is_markdown:
            page_kwargs["markdown_content"] = consolidated[:12000]

        page_id = insert_scrape_page(conn, **page_kwargs)
        self.stats.pages_extracted += 1

        # 5. Insertion auto
        source_url = f"https://{domain}"
        if confidence >= self.config["confidence_auto_insert"] and entity_type != "none":
            inserted_ids = self._auto_insert(conn, result, source_url)
            if inserted_ids:
                conn.execute(
                    "UPDATE scrape_page SET status='inserted', inserted_id=%s WHERE id=%s",
                    (json.dumps(inserted_ids), page_id),
                )
                self.stats.pages_inserted += 1

        # 6. Embeddings sur les pages individuelles
        if emb_module.is_available():
            for url, page in domain_result.pages:
                sub_page_id = insert_scrape_page(
                    conn, run_id=self.run_id, source_id=sources[0]["id"],
                    url=url, http_status=200,
                    content_length=page.content_length,
                    raw_text=(page.text or "")[:5000],
                    status="extracted",
                )
                self._generate_embeddings(conn, page, sub_page_id, result)

        # 7. Marquer les sources comme traitées
        for sid in source_ids:
            mark_source(conn, sid, "scraped")
        conn.commit()

        logger.info(f"  Domain {domain} done: {len(result.get('acteurs', []))} acteurs, "
                     f"{len(result.get('initiatives', []))} initiatives, "
                     f"{len(result.get('relations', []))} relations")

    def _add_candidate(self, conn, url, discovered_via):
        """Ajoute une URL candidate (lien sortant à valider manuellement)."""
        from urllib.parse import urlparse

        domain = urlparse(url).netloc
        cur = conn.execute(
            """INSERT INTO source (url, domain, is_seed, discovered_via, status, priority)
               VALUES (%s, %s, FALSE, %s, 'candidate', 0)
               ON CONFLICT (url) DO NOTHING
               RETURNING id""",
            (url, domain, discovered_via),
        )
        if cur.fetchone() is not None:
            self.stats.new_sources_found += 1

    def _auto_insert(self, conn, result, source_url):
        """Insère automatiquement les entités extraites si elles n'existent pas déjà."""
        inserted = {"acteur": [], "initiative": []}

        for acteur_data in result.get("acteurs", []):
            nom = acteur_data.get("nom", "").strip()
            if not nom:
                continue

            # Générer un embedding pour la dédup vectorielle (si dispo)
            acteur_emb = None
            if emb_module.is_available():
                try:
                    acteur_emb = emb_module.embed_entity("acteur", acteur_data)
                except Exception:
                    pass

            existing = find_similar_acteur(conn, nom, embedding=acteur_emb)
            if existing:
                sim_info = f", similarity={existing['similarity']:.2f}" if "similarity" in (existing or {}) and existing.get("similarity") else ""
                logger.info(f"  Acteur '{nom}' already exists as '{existing['nom']}' (id={existing['id']}{sim_info})")
                inserted["acteur"].append(existing["id"])
                continue

            try:
                # Convertir annee_creation (int) en date string si présent
                date_creation = None
                annee = acteur_data.get("data", {}).get("annee_creation")
                if annee and isinstance(annee, int):
                    date_creation = f"{annee}-01-01"
                elif annee and isinstance(annee, str):
                    date_creation = annee

                aid = insert_acteur(
                    conn,
                    nom=nom,
                    description=acteur_data.get("data", {}).get("description"),
                    type_=acteur_data.get("type"),
                    statut=acteur_data.get("statut", "inconnu"),
                    site_web=acteur_data.get("data", {}).get("site_web"),
                    contact=acteur_data.get("data", {}).get("contact"),
                    date_creation=date_creation,
                    data=acteur_data.get("data", {}),
                    source_url=source_url,
                )
                inserted["acteur"].append(aid)
                self.stats.acteurs_created += 1
                logger.info(f"  Created acteur: {nom} (id={aid})")

                # Insérer les implantations géographiques
                for lieu_data in acteur_data.get("lieux", []):
                    try:
                        lieu_id = resolve_lieu_from_extraction(conn, lieu_data)
                        if lieu_id:
                            role = lieu_data.get("role", "intervention")
                            add_implantation(conn, "acteur", aid, lieu_id, role)
                    except Exception as lieu_err:
                        logger.warning(f"  Lieu failed for acteur '{nom}': {lieu_err}")

                # Stocker l'embedding (déjà calculé pour la dédup)
                if acteur_emb:
                    try:
                        vec = acteur_emb
                        if vec:
                            conn.execute(
                                "UPDATE acteur SET embedding = %s WHERE id = %s",
                                (str(vec), aid),
                            )
                            self.stats.embeddings_generated += 1
                    except Exception as emb_err:
                        logger.warning(f"  Embedding failed for acteur '{nom}': {emb_err}")

            except Exception as e:
                conn.rollback()
                logger.error(f"  Failed to insert acteur '{nom}': {e}")

        for init_data in result.get("initiatives", []):
            nom = init_data.get("nom", "").strip()
            acteur_nom = init_data.get("acteur_nom", "").strip()
            if not nom:
                continue

            acteur_id = None
            if acteur_nom:
                existing = find_similar_acteur(conn, acteur_nom)
                if existing:
                    acteur_id = existing["id"]

            try:
                iid = insert_initiative(
                    conn,
                    nom=nom,
                    description=init_data.get("data", {}).get("description"),
                    acteur_id=acteur_id,
                    statut=init_data.get("statut", "inconnu"),
                    beneficiaires=init_data.get("data", {}).get("beneficiaires"),
                    budget=init_data.get("data", {}).get("financement_actuel"),
                    data=init_data.get("data", {}),
                    source_url=source_url,
                )
                inserted["initiative"].append(iid)
                self.stats.initiatives_created += 1
                logger.info(f"  Created initiative: {nom} (id={iid})")

                # Insérer les implantations géographiques
                for lieu_data in init_data.get("lieux", []):
                    try:
                        lieu_id = resolve_lieu_from_extraction(conn, lieu_data)
                        if lieu_id:
                            role = lieu_data.get("role", "intervention")
                            add_implantation(conn, "initiative", iid, lieu_id, role)
                    except Exception as lieu_err:
                        logger.warning(f"  Lieu failed for initiative '{nom}': {lieu_err}")

                # Générer l'embedding de l'initiative
                if emb_module.is_available():
                    try:
                        vec = emb_module.embed_entity("initiative", init_data)
                        if vec:
                            conn.execute(
                                "UPDATE initiative SET embedding = %s WHERE id = %s",
                                (str(vec), iid),
                            )
                            self.stats.embeddings_generated += 1
                    except Exception as emb_err:
                        logger.warning(f"  Embedding failed for initiative '{nom}': {emb_err}")

            except Exception as e:
                conn.rollback()
                logger.error(f"  Failed to insert initiative '{nom}': {e}")

        # 3. Insérer les relations extraites
        for rel_data in result.get("relations", []):
            self._insert_extracted_relation(conn, rel_data, source_url)

        return inserted if (inserted["acteur"] or inserted["initiative"]) else None

    def _insert_extracted_relation(self, conn, rel_data, source_url):
        """Insère une relation extraite par Claude.

        Résout les noms des entités en IDs via find_similar_acteur / recherche initiative.
        """
        source_nom = rel_data.get("source_nom", "").strip()
        target_nom = rel_data.get("target_nom", "").strip()
        source_type = rel_data.get("source_type", "")
        target_type = rel_data.get("target_type", "")
        type_lien = rel_data.get("type_lien", "")

        if not all([source_nom, target_nom, source_type, target_type, type_lien]):
            return

        # Résoudre source_id
        source_id = self._resolve_entity_id(conn, source_type, source_nom)
        if not source_id:
            logger.debug(f"  Relation skipped: '{source_nom}' ({source_type}) not found in DB")
            return

        # Résoudre target_id
        target_id = self._resolve_entity_id(conn, target_type, target_nom)
        if not target_id:
            logger.debug(f"  Relation skipped: '{target_nom}' ({target_type}) not found in DB")
            return

        try:
            rid = insert_relation(
                conn,
                source_type=source_type,
                source_id=source_id,
                target_type=target_type,
                target_id=target_id,
                type_lien=type_lien,
                role_source=rel_data.get("role_source"),
                role_target=rel_data.get("role_target"),
                note=rel_data.get("note"),
                source_url=source_url,
            )
            if rid:
                self.stats.relations_created += 1
                logger.info(f"  Created relation: {source_nom} --[{type_lien}]--> {target_nom} (id={rid})")
        except Exception as e:
            conn.rollback()
            logger.error(f"  Failed to insert relation: {e}")

    def _resolve_entity_id(self, conn, entity_type, nom):
        """Résout un nom d'entité en ID."""
        if entity_type == "acteur":
            row = find_similar_acteur(conn, nom)
            return row["id"] if row else None
        elif entity_type == "initiative":
            cur = conn.execute(
                "SELECT id FROM initiative WHERE LOWER(nom) = LOWER(%s)", (nom,)
            )
            row = cur.fetchone()
            if row:
                return row["id"]
            # Recherche partielle
            cur = conn.execute(
                "SELECT id FROM initiative WHERE LOWER(nom) LIKE %s",
                (f"%{nom.lower()}%",),
            )
            row = cur.fetchone()
            return row["id"] if row else None
        return None

    def _generate_embeddings(self, conn, page, page_id, result):
        """Génère les chunks + embeddings pour une page scrapée."""
        try:
            text = page.text or ""
            if not text or len(text) < 100:
                return

            chunks_data = emb_module.embed_and_chunk_page(text, scrape_page_id=page_id)
            from psycopg.types.json import Json

            for chunk in chunks_data:
                conn.execute(
                    """INSERT INTO chunk (scrape_page_id, content, embedding, metadata)
                       VALUES (%s, %s, %s, %s)""",
                    (page_id, chunk["content"], str(chunk["embedding"]), Json(chunk["metadata"])),
                )
                self.stats.chunks_created += 1
                self.stats.embeddings_generated += 1

            logger.info(f"  Generated {len(chunks_data)} chunks with embeddings")

        except Exception as e:
            conn.rollback()
            logger.warning(f"  Embedding/chunking failed: {e}")


# ── Singleton pour le runner actif (accès depuis FastAPI) ──

_active_runner: Runner | None = None


def get_active_runner():
    """Retourne le runner actif (ou None)."""
    return _active_runner


def run_once(mode="full", config_overrides=None):
    """Point d'entrée simple pour lancer un run (CLI ou thread)."""
    global _active_runner
    runner = Runner(config_overrides)
    _active_runner = runner
    try:
        return runner.run(mode=mode)
    finally:
        _active_runner = None


def stop_active_runner():
    """Demande l'arrêt du runner actif."""
    if _active_runner:
        _active_runner.stop()
        return True
    return False
