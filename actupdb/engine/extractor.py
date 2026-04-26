"""
ActUp-DB — Extracteur de données via Claude API
Lit le prompt externe, les schémas JSON, appelle Claude, parse la réponse.
"""
import json
import logging
from pathlib import Path
from datetime import datetime

import anthropic

from config import ANTHROPIC_API_KEY, CLAUDE_MODEL, CLAUDE_MAX_TOKENS, SCHEMAS_DIR, BASE_DIR

logger = logging.getLogger("actupdb.extractor")

PROMPTS_DIR = BASE_DIR / "prompts"


def load_schema(entity_type):
    """Charge un schéma JSON depuis le dossier schemas/."""
    schema_path = SCHEMAS_DIR / f"{entity_type}.schema.json"
    if not schema_path.exists():
        raise FileNotFoundError(f"Schema not found: {schema_path}")
    return json.loads(schema_path.read_text(encoding="utf-8"))


def schema_to_prompt_description(schema):
    """Convertit un schéma JSON en description lisible pour le prompt."""
    lines = [f"### {schema['title']}", schema.get("description", ""), "", "Champs à extraire :"]

    def describe_fields(fields, indent=0):
        for name, spec in fields.items():
            if spec.get("auto"):
                continue
            prefix = "  " * indent
            required = " (OBLIGATOIRE)" if spec.get("required") else ""
            hint = f" — {spec['hint']}" if spec.get("hint") else ""
            type_str = spec.get("type", "string")
            if type_str == "enum":
                type_str = f"enum parmi : {spec.get('values', [])}"
            lines.append(f"{prefix}- **{name}** [{type_str}]{required}{hint}")
            if spec.get("type") == "object" and "fields" in spec:
                describe_fields(spec["fields"], indent + 1)

    describe_fields(schema["fields"])

    # Ajouter les exemples si présents
    if "examples" in schema:
        lines.append("")
        lines.append("Exemples :")
        for ex_name, ex_data in schema["examples"].items():
            desc = ex_data.get("description", ex_name)
            lines.append(f"  - {desc}")

    return "\n".join(lines)


def load_prompt_template(filename="extraction.md"):
    """Charge un template de prompt depuis le dossier prompts/."""
    prompt_path = PROMPTS_DIR / filename
    if not prompt_path.exists():
        raise FileNotFoundError(
            f"Prompt template not found: {prompt_path}\n"
            f"Créez le fichier prompts/{filename}"
        )
    return prompt_path.read_text(encoding="utf-8")


def _build_content_note(is_markdown, multi_page=False):
    """Génère la note contextuelle sur le format du contenu."""
    if not is_markdown:
        return ""
    if multi_page:
        return (
            "\n> **Note** : Les contenus ci-dessous sont au format Markdown structuré. "
            "La hiérarchie des titres reflète la structure originale de chaque page."
        )
    return (
        "\n> **Note** : Le contenu ci-dessous est au format Markdown structuré "
        "(converti depuis la page web). La hiérarchie des titres et la mise en forme "
        "reflètent la structure originale de la page."
    )


def _load_schemas_desc():
    """Charge les 3 schémas et retourne leurs descriptions lisibles."""
    return (
        schema_to_prompt_description(load_schema("acteur")),
        schema_to_prompt_description(load_schema("initiative")),
        schema_to_prompt_description(load_schema("relation")),
    )


def build_extraction_prompt(page_text, page_url, page_title=None, is_markdown=False):
    """Construit le prompt d'extraction en mode PAGE (une seule page)."""
    acteur_desc, initiative_desc, relation_desc = _load_schemas_desc()

    template = load_prompt_template()
    prompt = template.format(
        acteur_schema=acteur_desc,
        initiative_schema=initiative_desc,
        relation_schema=relation_desc,
        content_note=_build_content_note(is_markdown),
        # Mode page
        mode_intro="Tu reçois le contenu d'**une page web** à analyser.",
        mode_consolidation="",
        mode_extra_rules="",
        mode_response_extra="",
        source_section=(
            f"## Page à analyser\n\n"
            f"**URL** : {page_url}\n"
            f"**Titre** : {page_title or 'N/A'}\n\n"
            f"**Contenu** :\n{page_text}"
        ),
    )

    return prompt


