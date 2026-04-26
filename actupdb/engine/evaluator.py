"""
ActUp-DB — Évaluateur de prompts d'extraction
Compare N variantes de prompts sur un corpus de pages déjà scrapées.
"""
import json
import logging
import time
from pathlib import Path

import anthropic

from config import (
    ANTHROPIC_API_KEY, CLAUDE_MODEL, CLAUDE_MAX_TOKENS,
    SCHEMAS_DIR, BASE_DIR, RUNNER_DEFAULTS,
)
from engine.extractor import load_schema, schema_to_prompt_description

logger = logging.getLogger("actupdb.evaluator")

PROMPTS_DIR = BASE_DIR / "prompts"


# ── Chargement & appel ──────────────────────────────────────

def load_prompt_file(prompt_filename):
    """Charge un fichier prompt depuis le dossier prompts/."""
    path = PROMPTS_DIR / prompt_filename
    if not path.exists():
        raise FileNotFoundError(f"Prompt introuvable : {path}")
    return path.read_text(encoding="utf-8")


def build_prompt(template, page_text, page_url, page_title=None, is_markdown=False):
    """Construit le prompt complet à partir d'un template."""
    acteur_desc = schema_to_prompt_description(load_schema("acteur"))
    initiative_desc = schema_to_prompt_description(load_schema("initiative"))
    relation_desc = schema_to_prompt_description(load_schema("relation"))

    content_note = ""
    if is_markdown:
        content_note = (
            "\n> **Note** : Le contenu ci-dessous est au format Markdown structuré "
            "(converti depuis la page web). La hiérarchie des titres et la mise en forme "
            "reflètent la structure originale de la page."
        )

    return template.format(
        acteur_schema=acteur_desc,
        initiative_schema=initiative_desc,
        relation_schema=relation_desc,
        content_note=content_note,
        page_url=page_url,
        page_title=page_title or "N/A",
        page_text=page_text,
    )


def call_extraction(prompt_text):
    """Appelle Claude avec le prompt et retourne (result_dict, tokens_used)."""
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    response = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=CLAUDE_MAX_TOKENS,
        messages=[{"role": "user", "content": prompt_text}],
        system="Tu es un assistant qui retourne UNIQUEMENT du JSON valide, sans commentaire ni markdown. Pas de ```json```, juste le JSON brut.",
    )

    tokens_used = response.usage.input_tokens + response.usage.output_tokens
    raw_text = response.content[0].text.strip()

    # Nettoyer les backticks éventuels
    if raw_text.startswith("```"):
        raw_text = raw_text.split("\n", 1)[1] if "\n" in raw_text else raw_text[3:]
    if raw_text.endswith("```"):
        raw_text = raw_text[:-3]
    raw_text = raw_text.strip()

    result = json.loads(raw_text)
    return result, tokens_used


# ── Analyse d'un résultat ───────────────────────────────────

def analyze_result(result):
    """Extrait les métriques d'un résultat d'extraction."""
    acteurs = result.get("acteurs", [])
    initiatives = result.get("initiatives", [])
    relations = result.get("relations", [])

    # Compter les champs remplis sur les acteurs
    acteur_fields_total = 0
    acteur_fields_filled = 0
    ACTEUR_FIELDS = [
        "nom", "description", "type", "statut", "pays", "region",
        "site_web", "contact", "date_creation", "data",
    ]
    for a in acteurs:
        for f in ACTEUR_FIELDS:
            acteur_fields_total += 1
            val = a.get(f)
            if val and val != "inconnu":
                acteur_fields_filled += 1

    # Compter les champs remplis sur les initiatives
    init_fields_total = 0
    init_fields_filled = 0
    INIT_FIELDS = [
        "nom", "description", "acteur_nom", "statut", "pays", "region",
        "date_debut", "date_fin", "beneficiaires", "budget", "data",
    ]
    for i in initiatives:
        for f in INIT_FIELDS:
            init_fields_total += 1
            val = i.get(f)
            if val and val != "inconnu":
                init_fields_filled += 1

    return {
        "entity_type": result.get("entity_type", "?"),
        "confidence": result.get("confidence", 0),
        "reason": result.get("reason", ""),
        "n_acteurs": len(acteurs),
        "n_initiatives": len(initiatives),
        "n_relations": len(relations),
        "acteur_names": [a.get("nom", "?") for a in acteurs],
        "initiative_names": [i.get("nom", "?") for i in initiatives],
        "relation_types": [r.get("type_lien", "?") for r in relations],
        "relations_detail": [
            f"{r.get('source_nom','?')} → {r.get('type_lien','?')} → {r.get('target_nom','?')}"
            for r in relations
        ],
        "acteur_fields": f"{acteur_fields_filled}/{acteur_fields_total}" if acteur_fields_total else "0/0",
        "init_fields": f"{init_fields_filled}/{init_fields_total}" if init_fields_total else "0/0",
        "raw": result,
    }


