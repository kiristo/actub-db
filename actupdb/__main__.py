"""
ActUp-DB — Point d'entrée CLI
Usage:
    python -m actupdb serve              # Lance le serveur FastAPI
    python -m actupdb serve --debug      # Mode debug avec reload
    python -m actupdb init               # Initialise la BDD
    python -m actupdb status             # Affiche les stats
    python -m actupdb seed <url>         # Ajoute une URL seed
    python -m actupdb query <text>       # Ajoute une requête de recherche
    python -m actupdb run                # Lance un run complet
    python -m actupdb run --mode discovery_only
    python -m actupdb reindex             # Génère les embeddings manquants
"""
import sys
import argparse
import logging

from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import FASTAPI_HOST, FASTAPI_PORT

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)


def cmd_serve(args):
    """Lance le serveur FastAPI."""
    import uvicorn
    port = args.port or FASTAPI_PORT
    print(f"\n  ActUp-DB Dashboard: http://localhost:{port}\n")
    uvicorn.run(
        "api.main:app",
        host=FASTAPI_HOST,
        port=port,
        reload=args.debug,
    )


def cmd_init(args):
    """Initialise la BDD."""
    from db.connection import init_db
    init_db()
    print("Base de données prête.")


def cmd_status(args):
    """Affiche les stats."""
    from db.connection import get_db
    with get_db() as conn:
        tables = ["acteur", "initiative", "relation", "lieu", "implantation", "source", "scrape_run", "scrape_page"]
        print("\n=== ActUp-DB — Statut ===")
        for table in tables:
            cur = conn.execute(f"SELECT COUNT(*) as cnt FROM {table}")
            count = cur.fetchone()["cnt"]
            print(f"  {table:15s}: {count}")

        cur = conn.execute("SELECT status, COUNT(*) as cnt FROM source GROUP BY status")
        rows = cur.fetchall()
        if rows:
            print("\n  Sources par statut:")
            for r in rows:
                print(f"    {r['status']}: {r['cnt']}")


def cmd_seed(args):
    """Ajoute une URL seed."""
    from db.sources import add_seed_url
    from db.connection import get_db
    with get_db() as conn:
        added = add_seed_url(conn, args.url, notes=args.notes, max_depth=args.depth)
        if added:
            print(f"Seed ajoutée: {args.url}")
        else:
            print(f"URL déjà existante (mise à jour): {args.url}")


def cmd_run(args):
    """Lance un run du pipeline."""
    from engine.runner import run_once
    config = {}
    if args.max_pages:
        config["max_pages"] = args.max_pages
    if args.max_api:
        config["max_api_calls"] = args.max_api
    if args.max_duration:
        config["max_duration_minutes"] = args.max_duration
    if args.engine:
        config["discovery_engine"] = args.engine
    if args.results:
        config["discovery_results_per_query"] = args.results
    if args.scraper:
        config["scraper_engine"] = args.scraper

    print(f"\n=== ActUp-DB — Run (mode={args.mode}, engine={args.engine or 'auto'}, scraper={args.scraper or 'auto'}) ===\n")
    stats = run_once(mode=args.mode, config_overrides=config or None)
    print(f"\n=== Résultat ===")
    for k, v in stats.items():
        print(f"  {k:25s}: {v}")