def build_domain_prompt(consolidated_text, domain, page_count, is_markdown=False):
    """Construit le prompt d'extraction en mode DOMAINE (multi-pages)."""
    acteur_desc, initiative_desc, relation_desc = _load_schemas_desc()

    consolidation_section = (
        "### Consolidation multi-pages\n\n"
        "Tu as plusieurs pages du même site. Applique ces règles :\n"
        "- **Un seul acteur par organisation** : si une même organisation apparaît sur "
        "plusieurs pages, crée UNE SEULE fiche en fusionnant les informations\n"
        "- **Croise les informations** : la page d'accueil donne le nom et le pays, "
        "la page \"À propos\" donne l'année de création, la page \"Projets\" donne les initiatives\n"
        "- **Remplis `data.description`** en synthétisant ce que disent les différentes pages\n"
        "- Si plusieurs pages mentionnent le même projet avec des détails complémentaires, "
        "fusionne-les en une seule initiative"
    )

    template = load_prompt_template()
    prompt = template.format(
        acteur_schema=acteur_desc,
        initiative_schema=initiative_desc,
        relation_schema=relation_desc,
        content_note=_build_content_note(is_markdown, multi_page=True),
        # Mode domaine
        mode_intro=(
            f"Tu reçois le contenu de **{page_count} pages d'un même site web** "
            f"(domaine : `{domain}`). Ton objectif est de produire une extraction "
            f"**consolidée** : une seule fiche par acteur et par initiative, en croisant "
            f"les informations de toutes les pages."
        ),
        mode_consolidation=consolidation_section,
        mode_extra_rules=(
            "7. **Fusionne** les informations de toutes les pages — pas de doublons d'entités"
        ),
        mode_response_extra=(
            f'  "domain": "{domain}",\n'
            f'  "pages_analyzed": {page_count},\n'
        ),
        source_section=f"## Pages du domaine {domain}\n\n{consolidated_text}",
    )

    return prompt


def extract_from_page(page_text, page_url, page_title=None, is_markdown=False):
    """Appelle Claude API pour extraire les données structurées d'une page.

    Args:
        page_text: contenu texte ou markdown de la page
        page_url: URL source
        page_title: titre de la page (optionnel)
        is_markdown: True si le contenu est du Markdown Firecrawl

    Returns:
        tuple: (result_dict, tokens_used)
    """
    if not ANTHROPIC_API_KEY:
        raise ValueError("ANTHROPIC_API_KEY non configurée. Définir la variable d'environnement.")

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    prompt = build_extraction_prompt(page_text, page_url, page_title, is_markdown=is_markdown)

    try:
        response = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=CLAUDE_MAX_TOKENS,
            messages=[{"role": "user", "content": prompt}],
            system="Tu es un assistant qui retourne UNIQUEMENT du JSON valide, sans commentaire ni markdown. Pas de ```json```, juste le JSON brut.",
        )

        tokens_used = response.usage.input_tokens + response.usage.output_tokens

        raw_text = response.content[0].text.strip()

        # Nettoyer si Claude a quand même mis des backticks
        if raw_text.startswith("```"):
            raw_text = raw_text.split("\n", 1)[1] if "\n" in raw_text else raw_text[3:]
        if raw_text.endswith("```"):
            raw_text = raw_text[:-3]
        raw_text = raw_text.strip()

        result = json.loads(raw_text)

        # Ajouter les métadonnées source
        now = datetime.now().strftime("%Y-%m-%d")
        for acteur in result.get("acteurs", []):
            data = acteur.get("data", {})
            data.setdefault("sources", [])
            data["sources"].append({"url": page_url, "date": now, "fiabilite": 3})
            acteur["data"] = data

        for initiative in result.get("initiatives", []):
            data = initiative.get("data", {})
            data.setdefault("sources", [])
            data["sources"].append({"url": page_url, "date": now, "fiabilite": 3})
            initiative["data"] = data

        # Log avec le nombre de relations trouvées
        n_rels = len(result.get("relations", []))
        logger.info(
            f"Extracted from {page_url}: type={result.get('entity_type')}, "
            f"confidence={result.get('confidence')}, "
            f"relations={n_rels}, tokens={tokens_used}"
        )
        return result, tokens_used

    except json.JSONDecodeError as e:
        logger.error(f"JSON parse error from Claude response: {e}\nRaw: {raw_text[:500]}")
        return {"entity_type": "error", "error": f"JSON parse error: {e}"}, tokens_used
    except anthropic.APIError as e:
        logger.error(f"Claude API error: {e}")
        return {"entity_type": "error", "error": str(e)}, 0
    except Exception as e:
        logger.error(f"Extraction error: {e}")
        return {"entity_type": "error", "error": str(e)}, 0