# ── Comparaison ─────────────────────────────────────────────

def diff_entity_names(baseline_names, variant_names):
    """Compare deux listes de noms d'entités et retourne les ajouts/suppressions/communs."""
    base_set = set(n.lower() for n in baseline_names)
    var_set = set(n.lower() for n in variant_names)

    # Reconstruction avec la casse originale
    base_map = {n.lower(): n for n in baseline_names}
    var_map = {n.lower(): n for n in variant_names}

    common = base_set & var_set
    added = var_set - base_set
    removed = base_set - var_set

    return {
        "common": [base_map.get(n, n) for n in common],
        "added": [var_map.get(n, n) for n in added],
        "removed": [base_map.get(n, n) for n in removed],
    }


# ── Sélection des pages ────────────────────────────────────

def select_pages(conn, page_ids=None, max_pages=5):
    """Sélectionne les pages à évaluer depuis la base."""
    if page_ids:
        placeholders = ", ".join(["%s"] * len(page_ids))
        cur = conn.execute(
            f"""SELECT sp.*, s.url as source_url_full, s.domain
                FROM scrape_page sp
                LEFT JOIN source s ON s.id = sp.source_id
                WHERE sp.id IN ({placeholders})
                ORDER BY sp.id""",
            page_ids,
        )
    else:
        cur = conn.execute(
            """SELECT sp.*, s.url as source_url_full, s.domain
               FROM scrape_page sp
               LEFT JOIN source s ON s.id = sp.source_id
               WHERE sp.status IN ('extracted', 'inserted')
               AND (sp.raw_text IS NOT NULL OR sp.markdown_content IS NOT NULL)
               ORDER BY sp.created_at DESC
               LIMIT %s""",
            (max_pages,),
        )
    return cur.fetchall()


# ── Exécution principale ───────────────────────────────────