def cmd_reindex(args):
    """Génère les embeddings manquants pour les pages, acteurs et initiatives existants."""
    from db.connection import get_db
    from engine import embeddings as emb_module
    from psycopg.types.json import Json

    if not emb_module.is_available():
        print("ERREUR: VOYAGE_API_KEY non configurée dans .env")
        sys.exit(1)

    with get_db() as conn:
        stats = {"chunks": 0, "acteurs": 0, "initiatives": 0, "errors": 0}

        # 1. Chunks des pages scrapées sans chunks existants
        if not args.skip_pages:
            cur = conn.execute(
                """SELECT sp.id, sp.raw_text, sp.markdown_content
                   FROM scrape_page sp
                   WHERE sp.status IN ('extracted', 'inserted')
                   AND NOT EXISTS (SELECT 1 FROM chunk c WHERE c.scrape_page_id = sp.id)
                   ORDER BY sp.id"""
            )
            pages = cur.fetchall()
            print(f"\n  Pages à indexer: {len(pages)}")

            for i, page in enumerate(pages):
                text = page["markdown_content"] or page["raw_text"]
                if not text or len(text) < 100:
                    continue
                try:
                    chunks_data = emb_module.embed_and_chunk_page(text, scrape_page_id=page["id"])
                    for chunk in chunks_data:
                        conn.execute(
                            """INSERT INTO chunk (scrape_page_id, content, embedding, metadata)
                               VALUES (%s, %s, %s, %s)""",
                            (page["id"], chunk["content"], str(chunk["embedding"]), Json(chunk["metadata"])),
                        )
                        stats["chunks"] += 1
                    conn.commit()
                    print(f"  [{i+1}/{len(pages)}] Page #{page['id']}: {len(chunks_data)} chunks")
                except Exception as e:
                    conn.rollback()
                    stats["errors"] += 1
                    print(f"  [{i+1}/{len(pages)}] Page #{page['id']}: ERREUR — {e}")

        # 2. Embeddings des acteurs sans embedding
        if not args.skip_acteurs:
            cur = conn.execute(
                "SELECT id, nom, description, type, data FROM acteur WHERE embedding IS NULL ORDER BY id"
            )
            acteurs = cur.fetchall()
            print(f"\n  Acteurs à indexer: {len(acteurs)}")

            for i, a in enumerate(acteurs):
                try:
                    vec = emb_module.embed_entity("acteur", dict(a))
                    if vec:
                        conn.execute("UPDATE acteur SET embedding = %s WHERE id = %s", (str(vec), a["id"]))
                        conn.commit()
                        stats["acteurs"] += 1
                    print(f"  [{i+1}/{len(acteurs)}] Acteur #{a['id']} '{a['nom']}': OK")
                except Exception as e:
                    conn.rollback()
                    stats["errors"] += 1
                    print(f"  [{i+1}/{len(acteurs)}] Acteur #{a['id']} '{a['nom']}': ERREUR — {e}")

        # 3. Embeddings des initiatives sans embedding
        if not args.skip_initiatives:
            cur = conn.execute(
                "SELECT id, nom, description, beneficiaires, data FROM initiative WHERE embedding IS NULL ORDER BY id"
            )
            initiatives = cur.fetchall()
            print(f"\n  Initiatives à indexer: {len(initiatives)}")

            for i, init in enumerate(initiatives):
                try:
                    vec = emb_module.embed_entity("initiative", dict(init))
                    if vec:
                        conn.execute("UPDATE initiative SET embedding = %s WHERE id = %s", (str(vec), init["id"]))
                        conn.commit()
                        stats["initiatives"] += 1
                    print(f"  [{i+1}/{len(initiatives)}] Initiative #{init['id']} '{init['nom']}': OK")
                except Exception as e:
                    conn.rollback()
                    stats["errors"] += 1
                    print(f"  [{i+1}/{len(initiatives)}] Initiative #{init['id']} '{init['nom']}': ERREUR — {e}")

        print(f"\n=== Reindex terminé ===")
        print(f"  Chunks créés:       {stats['chunks']}")
        print(f"  Acteurs indexés:     {stats['acteurs']}")
        print(f"  Initiatives indexées:{stats['initiatives']}")
        print(f"  Erreurs:             {stats['errors']}")