def extract_from_domain(consolidated_text, domain, page_count, is_markdown=False):
    """Extrait les données structurées d'un domaine entier (multi-pages).

    Args:
        consolidated_text: contenu concaténé de toutes les pages du domaine
        domain: nom de domaine (ex: "ong-example.org")
        page_count: nombre de pages analysées
        is_markdown: True si le contenu est en Markdown

    Returns:
        tuple: (result_dict, tokens_used)
    """
    if not ANTHROPIC_API_KEY:
        raise ValueError("ANTHROPIC_API_KEY non configurée.")

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    prompt = build_domain_prompt(consolidated_text, domain, page_count, is_markdown)

    try:
        response = client.messages.create(
            model=CLAUDE_MODEL,
            max_tokens=CLAUDE_MAX_TOKENS,
            messages=[{"role": "user", "content": prompt}],
            system="Tu es un assistant qui retourne UNIQUEMENT du JSON valide, sans commentaire ni markdown. Pas de ```json```, juste le JSON brut.",
        )

        tokens_used = response.usage.input_tokens + response.usage.output_tokens
        raw_text = response.content[0].text.strip()

        if raw_text.startswith("```"):
            raw_text = raw_text.split("\n", 1)[1] if "\n" in raw_text else raw_text[3:]
        if raw_text.endswith("```"):
            raw_text = raw_text[:-3]
        raw_text = raw_text.strip()

        result = json.loads(raw_text)

        # Ajouter les métadonnées source
        now = datetime.now().strftime("%Y-%m-%d")
        source_url = f"https://{domain}"
        for acteur in result.get("acteurs", []):
            data = acteur.get("data", {})
            data.setdefault("sources", [])
            data["sources"].append({"url": source_url, "date": now, "fiabilite": 3})
            acteur["data"] = data

        for initiative in result.get("initiatives", []):
            data = initiative.get("data", {})
            data.setdefault("sources", [])
            data["sources"].append({"url": source_url, "date": now, "fiabilite": 3})
            initiative["data"] = data

        n_rels = len(result.get("relations", []))
        logger.info(
            f"Domain extraction for {domain}: type={result.get('entity_type')}, "
            f"confidence={result.get('confidence')}, "
            f"acteurs={len(result.get('acteurs', []))}, "
            f"initiatives={len(result.get('initiatives', []))}, "
            f"relations={n_rels}, tokens={tokens_used}"
        )
        return result, tokens_used

    except json.JSONDecodeError as e:
        logger.error(f"JSON parse error from domain extraction: {e}\nRaw: {raw_text[:500]}")
        return {"entity_type": "error", "error": f"JSON parse error: {e}"}, tokens_used
    except anthropic.APIError as e:
        logger.error(f"Claude API error: {e}")
        return {"entity_type": "error", "error": str(e)}, 0
    except Exception as e:
        logger.error(f"Domain extraction error: {e}")
        return {"entity_type": "error", "error": str(e)}, 0