def run_eval(conn, prompt_files, page_ids=None, max_pages=5, delay=1.0):
    """Lance l'évaluation comparative de N prompts sur un corpus de pages.

    Args:
        conn: connexion PostgreSQL
        prompt_files: liste de noms de fichiers prompt (ex: ["extraction.md", "extraction_v2.md"])
        page_ids: IDs de pages spécifiques (optionnel)
        max_pages: nombre max de pages si pas d'IDs
        delay: délai entre appels API (secondes)

    Returns:
        dict avec les résultats complets
    """
    # 1. Charger les templates
    templates = {}
    for pf in prompt_files:
        templates[pf] = load_prompt_file(pf)
        print(f"  ✓ Prompt chargé : {pf}")

    # 2. Sélectionner les pages
    pages = select_pages(conn, page_ids=page_ids, max_pages=max_pages)
    if not pages:
        print("  ✗ Aucune page éligible trouvée en base.")
        return None

    print(f"  ✓ {len(pages)} page(s) sélectionnée(s)")

    # 3. Estimer le coût
    n_calls = len(pages) * (len(prompt_files) - 1)  # baseline déjà en base
    has_baseline_in_db = any(pf == "extraction.md" for pf in prompt_files)
    if not has_baseline_in_db:
        n_calls = len(pages) * len(prompt_files)

    print(f"\n  Appels Claude nécessaires : {n_calls}")
    print(f"  Coût estimé : ~${n_calls * 0.005:.2f} (basé sur ~2K tokens/appel)")

    # 4. Évaluer chaque page
    baseline_name = prompt_files[0]
    all_results = []

    for i, page in enumerate(pages):
        page_text = page["markdown_content"] or page["raw_text"]
        page_url = page["source_url_full"] or page["url"]
        is_markdown = bool(page["markdown_content"])

        page_report = {
            "page_id": page["id"],
            "url": page_url,
            "domain": page.get("domain", ""),
            "prompts": {},
        }

        print(f"\n{'═' * 60}")
        print(f"  Page #{page['id']} — {page_url[:70]}")
        print(f"{'═' * 60}")

        for pf in prompt_files:
            # Si c'est le prompt original et qu'on a déjà le résultat en base
            if pf == "extraction.md" and page.get("extracted"):
                result = page["extracted"]
                if isinstance(result, str):
                    result = json.loads(result)
                tokens = page.get("tokens_used", 0)
                print(f"\n  [{pf}] — résultat existant en base")
            else:
                print(f"\n  [{pf}] — appel Claude...", end=" ", flush=True)
                try:
                    prompt = build_prompt(
                        templates[pf], page_text, page_url,
                        page_title=None, is_markdown=is_markdown,
                    )
                    result, tokens = call_extraction(prompt)
                    print(f"OK ({tokens} tokens)")
                    if delay > 0:
                        time.sleep(delay)
                except json.JSONDecodeError as e:
                    print(f"ERREUR JSON: {e}")
                    result = {"entity_type": "error", "error": str(e)}
                    tokens = 0
                except Exception as e:
                    print(f"ERREUR: {e}")
                    result = {"entity_type": "error", "error": str(e)}
                    tokens = 0

            analysis = analyze_result(result)
            analysis["tokens_used"] = tokens
            page_report["prompts"][pf] = analysis

        # Afficher la comparaison pour cette page
        _print_page_comparison(page_report, prompt_files)
        all_results.append(page_report)

    # 5. Afficher le résumé global
    _print_global_summary(all_results, prompt_files)

    return all_results


# ── Affichage ───────────────────────────────────────────────

