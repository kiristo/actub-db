-- Migration : relation polymorphe (acteur↔acteur, acteur↔initiative, initiative↔initiative)
-- À exécuter une seule fois sur la BDD existante

-- 1. Sauvegarder les relations existantes
CREATE TEMP TABLE _old_relations AS SELECT * FROM relation;

-- 2. Supprimer l'ancienne table
DROP TABLE IF EXISTS relation CASCADE;

-- 3. Créer la nouvelle table polymorphe
CREATE TABLE relation (
    id              SERIAL PRIMARY KEY,
    source_type     TEXT NOT NULL,
    source_id       INTEGER NOT NULL,
    target_type     TEXT NOT NULL,
    target_id       INTEGER NOT NULL,
    type_lien       TEXT NOT NULL,
    role_source     TEXT,
    role_target     TEXT,
    intensite       INTEGER CHECK(intensite BETWEEN 1 AND 5),
    note            TEXT,
    source_url      TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    CHECK (source_type IN ('acteur', 'initiative')),
    CHECK (target_type IN ('acteur', 'initiative')),
    UNIQUE (source_type, source_id, target_type, target_id, type_lien)
);

-- 4. Migrer les anciennes relations acteur↔acteur
INSERT INTO relation (source_type, source_id, target_type, target_id, type_lien, intensite, note, source_url, created_at)
SELECT 'acteur', acteur_a, 'acteur', acteur_b, type_lien, intensite, note, source_url, created_at
FROM _old_relations;

-- 5. Index
CREATE INDEX idx_relation_source ON relation(source_type, source_id);
CREATE INDEX idx_relation_target ON relation(target_type, target_id);
CREATE INDEX idx_relation_type ON relation(type_lien);

DROP TABLE _old_relations;
