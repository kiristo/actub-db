-- ============================================================
-- ActUp-DB — Schéma PostgreSQL complet
-- ============================================================

CREATE EXTENSION IF NOT EXISTS vector;

-- ============================================================
-- Référentiel géographique
-- ============================================================

CREATE TABLE IF NOT EXISTS lieu (
    id              SERIAL PRIMARY KEY,
    nom             TEXT NOT NULL,
    type            TEXT NOT NULL,                   -- continent / sous_region / pays / region / ville
    parent_id       INTEGER REFERENCES lieu(id) ON DELETE SET NULL,
    code_iso        TEXT,                            -- ISO 3166-1 alpha-2 (pays), ISO 3166-2 (régions)
    latitude        REAL,
    longitude       REAL,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    CHECK (type IN ('continent', 'sous_region', 'pays', 'region', 'ville'))
);

-- Partial unique indexes pour gérer NULL parent_id (continents)
CREATE UNIQUE INDEX IF NOT EXISTS idx_lieu_unique
    ON lieu(nom, type, parent_id) WHERE parent_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS idx_lieu_unique_null
    ON lieu(nom, type) WHERE parent_id IS NULL;

CREATE TABLE IF NOT EXISTS lieu_groupe (
    lieu_id         INTEGER NOT NULL REFERENCES lieu(id) ON DELETE CASCADE,
    groupe_id       INTEGER NOT NULL REFERENCES lieu(id) ON DELETE CASCADE,
    PRIMARY KEY (lieu_id, groupe_id)
);

COMMENT ON TABLE lieu IS 'Référentiel géographique hiérarchique (continent → sous_region → pays → region → ville)';
COMMENT ON TABLE lieu_groupe IS 'Appartenances secondaires (ex: Sénégal appartient aussi au Sahel)';

-- ============================================================
-- Tables entités
-- ============================================================

