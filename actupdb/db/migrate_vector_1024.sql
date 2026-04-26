-- Migration : VECTOR(1536) → VECTOR(1024) pour Voyage-3
-- À exécuter une seule fois sur la BDD existante

-- Les colonnes embedding sont vides pour l'instant, donc on peut
-- simplement les supprimer et les recréer avec la bonne dimension.

ALTER TABLE acteur DROP COLUMN IF EXISTS embedding;
ALTER TABLE acteur ADD COLUMN embedding VECTOR(1024);

ALTER TABLE initiative DROP COLUMN IF EXISTS embedding;
ALTER TABLE initiative ADD COLUMN embedding VECTOR(1024);

ALTER TABLE chunk DROP COLUMN IF EXISTS embedding;
ALTER TABLE chunk ADD COLUMN embedding VECTOR(1024);

-- Recréer les index HNSW
DROP INDEX IF EXISTS idx_acteur_embedding;
DROP INDEX IF EXISTS idx_initiative_embedding;
DROP INDEX IF EXISTS idx_chunk_embedding;

CREATE INDEX idx_acteur_embedding ON acteur USING hnsw (embedding vector_cosine_ops);
CREATE INDEX idx_initiative_embedding ON initiative USING hnsw (embedding vector_cosine_ops);
CREATE INDEX idx_chunk_embedding ON chunk USING hnsw (embedding vector_cosine_ops);
