"""
ActUp-DB — Embeddings via Voyage AI
Génère des vecteurs pour la déduplication et la recherche sémantique.

Prérequis : pip install voyageai
"""
import logging
import re

from config import VOYAGE_API_KEY, EMBEDDING_DEFAULTS

logger = logging.getLogger("actupdb.embeddings")


def is_available():
    """Vérifie si l'API Voyage est configurée."""
    return bool(VOYAGE_API_KEY)


def _get_client():
    """Crée un client Voyage AI."""
    if not VOYAGE_API_KEY:
        raise ValueError("VOYAGE_API_KEY non configurée.")
    import voyageai
    return voyageai.Client(api_key=VOYAGE_API_KEY)


# ── Génération d'embeddings ────────────────────────────────


def embed_text(text, input_type="document"):
    """Génère un embedding pour un seul texte.

    Args:
        text: texte à vectoriser
        input_type: "document" pour le stockage, "query" pour la recherche

    Returns:
        list[float]: vecteur de dimension 1024
    """
    client = _get_client()
    model = EMBEDDING_DEFAULTS["model"]

    result = client.embed(
        texts=[text],
        model=model,
        input_type=input_type,
    )
    return result.embeddings[0]


def embed_batch(texts, input_type="document"):
    """Génère des embeddings pour un batch de textes.

    Args:
        texts: liste de textes
        input_type: "document" pour le stockage, "query" pour la recherche

    Returns:
        list[list[float]]: liste de vecteurs
    """
    if not texts:
        return []

    client = _get_client()
    model = EMBEDDING_DEFAULTS["model"]
    batch_size = EMBEDDING_DEFAULTS["batch_size"]

    all_embeddings = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]
        result = client.embed(
            texts=batch,
            model=model,
            input_type=input_type,
        )
        all_embeddings.extend(result.embeddings)

    return all_embeddings


# ── Chunking de texte ──────────────────────────────────────


def _estimate_tokens(text):
    """Estimation grossière du nombre de tokens (≈ 4 chars/token pour le français)."""
    return len(text) // 4


def chunk_text(text, chunk_size=None, overlap=None):
    """Découpe un texte en chunks de taille contrôlée.

    Respecte les limites de paragraphes et phrases quand possible.

    Args:
        text: texte à découper
        chunk_size: taille cible en tokens (défaut: config)
        overlap: chevauchement en tokens (défaut: config)

    Returns:
        list[str]: liste de chunks
    """
    if not text or not text.strip():
        return []

    chunk_size = chunk_size or EMBEDDING_DEFAULTS["chunk_size_tokens"]
    overlap = overlap or EMBEDDING_DEFAULTS["chunk_overlap_tokens"]

    # Taille en caractères (approximation 4 chars/token)
    chunk_chars = chunk_size * 4
    overlap_chars = overlap * 4

    # Découper d'abord en paragraphes
    paragraphs = re.split(r'\n\s*\n', text.strip())

    chunks = []
    current_chunk = ""

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        # Si le paragraphe seul dépasse la taille, le découper en phrases
        if len(para) > chunk_chars:
            # Flush le chunk en cours
            if current_chunk:
                chunks.append(current_chunk.strip())
                current_chunk = ""

            sentences = re.split(r'(?<=[.!?])\s+', para)
            for sentence in sentences:
                if len(current_chunk) + len(sentence) > chunk_chars and current_chunk:
                    chunks.append(current_chunk.strip())
                    # Overlap : garder la fin du chunk précédent
                    if overlap_chars > 0 and len(current_chunk) > overlap_chars:
                        current_chunk = current_chunk[-overlap_chars:] + " " + sentence
                    else:
                        current_chunk = sentence
                else:
                    current_chunk += (" " if current_chunk else "") + sentence
        else:
            # Ajouter le paragraphe au chunk courant
            if len(current_chunk) + len(para) > chunk_chars and current_chunk:
                chunks.append(current_chunk.strip())
                # Overlap
                if overlap_chars > 0 and len(current_chunk) > overlap_chars:
                    current_chunk = current_chunk[-overlap_chars:] + "\n\n" + para
                else:
                    current_chunk = para
            else:
                current_chunk += ("\n\n" if current_chunk else "") + para

    # Dernier chunk
    if current_chunk.strip():
        chunks.append(current_chunk.strip())

    # Filtrer les chunks trop petits (< 50 chars ≈ 12 tokens)
    chunks = [c for c in chunks if len(c) >= 50]

    logger.debug(f"Chunked text ({len(text)} chars) into {len(chunks)} chunks")
    return chunks


# ── Fonctions métier ───────────────────────────────────────


def embed_entity(entity_type, data):
    """Génère un embedding pour un acteur ou une initiative.

    Construit un texte représentatif à partir des champs clés.

    Args:
        entity_type: "acteur" ou "initiative"
        data: dict avec les champs de l'entité

    Returns:
        list[float]: vecteur embedding, ou None si pas assez de contenu
    """
    parts = []

    nom = data.get("nom", "")
    if nom:
        parts.append(nom)

    description = data.get("description") or data.get("data", {}).get("description")
    if description:
        parts.append(description)

    # Géographie via lieux (nouveau modèle normalisé)
    lieux = data.get("lieux", [])
    if lieux:
        lieux_labels = [l.get("nom", "") for l in lieux if l.get("nom")]
        if lieux_labels:
            parts.append(f"Lieux: {', '.join(lieux_labels)}")

    if entity_type == "acteur":
        type_ = data.get("type")
        if type_:
            parts.append(f"Type: {type_}")
        tags = data.get("data", {}).get("tags_thematique", [])
        if tags:
            parts.append(f"Thématiques: {', '.join(tags)}")

    elif entity_type == "initiative":
        beneficiaires = data.get("beneficiaires") or data.get("data", {}).get("beneficiaires")
        if beneficiaires:
            parts.append(f"Bénéficiaires: {beneficiaires}")
        tags = data.get("data", {}).get("tags_thematique", [])
        if tags:
            parts.append(f"Thématiques: {', '.join(tags)}")
        zone = data.get("data", {}).get("zone_intervention")
        if zone:
            parts.append(f"Zone: {zone}")

    text = "\n".join(parts)
    if len(text) < 20:
        logger.warning(f"Pas assez de contenu pour embedding {entity_type}: '{nom}'")
        return None

    return embed_text(text, input_type="document")


def embed_and_chunk_page(page_text, scrape_page_id=None):
    """Chunk une page et génère les embeddings pour chaque chunk.

    Args:
        page_text: contenu texte/markdown de la page
        scrape_page_id: ID de la scrape_page (pour les métadonnées)

    Returns:
        list[dict]: [{"content": str, "embedding": list, "metadata": dict}, ...]
    """
    chunks = chunk_text(page_text)
    if not chunks:
        return []

    embeddings = embed_batch(chunks, input_type="document")

    results = []
    for i, (chunk, emb) in enumerate(zip(chunks, embeddings)):
        results.append({
            "content": chunk,
            "embedding": emb,
            "metadata": {
                "scrape_page_id": scrape_page_id,
                "chunk_index": i,
                "chunk_total": len(chunks),
                "char_count": len(chunk),
            },
        })

    logger.info(f"Page chunked: {len(chunks)} chunks, embeddings generated")
    return results