def cmd_eval(args):
    """Compare les résultats d'extraction de plusieurs prompts."""
    from db.connection import get_db
    from engine.evaluator import run_eval

    prompt_files = args.prompts
    if len(prompt_files) < 2:
        print("ERREUR: Il faut au moins 2 fichiers prompt à comparer.")
        print("  Usage: python -m actupdb eval --prompts extraction.md extraction_v2.md")
        sys.exit(1)

    page_ids = [int(p) for p in args.pages] if args.pages else None

    print(f"\n=== ActUp-DB — Évaluation de prompts ===")
    print(f"  Prompts : {', '.join(prompt_files)}")
    if page_ids:
        print(f"  Pages   : {page_ids}")
    else:
        print(f"  Pages   : {args.max_pages} dernières extraites")

    with get_db() as conn:
        results = run_eval(
            conn,
            prompt_files=prompt_files,
            page_ids=page_ids,
            max_pages=args.max_pages,
            delay=args.delay,
        )

    if results and args.output:
        # Exporter en JSON (sans les résultats bruts pour la lisibilité)
        export = []
        for r in results:
            page_export = {"page_id": r["page_id"], "url": r["url"], "prompts": {}}
            for pf, analysis in r["prompts"].items():
                a = dict(analysis)
                a.pop("raw", None)  # Retirer le JSON brut
                page_export["prompts"][pf] = a
            export.append(page_export)

        output_path = Path(args.output)
        output_path.write_text(json.dumps(export, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\n  Rapport exporté : {output_path}")


def cmd_query(args):
    """Ajoute une requête de recherche."""
    from db.connection import get_db
    with get_db() as conn:
        try:
            conn.execute(
                "INSERT INTO search_query (query, category) VALUES (%s, %s)",
                (args.text, args.category),
            )
            conn.commit()
            print(f"Requête ajoutée: {args.text}")
        except Exception:
            conn.rollback()
            print(f"Requête déjà existante: {args.text}")


def main():
    parser = argparse.ArgumentParser(description="ActUp-DB — Base de connaissances intelligente")
    sub = parser.add_subparsers(dest="command", help="Commande")

    # serve
    p_serve = sub.add_parser("serve", help="Lancer le serveur web")
    p_serve.add_argument("--port", type=int, default=None)
    p_serve.add_argument("--debug", action="store_true")

    # init
    sub.add_parser("init", help="Initialiser la base de données")

    # status
    sub.add_parser("status", help="Afficher les statistiques")

    # seed
    p_seed = sub.add_parser("seed", help="Ajouter une URL seed")
    p_seed.add_argument("url", help="URL du site")
    p_seed.add_argument("--notes", default=None)
    p_seed.add_argument("--depth", type=int, default=2)

    # run
    p_run = sub.add_parser("run", help="Lancer un run du pipeline")
    p_run.add_argument("--mode", choices=["full", "scrape_only", "discovery_only"], default="full")
    p_run.add_argument("--engine", choices=["auto", "ddg", "exa", "both"], default=None, help="Moteur discovery")
    p_run.add_argument("--results", type=int, default=None, help="Résultats par requête discovery")
    p_run.add_argument("--scraper", choices=["auto", "httpx", "firecrawl"], default=None, help="Moteur scraping")
    p_run.add_argument("--max-pages", type=int, default=None)
    p_run.add_argument("--max-api", type=int, default=None)
    p_run.add_argument("--max-duration", type=int, default=None, help="Durée max en minutes")

    # reindex
    p_reindex = sub.add_parser("reindex", help="Générer les embeddings manquants")
    p_reindex.add_argument("--skip-pages", action="store_true", help="Ne pas indexer les pages")
    p_reindex.add_argument("--skip-acteurs", action="store_true", help="Ne pas indexer les acteurs")
    p_reindex.add_argument("--skip-initiatives", action="store_true", help="Ne pas indexer les initiatives")

    # query
    p_query = sub.add_parser("query", help="Ajouter une requête de recherche")
    p_query.add_argument("text", help="Texte de la requête")
    p_query.add_argument("--category", default=None)

    # eval
    p_eval = sub.add_parser("eval", help="Comparer des variantes de prompt d'extraction")
    p_eval.add_argument("--prompts", nargs="+", required=True,
                        help="Fichiers prompt à comparer (ex: extraction.md extraction_v2.md)")
    p_eval.add_argument("--pages", nargs="*", default=None,
                        help="IDs de pages spécifiques (sinon les dernières extraites)")
    p_eval.add_argument("--max-pages", type=int, default=5,
                        help="Nombre max de pages à tester (défaut: 5)")
    p_eval.add_argument("--delay", type=float, default=1.0,
                        help="Délai entre appels API en secondes (défaut: 1.0)")
    p_eval.add_argument("--output", default=None,
                        help="Exporter le rapport en JSON (ex: eval_report.json)")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    commands = {
        "serve": cmd_serve,
        "init": cmd_init,
        "status": cmd_status,
        "seed": cmd_seed,
        "query": cmd_query,
        "run": cmd_run,
        "reindex": cmd_reindex,
        "eval": cmd_eval,
    }
    commands[args.command](args)


if __name__ == "__main__":
    main()