CREATE TABLE IF NOT EXISTS acteur (
    id              SERIAL PRIMARY KEY,
    nom             TEXT NOT NULL,
    description     TEXT,
    type            TEXT,                           -- association / coopérative / réseau / fondation / mouvement / institution / bailleur
    statut          TEXT DEFAULT 'inconnu',         -- actif / inactif / inconnu
    site_web        TEXT,
    contact         TEXT,
    date_creation   DATE,
    data            JSONB DEFAULT '{}',             -- tags, métadonnées variables
    embedding       VECTOR(1024),                   -- Voyage-3 (1024 dim)
    source_url      TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS initiative (
    id              SERIAL PRIMARY KEY,
    nom             TEXT NOT NULL,
    description     TEXT,
    acteur_id       INTEGER REFERENCES acteur(id) ON DELETE SET NULL,
    statut          TEXT DEFAULT 'inconnu',         -- actif / terminé / en_pause / inconnu
    date_debut      DATE,
    date_fin        DATE,
    beneficiaires   TEXT,
    budget          TEXT,
    data            JSONB DEFAULT '{}',
    embedding       VECTOR(1024),                   -- Voyage-3 (1024 dim)
    source_url      TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- Table implantation (jonction entité ↔ lieu)
-- ============================================================

CREATE TABLE IF NOT EXISTS implantation (
    id              SERIAL PRIMARY KEY,
    entity_type     TEXT NOT NULL,                   -- 'acteur' | 'initiative'
    entity_id       INTEGER NOT NULL,
    lieu_id         INTEGER NOT NULL REFERENCES lieu(id) ON DELETE CASCADE,
    role            TEXT NOT NULL,                   -- 'siege' | 'bureau' | 'intervention'
    precision       TEXT,                            -- détail optionnel (ex: "bureau régional", "zone pilote")
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    CHECK (entity_type IN ('acteur', 'initiative')),
    CHECK (role IN ('siege', 'bureau', 'intervention')),
    UNIQUE (entity_type, entity_id, lieu_id, role)
);

COMMENT ON TABLE implantation IS 'Relie acteurs et initiatives à leurs lieux (siège, bureau, zone d''intervention)';

-- ============================================================
-- Table relations
-- ============================================================

CREATE TABLE IF NOT EXISTS relation (
    id              SERIAL PRIMARY KEY,
    source_type     TEXT NOT NULL,                   -- 'acteur' | 'initiative'
    source_id       INTEGER NOT NULL,
    target_type     TEXT NOT NULL,                   -- 'acteur' | 'initiative'
    target_id       INTEGER NOT NULL,
    type_lien       TEXT NOT NULL,                   -- partenaire / financeur / porteur / membre_reseau / beneficiaire / issu_de / complementaire / similaire / tutelle / sous_traitant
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

-- ============================================================
-- Tables pipeline
-- ============================================================

CREATE TABLE IF NOT EXISTS source (
    id              SERIAL PRIMARY KEY,
    url             TEXT UNIQUE NOT NULL,
    domain          TEXT,
    is_seed         BOOLEAN DEFAULT FALSE,
    discovered_via  TEXT,                            -- 'manual' / 'search:query_id:42' / 'crawl:source_id:7'
    status          TEXT DEFAULT 'pending',          -- pending / queued / scraped / failed / excluded / candidate
    priority        INTEGER DEFAULT 0,
    max_depth       INTEGER DEFAULT 2,
    notes           TEXT,
    scrape_count    INTEGER DEFAULT 0,
    last_scraped_at TIMESTAMPTZ,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS search_query (
    id              SERIAL PRIMARY KEY,
    query           TEXT NOT NULL,
    category        TEXT,
    active          BOOLEAN DEFAULT TRUE,
    results_found   INTEGER DEFAULT 0,
    run_count       INTEGER DEFAULT 0,
    last_run_at     TIMESTAMPTZ,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS scrape_run (
    id              SERIAL PRIMARY KEY,
    started_at      TIMESTAMPTZ DEFAULT NOW(),
    finished_at     TIMESTAMPTZ,
    status          TEXT DEFAULT 'running',          -- running / completed / stopped / failed
    stop_reason     TEXT,
    config          JSONB,
    stats           JSONB,
    pages_scraped   INTEGER DEFAULT 0,
    pages_extracted INTEGER DEFAULT 0,
    pages_inserted  INTEGER DEFAULT 0,
    pages_failed    INTEGER DEFAULT 0,
    tokens_used     INTEGER DEFAULT 0,
    api_calls       INTEGER DEFAULT 0,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS scrape_page (
    id              SERIAL PRIMARY KEY,
    run_id          INTEGER REFERENCES scrape_run(id) ON DELETE SET NULL,
    source_id       INTEGER REFERENCES source(id) ON DELETE SET NULL,
    url             TEXT NOT NULL,
    http_status     INTEGER,
    content_length  INTEGER,
    content_hash    TEXT,                            -- SHA256 pour déduplication
    raw_text        TEXT,                            -- texte nettoyé (v1 compat)
    markdown_content TEXT,                           -- Markdown Firecrawl (étape 2)
    extracted       JSONB,                           -- JSON structuré extrait par Claude
    confidence      REAL,
    entity_type     TEXT,                            -- acteur / initiative / both / none
    inserted_id     JSONB,                           -- {"acteur": [id], "initiative": [id]}
    status          TEXT DEFAULT 'pending',          -- pending / extracted / inserted / rejected / duplicate / error
    review_note     TEXT,
    error           TEXT,
    tokens_used     INTEGER DEFAULT 0,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS chunk (
    id              SERIAL PRIMARY KEY,
    scrape_page_id  INTEGER REFERENCES scrape_page(id) ON DELETE CASCADE,
    content         TEXT NOT NULL,
    embedding       VECTOR(1024),                   -- Voyage-3 (1024 dim)
    metadata        JSONB DEFAULT '{}',
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ============================================================
-- Index vectoriels (HNSW)
-- ============================================================

CREATE INDEX IF NOT EXISTS idx_acteur_embedding ON acteur USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS idx_initiative_embedding ON initiative USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS idx_chunk_embedding ON chunk USING hnsw (embedding vector_cosine_ops);

-- ============================================================
-- Index classiques
-- ============================================================

CREATE INDEX IF NOT EXISTS idx_lieu_type ON lieu(type);
CREATE INDEX IF NOT EXISTS idx_lieu_parent ON lieu(parent_id);
CREATE INDEX IF NOT EXISTS idx_lieu_code_iso ON lieu(code_iso) WHERE code_iso IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_implantation_entity ON implantation(entity_type, entity_id);
CREATE INDEX IF NOT EXISTS idx_implantation_lieu ON implantation(lieu_id);
CREATE INDEX IF NOT EXISTS idx_implantation_role ON implantation(role);
CREATE INDEX IF NOT EXISTS idx_acteur_type ON acteur(type);
CREATE INDEX IF NOT EXISTS idx_initiative_acteur ON initiative(acteur_id);
CREATE INDEX IF NOT EXISTS idx_source_status ON source(status);
CREATE INDEX IF NOT EXISTS idx_source_domain ON source(domain);
CREATE INDEX IF NOT EXISTS idx_source_seed ON source(is_seed) WHERE is_seed = TRUE;
CREATE INDEX IF NOT EXISTS idx_scrape_page_status ON scrape_page(status);
CREATE INDEX IF NOT EXISTS idx_scrape_page_run ON scrape_page(run_id);
CREATE INDEX IF NOT EXISTS idx_scrape_page_hash ON scrape_page(content_hash);
CREATE INDEX IF NOT EXISTS idx_scrape_run_status ON scrape_run(status);

-- ============================================================
-- Index JSONB (GIN)
-- ============================================================

CREATE INDEX IF NOT EXISTS idx_acteur_data ON acteur USING gin(data);
CREATE INDEX IF NOT EXISTS idx_initiative_data ON initiative USING gin(data);

-- ============================================================
-- Trigger updated_at automatique
-- ============================================================

CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'trg_acteur_updated_at') THEN
        CREATE TRIGGER trg_acteur_updated_at BEFORE UPDATE ON acteur FOR EACH ROW EXECUTE FUNCTION update_updated_at();
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgname = 'trg_initiative_updated_at') THEN
        CREATE TRIGGER trg_initiative_updated_at BEFORE UPDATE ON initiative FOR EACH ROW EXECUTE FUNCTION update_updated_at();
    END IF;
END $$;