def _print_page_comparison(report, prompt_files):
    """Affiche la comparaison côte à côte pour une page."""
    prompts = report["prompts"]

    # En-têtes de colonnes
    col_width = max(22, max(len(pf) for pf in prompt_files) + 2)
    header = f"\n  {'':30s}" + "".join(f"{pf:<{col_width}s}" for pf in prompt_files)
    print(header)
    print("  " + "─" * (30 + col_width * len(prompt_files)))

    # Métriques
    rows = [
        ("Confiance", lambda a: f"{a['confidence']:.2f}"),
        ("Acteurs trouvés", lambda a: str(a["n_acteurs"])),
        ("Initiatives trouvées", lambda a: str(a["n_initiatives"])),
        ("Relations trouvées", lambda a: str(a["n_relations"])),
        ("Champs acteur remplis", lambda a: a["acteur_fields"]),
        ("Champs initiative remplis", lambda a: a["init_fields"]),
        ("Tokens", lambda a: str(a.get("tokens_used", "?"))),
    ]

    for label, getter in rows:
        line = f"  {label:30s}"
        for pf in prompt_files:
            a = prompts.get(pf, {})
            try:
                val = getter(a)
            except Exception:
                val = "—"
            line += f"{val:<{col_width}s}"
        print(line)

    # Diff entités entre baseline et variantes
    baseline = prompt_files[0]
    for variant in prompt_files[1:]:
        base_a = prompts.get(baseline, {})
        var_a = prompts.get(variant, {})

        # Diff acteurs
        diff_a = diff_entity_names(
            base_a.get("acteur_names", []),
            var_a.get("acteur_names", []),
        )
        if diff_a["added"] or diff_a["removed"]:
            print(f"\n  Diff acteurs ({baseline} → {variant}):")
            for n in diff_a["common"]:
                print(f"    [=] {n}")
            for n in diff_a["added"]:
                print(f"    [+] {n}  (ajouté par {variant})")
            for n in diff_a["removed"]:
                print(f"    [-] {n}  (absent dans {variant})")

        # Diff initiatives
        diff_i = diff_entity_names(
            base_a.get("initiative_names", []),
            var_a.get("initiative_names", []),
        )
        if diff_i["added"] or diff_i["removed"]:
            print(f"\n  Diff initiatives ({baseline} → {variant}):")
            for n in diff_i["common"]:
                print(f"    [=] {n}")
            for n in diff_i["added"]:
                print(f"    [+] {n}  (ajouté par {variant})")
            for n in diff_i["removed"]:
                print(f"    [-] {n}  (absent dans {variant})")

        # Diff relations
        base_rels = set(base_a.get("relations_detail", []))
        var_rels = set(var_a.get("relations_detail", []))
        added_rels = var_rels - base_rels
        removed_rels = base_rels - var_rels
        if added_rels or removed_rels:
            print(f"\n  Diff relations ({baseline} → {variant}):")
            for r in base_rels & var_rels:
                print(f"    [=] {r}")
            for r in added_rels:
                print(f"    [+] {r}  (ajouté par {variant})")
            for r in removed_rels:
                print(f"    [-] {r}  (absent dans {variant})")


def _print_global_summary(all_results, prompt_files):
    """Affiche le résumé global de l'évaluation."""
    col_width = max(22, max(len(pf) for pf in prompt_files) + 2)

    print(f"\n{'═' * 60}")
    print(f"  RÉSUMÉ GLOBAL — {len(all_results)} page(s)")
    print(f"{'═' * 60}")

    # Agréger les stats
    totals = {}
    for pf in prompt_files:
        totals[pf] = {
            "acteurs": 0,
            "initiatives": 0,
            "relations": 0,
            "confidence_sum": 0.0,
            "confidence_count": 0,
            "tokens": 0,
        }

    for report in all_results:
        for pf in prompt_files:
            a = report["prompts"].get(pf, {})
            t = totals[pf]
            t["acteurs"] += a.get("n_acteurs", 0)
            t["initiatives"] += a.get("n_initiatives", 0)
            t["relations"] += a.get("n_relations", 0)
            conf = a.get("confidence", 0)
            if conf and conf > 0:
                t["confidence_sum"] += conf
                t["confidence_count"] += 1
            t["tokens"] += a.get("tokens_used", 0)

    header = f"\n  {'':30s}" + "".join(f"{pf:<{col_width}s}" for pf in prompt_files)
    print(header)
    print("  " + "─" * (30 + col_width * len(prompt_files)))

    rows = [
        ("Acteurs total", lambda t: str(t["acteurs"])),
        ("Initiatives total", lambda t: str(t["initiatives"])),
        ("Relations total", lambda t: str(t["relations"])),
        (
            "Confiance moyenne",
            lambda t: f"{t['confidence_sum'] / t['confidence_count']:.2f}"
            if t["confidence_count"] > 0
            else "—",
        ),
        ("Tokens total", lambda t: f"{t['tokens']:,}"),
        ("Coût estimé", lambda t: f"${t['tokens'] * 0.000003:.4f}"),
    ]

    for label, getter in rows:
        line = f"  {label:30s}"
        for pf in prompt_files:
            try:
                val = getter(totals[pf])
            except Exception:
                val = "—"
            line += f"{val:<{col_width}s}"
        print(line)

    print()
