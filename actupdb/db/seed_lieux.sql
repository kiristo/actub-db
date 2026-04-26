-- ============================================================
-- ActUp-DB — Référentiel géographique (seed)
-- Hiérarchie : continent → sous_region → pays
-- + quelques régions et villes d'exemple
-- + appartenances secondaires (lieu_groupe)
-- ============================================================

-- ── CONTINENTS ──────────────────────────────────────────────

INSERT INTO lieu (nom, type, code_iso) VALUES
    ('Afrique',          'continent', 'AF'),
    ('Asie',             'continent', 'AS'),
    ('Europe',           'continent', 'EU'),
    ('Amérique du Nord', 'continent', 'NA'),
    ('Amérique latine',  'continent', 'LA'),
    ('Océanie',          'continent', 'OC')
ON CONFLICT (nom, type) WHERE parent_id IS NULL DO NOTHING;

-- ── SOUS-RÉGIONS AFRIQUE ────────────────────────────────────

INSERT INTO lieu (nom, type, parent_id, code_iso) VALUES
    ('Afrique de l''Ouest',    'sous_region', (SELECT id FROM lieu WHERE nom='Afrique' AND type='continent'), '011'),
    ('Afrique centrale',       'sous_region', (SELECT id FROM lieu WHERE nom='Afrique' AND type='continent'), '017'),
    ('Afrique de l''Est',      'sous_region', (SELECT id FROM lieu WHERE nom='Afrique' AND type='continent'), '014'),
    ('Afrique australe',       'sous_region', (SELECT id FROM lieu WHERE nom='Afrique' AND type='continent'), '018'),
    ('Afrique du Nord',        'sous_region', (SELECT id FROM lieu WHERE nom='Afrique' AND type='continent'), '015'),
    ('Sahel',                  'sous_region', (SELECT id FROM lieu WHERE nom='Afrique' AND type='continent'), NULL),
    ('Corne de l''Afrique',    'sous_region', (SELECT id FROM lieu WHERE nom='Afrique' AND type='continent'), NULL),
    ('Grands Lacs',            'sous_region', (SELECT id FROM lieu WHERE nom='Afrique' AND type='continent'), NULL),
    ('Bassin du Congo',        'sous_region', (SELECT id FROM lieu WHERE nom='Afrique' AND type='continent'), NULL),
    ('Océan Indien',           'sous_region', (SELECT id FROM lieu WHERE nom='Afrique' AND type='continent'), NULL)
ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO NOTHING;

-- ── SOUS-RÉGIONS ASIE ───────────────────────────────────────

INSERT INTO lieu (nom, type, parent_id, code_iso) VALUES
    ('Asie du Sud',            'sous_region', (SELECT id FROM lieu WHERE nom='Asie' AND type='continent'), '034'),
    ('Asie du Sud-Est',        'sous_region', (SELECT id FROM lieu WHERE nom='Asie' AND type='continent'), '035'),
    ('Asie de l''Est',         'sous_region', (SELECT id FROM lieu WHERE nom='Asie' AND type='continent'), '030'),
    ('Asie centrale',          'sous_region', (SELECT id FROM lieu WHERE nom='Asie' AND type='continent'), '143'),
    ('Asie de l''Ouest',       'sous_region', (SELECT id FROM lieu WHERE nom='Asie' AND type='continent'), '145'),
    ('Grand Mékong',           'sous_region', (SELECT id FROM lieu WHERE nom='Asie' AND type='continent'), NULL)
ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO NOTHING;

-- ── SOUS-RÉGIONS AMÉRIQUE LATINE ────────────────────────────

INSERT INTO lieu (nom, type, parent_id, code_iso) VALUES
    ('Caraïbes',               'sous_region', (SELECT id FROM lieu WHERE nom='Amérique latine' AND type='continent'), '029'),
    ('Amérique centrale',      'sous_region', (SELECT id FROM lieu WHERE nom='Amérique latine' AND type='continent'), '013'),
    ('Amérique du Sud',        'sous_region', (SELECT id FROM lieu WHERE nom='Amérique latine' AND type='continent'), '005'),
    ('Région andine',          'sous_region', (SELECT id FROM lieu WHERE nom='Amérique latine' AND type='continent'), NULL)
ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO NOTHING;

-- ── SOUS-RÉGIONS OCÉANIE ────────────────────────────────────

INSERT INTO lieu (nom, type, parent_id, code_iso) VALUES
    ('Mélanésie',              'sous_region', (SELECT id FROM lieu WHERE nom='Océanie' AND type='continent'), '054'),
    ('Polynésie',              'sous_region', (SELECT id FROM lieu WHERE nom='Océanie' AND type='continent'), '061'),
    ('Micronésie',             'sous_region', (SELECT id FROM lieu WHERE nom='Océanie' AND type='continent'), '057')
ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO NOTHING;

-- ══════════════════════════════════════════════════════════════
-- PAYS — Afrique de l'Ouest
-- ══════════════════════════════════════════════════════════════

INSERT INTO lieu (nom, type, parent_id, code_iso, latitude, longitude) VALUES
    ('Bénin',          'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Ouest' AND type='sous_region'), 'BJ', 9.31, 2.32),
    ('Burkina Faso',   'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Ouest' AND type='sous_region'), 'BF', 12.36, -1.52),
    ('Cap-Vert',       'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Ouest' AND type='sous_region'), 'CV', 15.12, -23.63),
    ('Côte d''Ivoire', 'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Ouest' AND type='sous_region'), 'CI', 7.54, -5.55),
    ('Gambie',         'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Ouest' AND type='sous_region'), 'GM', 13.44, -15.31),
    ('Ghana',          'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Ouest' AND type='sous_region'), 'GH', 7.95, -1.02),
    ('Guinée',         'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Ouest' AND type='sous_region'), 'GN', 9.95, -9.70),
    ('Guinée-Bissau',  'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Ouest' AND type='sous_region'), 'GW', 11.80, -15.18),
    ('Liberia',        'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Ouest' AND type='sous_region'), 'LR', 6.43, -9.43),
    ('Mali',           'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Ouest' AND type='sous_region'), 'ML', 17.57, -4.00),
    ('Mauritanie',     'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Ouest' AND type='sous_region'), 'MR', 21.01, -10.94),
    ('Niger',          'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Ouest' AND type='sous_region'), 'NE', 17.61, 8.08),
    ('Nigeria',        'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Ouest' AND type='sous_region'), 'NG', 9.08, 7.49),
    ('Sénégal',        'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Ouest' AND type='sous_region'), 'SN', 14.50, -14.45),
    ('Sierra Leone',   'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Ouest' AND type='sous_region'), 'SL', 8.46, -11.78),
    ('Togo',           'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Ouest' AND type='sous_region'), 'TG', 8.62, 0.82)
ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO NOTHING;

-- ══════════════════════════════════════════════════════════════
-- PAYS — Afrique centrale
-- ══════════════════════════════════════════════════════════════

INSERT INTO lieu (nom, type, parent_id, code_iso, latitude, longitude) VALUES
    ('Cameroun',                       'pays', (SELECT id FROM lieu WHERE nom='Afrique centrale' AND type='sous_region'), 'CM', 7.37, 12.35),
    ('République centrafricaine',      'pays', (SELECT id FROM lieu WHERE nom='Afrique centrale' AND type='sous_region'), 'CF', 6.61, 20.94),
    ('Tchad',                          'pays', (SELECT id FROM lieu WHERE nom='Afrique centrale' AND type='sous_region'), 'TD', 15.45, 18.73),
    ('République du Congo',            'pays', (SELECT id FROM lieu WHERE nom='Afrique centrale' AND type='sous_region'), 'CG', -4.27, 15.28),
    ('République démocratique du Congo','pays', (SELECT id FROM lieu WHERE nom='Afrique centrale' AND type='sous_region'), 'CD', -4.04, 21.76),
    ('Gabon',                          'pays', (SELECT id FROM lieu WHERE nom='Afrique centrale' AND type='sous_region'), 'GA', -0.80, 11.61),
    ('Guinée équatoriale',             'pays', (SELECT id FROM lieu WHERE nom='Afrique centrale' AND type='sous_region'), 'GQ', 1.65, 10.27),
    ('São Tomé-et-Príncipe',           'pays', (SELECT id FROM lieu WHERE nom='Afrique centrale' AND type='sous_region'), 'ST', 0.19, 6.61)
ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO NOTHING;

-- ══════════════════════════════════════════════════════════════
-- PAYS — Afrique de l'Est
-- ══════════════════════════════════════════════════════════════

INSERT INTO lieu (nom, type, parent_id, code_iso, latitude, longitude) VALUES
    ('Burundi',        'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Est' AND type='sous_region'), 'BI', -3.37, 29.92),
    ('Comores',        'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Est' AND type='sous_region'), 'KM', -11.88, 43.87),
    ('Djibouti',       'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Est' AND type='sous_region'), 'DJ', 11.83, 42.59),
    ('Érythrée',       'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Est' AND type='sous_region'), 'ER', 15.18, 39.78),
    ('Éthiopie',       'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Est' AND type='sous_region'), 'ET', 9.14, 40.49),
    ('Kenya',          'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Est' AND type='sous_region'), 'KE', -0.02, 37.91),
    ('Madagascar',     'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Est' AND type='sous_region'), 'MG', -18.77, 46.87),
    ('Malawi',         'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Est' AND type='sous_region'), 'MW', -13.25, 34.30),
    ('Maurice',        'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Est' AND type='sous_region'), 'MU', -20.35, 57.55),
    ('Mozambique',     'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Est' AND type='sous_region'), 'MZ', -18.67, 35.53),
    ('Ouganda',        'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Est' AND type='sous_region'), 'UG', 1.37, 32.29),
    ('Rwanda',         'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Est' AND type='sous_region'), 'RW', -1.94, 29.87),
    ('Seychelles',     'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Est' AND type='sous_region'), 'SC', -4.68, 55.49),
    ('Somalie',        'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Est' AND type='sous_region'), 'SO', 5.15, 46.20),
    ('Soudan du Sud',  'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Est' AND type='sous_region'), 'SS', 6.88, 31.31),
    ('Soudan',         'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Est' AND type='sous_region'), 'SD', 12.86, 30.22),
    ('Tanzanie',       'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Est' AND type='sous_region'), 'TZ', -6.37, 34.89),
    ('Zambie',         'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Est' AND type='sous_region'), 'ZM', -13.13, 27.85),
    ('Zimbabwe',       'pays', (SELECT id FROM lieu WHERE nom='Afrique de l''Est' AND type='sous_region'), 'ZW', -19.02, 29.15)
ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO NOTHING;

-- ══════════════════════════════════════════════════════════════
-- PAYS — Afrique australe
-- ══════════════════════════════════════════════════════════════

INSERT INTO lieu (nom, type, parent_id, code_iso, latitude, longitude) VALUES
    ('Afrique du Sud', 'pays', (SELECT id FROM lieu WHERE nom='Afrique australe' AND type='sous_region'), 'ZA', -30.56, 22.94),
    ('Angola',         'pays', (SELECT id FROM lieu WHERE nom='Afrique australe' AND type='sous_region'), 'AO', -11.20, 17.87),
    ('Botswana',       'pays', (SELECT id FROM lieu WHERE nom='Afrique australe' AND type='sous_region'), 'BW', -22.33, 24.68),
    ('Eswatini',       'pays', (SELECT id FROM lieu WHERE nom='Afrique australe' AND type='sous_region'), 'SZ', -26.52, 31.47),
    ('Lesotho',        'pays', (SELECT id FROM lieu WHERE nom='Afrique australe' AND type='sous_region'), 'LS', -29.61, 28.23),
    ('Namibie',        'pays', (SELECT id FROM lieu WHERE nom='Afrique australe' AND type='sous_region'), 'NA', -22.96, 18.49)
ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO NOTHING;

-- ══════════════════════════════════════════════════════════════
-- PAYS — Afrique du Nord
-- ══════════════════════════════════════════════════════════════

INSERT INTO lieu (nom, type, parent_id, code_iso, latitude, longitude) VALUES
    ('Algérie',        'pays', (SELECT id FROM lieu WHERE nom='Afrique du Nord' AND type='sous_region'), 'DZ', 28.03, 1.66),
    ('Égypte',         'pays', (SELECT id FROM lieu WHERE nom='Afrique du Nord' AND type='sous_region'), 'EG', 26.82, 30.80),
    ('Libye',          'pays', (SELECT id FROM lieu WHERE nom='Afrique du Nord' AND type='sous_region'), 'LY', 26.34, 17.23),
    ('Maroc',          'pays', (SELECT id FROM lieu WHERE nom='Afrique du Nord' AND type='sous_region'), 'MA', 31.79, -7.09),
    ('Tunisie',        'pays', (SELECT id FROM lieu WHERE nom='Afrique du Nord' AND type='sous_region'), 'TN', 33.89, 9.54)
ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO NOTHING;

-- ══════════════════════════════════════════════════════════════
-- PAYS — Asie du Sud
-- ══════════════════════════════════════════════════════════════

INSERT INTO lieu (nom, type, parent_id, code_iso, latitude, longitude) VALUES
    ('Afghanistan',    'pays', (SELECT id FROM lieu WHERE nom='Asie du Sud' AND type='sous_region'), 'AF', 33.94, 67.71),
    ('Bangladesh',     'pays', (SELECT id FROM lieu WHERE nom='Asie du Sud' AND type='sous_region'), 'BD', 23.68, 90.36),
    ('Bhoutan',        'pays', (SELECT id FROM lieu WHERE nom='Asie du Sud' AND type='sous_region'), 'BT', 27.51, 90.43),
    ('Inde',           'pays', (SELECT id FROM lieu WHERE nom='Asie du Sud' AND type='sous_region'), 'IN', 20.59, 78.96),
    ('Maldives',       'pays', (SELECT id FROM lieu WHERE nom='Asie du Sud' AND type='sous_region'), 'MV', 3.20, 73.22),
    ('Népal',          'pays', (SELECT id FROM lieu WHERE nom='Asie du Sud' AND type='sous_region'), 'NP', 28.39, 84.12),
    ('Pakistan',       'pays', (SELECT id FROM lieu WHERE nom='Asie du Sud' AND type='sous_region'), 'PK', 30.38, 69.35),
    ('Sri Lanka',      'pays', (SELECT id FROM lieu WHERE nom='Asie du Sud' AND type='sous_region'), 'LK', 7.87, 80.77)
ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO NOTHING;

-- ══════════════════════════════════════════════════════════════
-- PAYS — Asie du Sud-Est
-- ══════════════════════════════════════════════════════════════

INSERT INTO lieu (nom, type, parent_id, code_iso, latitude, longitude) VALUES
    ('Cambodge',       'pays', (SELECT id FROM lieu WHERE nom='Asie du Sud-Est' AND type='sous_region'), 'KH', 12.57, 104.99),
    ('Indonésie',      'pays', (SELECT id FROM lieu WHERE nom='Asie du Sud-Est' AND type='sous_region'), 'ID', -0.79, 113.92),
    ('Laos',           'pays', (SELECT id FROM lieu WHERE nom='Asie du Sud-Est' AND type='sous_region'), 'LA', 19.86, 102.50),
    ('Malaisie',       'pays', (SELECT id FROM lieu WHERE nom='Asie du Sud-Est' AND type='sous_region'), 'MY', 4.21, 101.98),
    ('Myanmar',        'pays', (SELECT id FROM lieu WHERE nom='Asie du Sud-Est' AND type='sous_region'), 'MM', 21.91, 95.96),
    ('Philippines',    'pays', (SELECT id FROM lieu WHERE nom='Asie du Sud-Est' AND type='sous_region'), 'PH', 12.88, 121.77),
    ('Thaïlande',      'pays', (SELECT id FROM lieu WHERE nom='Asie du Sud-Est' AND type='sous_region'), 'TH', 15.87, 100.99),
    ('Timor oriental', 'pays', (SELECT id FROM lieu WHERE nom='Asie du Sud-Est' AND type='sous_region'), 'TL', -8.87, 125.73),
    ('Vietnam',        'pays', (SELECT id FROM lieu WHERE nom='Asie du Sud-Est' AND type='sous_region'), 'VN', 14.06, 108.28)
ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO NOTHING;

-- ══════════════════════════════════════════════════════════════
-- PAYS — Amérique latine (sélection)
-- ══════════════════════════════════════════════════════════════

INSERT INTO lieu (nom, type, parent_id, code_iso, latitude, longitude) VALUES
    ('Haïti',          'pays', (SELECT id FROM lieu WHERE nom='Caraïbes' AND type='sous_region'), 'HT', 18.97, -72.29),
    ('Cuba',           'pays', (SELECT id FROM lieu WHERE nom='Caraïbes' AND type='sous_region'), 'CU', 21.52, -77.78),
    ('République dominicaine', 'pays', (SELECT id FROM lieu WHERE nom='Caraïbes' AND type='sous_region'), 'DO', 18.74, -70.16),
    ('Jamaïque',       'pays', (SELECT id FROM lieu WHERE nom='Caraïbes' AND type='sous_region'), 'JM', 18.11, -77.30),
    ('Guatemala',      'pays', (SELECT id FROM lieu WHERE nom='Amérique centrale' AND type='sous_region'), 'GT', 15.78, -90.23),
    ('Honduras',       'pays', (SELECT id FROM lieu WHERE nom='Amérique centrale' AND type='sous_region'), 'HN', 15.20, -86.24),
    ('Nicaragua',      'pays', (SELECT id FROM lieu WHERE nom='Amérique centrale' AND type='sous_region'), 'NI', 12.87, -85.21),
    ('El Salvador',    'pays', (SELECT id FROM lieu WHERE nom='Amérique centrale' AND type='sous_region'), 'SV', 13.79, -88.90),
    ('Costa Rica',     'pays', (SELECT id FROM lieu WHERE nom='Amérique centrale' AND type='sous_region'), 'CR', 9.75, -83.75),
    ('Panama',         'pays', (SELECT id FROM lieu WHERE nom='Amérique centrale' AND type='sous_region'), 'PA', 8.54, -80.78),
    ('Colombie',       'pays', (SELECT id FROM lieu WHERE nom='Amérique du Sud' AND type='sous_region'), 'CO', 4.57, -74.30),
    ('Pérou',          'pays', (SELECT id FROM lieu WHERE nom='Amérique du Sud' AND type='sous_region'), 'PE', -9.19, -75.02),
    ('Bolivie',        'pays', (SELECT id FROM lieu WHERE nom='Amérique du Sud' AND type='sous_region'), 'BO', -16.29, -63.59),
    ('Équateur',       'pays', (SELECT id FROM lieu WHERE nom='Amérique du Sud' AND type='sous_region'), 'EC', -1.83, -78.18),
    ('Brésil',         'pays', (SELECT id FROM lieu WHERE nom='Amérique du Sud' AND type='sous_region'), 'BR', -14.24, -51.93),
    ('Argentine',      'pays', (SELECT id FROM lieu WHERE nom='Amérique du Sud' AND type='sous_region'), 'AR', -38.42, -63.62),
    ('Chili',          'pays', (SELECT id FROM lieu WHERE nom='Amérique du Sud' AND type='sous_region'), 'CL', -35.68, -71.54),
    ('Paraguay',       'pays', (SELECT id FROM lieu WHERE nom='Amérique du Sud' AND type='sous_region'), 'PY', -23.44, -58.44),
    ('Uruguay',        'pays', (SELECT id FROM lieu WHERE nom='Amérique du Sud' AND type='sous_region'), 'UY', -32.52, -55.77),
    ('Venezuela',      'pays', (SELECT id FROM lieu WHERE nom='Amérique du Sud' AND type='sous_region'), 'VE', 6.42, -66.59),
    ('Guyana',         'pays', (SELECT id FROM lieu WHERE nom='Amérique du Sud' AND type='sous_region'), 'GY', 4.86, -58.93),
    ('Suriname',       'pays', (SELECT id FROM lieu WHERE nom='Amérique du Sud' AND type='sous_region'), 'SR', 3.92, -56.03)
ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO NOTHING;

-- ══════════════════════════════════════════════════════════════
-- PAYS — Europe (siège d'ONG / bailleurs)
-- ══════════════════════════════════════════════════════════════

INSERT INTO lieu (nom, type, parent_id, code_iso, latitude, longitude) VALUES
    ('France',         'pays', (SELECT id FROM lieu WHERE nom='Europe' AND type='continent'), 'FR', 46.23, 2.21),
    ('Belgique',       'pays', (SELECT id FROM lieu WHERE nom='Europe' AND type='continent'), 'BE', 50.50, 4.47),
    ('Suisse',         'pays', (SELECT id FROM lieu WHERE nom='Europe' AND type='continent'), 'CH', 46.82, 8.23),
    ('Allemagne',      'pays', (SELECT id FROM lieu WHERE nom='Europe' AND type='continent'), 'DE', 51.17, 10.45),
    ('Pays-Bas',       'pays', (SELECT id FROM lieu WHERE nom='Europe' AND type='continent'), 'NL', 52.13, 5.29),
    ('Royaume-Uni',    'pays', (SELECT id FROM lieu WHERE nom='Europe' AND type='continent'), 'GB', 55.38, -3.44),
    ('Espagne',        'pays', (SELECT id FROM lieu WHERE nom='Europe' AND type='continent'), 'ES', 40.46, -3.75),
    ('Italie',         'pays', (SELECT id FROM lieu WHERE nom='Europe' AND type='continent'), 'IT', 41.87, 12.57),
    ('Portugal',       'pays', (SELECT id FROM lieu WHERE nom='Europe' AND type='continent'), 'PT', 39.40, -8.22),
    ('Luxembourg',     'pays', (SELECT id FROM lieu WHERE nom='Europe' AND type='continent'), 'LU', 49.82, 6.13),
    ('Suède',          'pays', (SELECT id FROM lieu WHERE nom='Europe' AND type='continent'), 'SE', 60.13, 18.64),
    ('Norvège',        'pays', (SELECT id FROM lieu WHERE nom='Europe' AND type='continent'), 'NO', 60.47, 8.47),
    ('Danemark',       'pays', (SELECT id FROM lieu WHERE nom='Europe' AND type='continent'), 'DK', 56.26, 9.50)
ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO NOTHING;

-- ══════════════════════════════════════════════════════════════
-- PAYS — Amérique du Nord (bailleurs)
-- ══════════════════════════════════════════════════════════════

INSERT INTO lieu (nom, type, parent_id, code_iso, latitude, longitude) VALUES
    ('États-Unis',     'pays', (SELECT id FROM lieu WHERE nom='Amérique du Nord' AND type='continent'), 'US', 37.09, -95.71),
    ('Canada',         'pays', (SELECT id FROM lieu WHERE nom='Amérique du Nord' AND type='continent'), 'CA', 56.13, -106.35)
ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO NOTHING;

-- ══════════════════════════════════════════════════════════════
-- PAYS — Asie (compléments)
-- ══════════════════════════════════════════════════════════════

INSERT INTO lieu (nom, type, parent_id, code_iso, latitude, longitude) VALUES
    ('Chine',          'pays', (SELECT id FROM lieu WHERE nom='Asie de l''Est' AND type='sous_region'), 'CN', 35.86, 104.20),
    ('Japon',          'pays', (SELECT id FROM lieu WHERE nom='Asie de l''Est' AND type='sous_region'), 'JP', 36.20, 138.25),
    ('Corée du Sud',   'pays', (SELECT id FROM lieu WHERE nom='Asie de l''Est' AND type='sous_region'), 'KR', 35.91, 127.77),
    ('Mongolie',       'pays', (SELECT id FROM lieu WHERE nom='Asie de l''Est' AND type='sous_region'), 'MN', 46.86, 103.85),
    ('Kirghizistan',   'pays', (SELECT id FROM lieu WHERE nom='Asie centrale' AND type='sous_region'), 'KG', 41.20, 74.77),
    ('Tadjikistan',    'pays', (SELECT id FROM lieu WHERE nom='Asie centrale' AND type='sous_region'), 'TJ', 38.86, 71.28),
    ('Ouzbékistan',    'pays', (SELECT id FROM lieu WHERE nom='Asie centrale' AND type='sous_region'), 'UZ', 41.38, 64.59),
    ('Turkménistan',   'pays', (SELECT id FROM lieu WHERE nom='Asie centrale' AND type='sous_region'), 'TM', 38.97, 59.56),
    ('Kazakhstan',     'pays', (SELECT id FROM lieu WHERE nom='Asie centrale' AND type='sous_region'), 'KZ', 48.02, 66.92)
ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO NOTHING;

-- ══════════════════════════════════════════════════════════════
-- PAYS — Océanie (sélection)
-- ══════════════════════════════════════════════════════════════

INSERT INTO lieu (nom, type, parent_id, code_iso, latitude, longitude) VALUES
    ('Australie',              'pays', (SELECT id FROM lieu WHERE nom='Océanie' AND type='continent'), 'AU', -25.27, 133.78),
    ('Nouvelle-Zélande',       'pays', (SELECT id FROM lieu WHERE nom='Océanie' AND type='continent'), 'NZ', -40.90, 174.89),
    ('Papouasie-Nouvelle-Guinée','pays',(SELECT id FROM lieu WHERE nom='Mélanésie' AND type='sous_region'), 'PG', -6.31, 143.96),
    ('Fidji',                  'pays', (SELECT id FROM lieu WHERE nom='Mélanésie' AND type='sous_region'), 'FJ', -17.71, 178.07),
    ('Vanuatu',                'pays', (SELECT id FROM lieu WHERE nom='Mélanésie' AND type='sous_region'), 'VU', -15.38, 166.96)
ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO NOTHING;

-- ══════════════════════════════════════════════════════════════
-- RÉGIONS INFRA-NATIONALES (exemples — Afrique de l'Ouest)
-- ══════════════════════════════════════════════════════════════

INSERT INTO lieu (nom, type, parent_id, code_iso, latitude, longitude) VALUES
    -- Sénégal
    ('Casamance',          'region', (SELECT id FROM lieu WHERE nom='Sénégal' AND type='pays'), 'SN-ZG', 12.56, -16.27),
    ('Région de Dakar',    'region', (SELECT id FROM lieu WHERE nom='Sénégal' AND type='pays'), 'SN-DK', 14.72, -17.47),
    ('Fouta Toro',         'region', (SELECT id FROM lieu WHERE nom='Sénégal' AND type='pays'), NULL, 14.90, -13.50),
    ('Bassin arachidier',  'region', (SELECT id FROM lieu WHERE nom='Sénégal' AND type='pays'), NULL, 14.10, -16.00),
    -- Mali
    ('Région de Mopti',    'region', (SELECT id FROM lieu WHERE nom='Mali' AND type='pays'), 'ML-5', 14.49, -4.20),
    ('Région de Sikasso',  'region', (SELECT id FROM lieu WHERE nom='Mali' AND type='pays'), 'ML-3', 11.31, -5.68),
    ('Région de Ségou',    'region', (SELECT id FROM lieu WHERE nom='Mali' AND type='pays'), 'ML-4', 13.43, -5.73),
    ('Pays Dogon',         'region', (SELECT id FROM lieu WHERE nom='Mali' AND type='pays'), NULL, 14.30, -3.50),
    -- Burkina Faso
    ('Plateau central',    'region', (SELECT id FROM lieu WHERE nom='Burkina Faso' AND type='pays'), NULL, 12.25, -1.50),
    ('Boucle du Mouhoun',  'region', (SELECT id FROM lieu WHERE nom='Burkina Faso' AND type='pays'), 'BF-BM', 12.42, -3.42),
    -- Guinée
    ('Fouta Djallon',      'region', (SELECT id FROM lieu WHERE nom='Guinée' AND type='pays'), NULL, 11.50, -12.00),
    ('Haute Guinée',       'region', (SELECT id FROM lieu WHERE nom='Guinée' AND type='pays'), NULL, 10.80, -9.50),
    -- Madagascar
    ('Hauts Plateaux',     'region', (SELECT id FROM lieu WHERE nom='Madagascar' AND type='pays'), NULL, -19.00, 47.00),
    ('Côte Est',           'region', (SELECT id FROM lieu WHERE nom='Madagascar' AND type='pays'), NULL, -18.00, 49.30)
ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO NOTHING;

-- ══════════════════════════════════════════════════════════════
-- VILLES (exemples — capitales et villes principales)
-- ══════════════════════════════════════════════════════════════

INSERT INTO lieu (nom, type, parent_id, code_iso, latitude, longitude) VALUES
    -- Afrique de l'Ouest
    ('Dakar',          'ville', (SELECT id FROM lieu WHERE nom='Sénégal' AND type='pays'), NULL, 14.72, -17.47),
    ('Saint-Louis',    'ville', (SELECT id FROM lieu WHERE nom='Sénégal' AND type='pays'), NULL, 16.02, -16.49),
    ('Ziguinchor',     'ville', (SELECT id FROM lieu WHERE nom='Casamance' AND type='region'), NULL, 12.56, -16.27),
    ('Bamako',         'ville', (SELECT id FROM lieu WHERE nom='Mali' AND type='pays'), NULL, 12.64, -8.00),
    ('Ouagadougou',    'ville', (SELECT id FROM lieu WHERE nom='Burkina Faso' AND type='pays'), NULL, 12.37, -1.52),
    ('Bobo-Dioulasso', 'ville', (SELECT id FROM lieu WHERE nom='Burkina Faso' AND type='pays'), NULL, 11.18, -4.30),
    ('Conakry',        'ville', (SELECT id FROM lieu WHERE nom='Guinée' AND type='pays'), NULL, 9.64, -13.58),
    ('Abidjan',        'ville', (SELECT id FROM lieu WHERE nom='Côte d''Ivoire' AND type='pays'), NULL, 5.36, -4.01),
    ('Lomé',           'ville', (SELECT id FROM lieu WHERE nom='Togo' AND type='pays'), NULL, 6.17, 1.23),
    ('Cotonou',        'ville', (SELECT id FROM lieu WHERE nom='Bénin' AND type='pays'), NULL, 6.37, 2.43),
    ('Niamey',         'ville', (SELECT id FROM lieu WHERE nom='Niger' AND type='pays'), NULL, 13.51, 2.13),
    ('Accra',          'ville', (SELECT id FROM lieu WHERE nom='Ghana' AND type='pays'), NULL, 5.60, -0.19),
    ('Nouakchott',     'ville', (SELECT id FROM lieu WHERE nom='Mauritanie' AND type='pays'), NULL, 18.09, -15.98),
    -- Afrique centrale
    ('Yaoundé',        'ville', (SELECT id FROM lieu WHERE nom='Cameroun' AND type='pays'), NULL, 3.85, 11.50),
    ('Douala',         'ville', (SELECT id FROM lieu WHERE nom='Cameroun' AND type='pays'), NULL, 4.05, 9.77),
    ('Kinshasa',       'ville', (SELECT id FROM lieu WHERE nom='République démocratique du Congo' AND type='pays'), NULL, -4.44, 15.27),
    ('Brazzaville',    'ville', (SELECT id FROM lieu WHERE nom='République du Congo' AND type='pays'), NULL, -4.27, 15.28),
    -- Afrique de l'Est
    ('Nairobi',        'ville', (SELECT id FROM lieu WHERE nom='Kenya' AND type='pays'), NULL, -1.29, 36.82),
    ('Antananarivo',   'ville', (SELECT id FROM lieu WHERE nom='Madagascar' AND type='pays'), NULL, -18.88, 47.51),
    ('Addis-Abeba',    'ville', (SELECT id FROM lieu WHERE nom='Éthiopie' AND type='pays'), NULL, 8.98, 38.76),
    ('Kampala',        'ville', (SELECT id FROM lieu WHERE nom='Ouganda' AND type='pays'), NULL, 0.35, 32.58),
    ('Kigali',         'ville', (SELECT id FROM lieu WHERE nom='Rwanda' AND type='pays'), NULL, -1.94, 30.06),
    ('Dar es Salaam',  'ville', (SELECT id FROM lieu WHERE nom='Tanzanie' AND type='pays'), NULL, -6.79, 39.21),
    -- Europe (sièges ONG)
    ('Paris',          'ville', (SELECT id FROM lieu WHERE nom='France' AND type='pays'), NULL, 48.86, 2.35),
    ('Lyon',           'ville', (SELECT id FROM lieu WHERE nom='France' AND type='pays'), NULL, 45.76, 4.84),
    ('Marseille',      'ville', (SELECT id FROM lieu WHERE nom='France' AND type='pays'), NULL, 43.30, 5.37),
    ('Bruxelles',      'ville', (SELECT id FROM lieu WHERE nom='Belgique' AND type='pays'), NULL, 50.85, 4.35),
    ('Genève',         'ville', (SELECT id FROM lieu WHERE nom='Suisse' AND type='pays'), NULL, 46.20, 6.15),
    ('Berne',          'ville', (SELECT id FROM lieu WHERE nom='Suisse' AND type='pays'), NULL, 46.95, 7.45),
    ('Londres',        'ville', (SELECT id FROM lieu WHERE nom='Royaume-Uni' AND type='pays'), NULL, 51.51, -0.13),
    ('Amsterdam',      'ville', (SELECT id FROM lieu WHERE nom='Pays-Bas' AND type='pays'), NULL, 52.37, 4.90),
    ('Berlin',         'ville', (SELECT id FROM lieu WHERE nom='Allemagne' AND type='pays'), NULL, 52.52, 13.40),
    -- Amérique
    ('Washington',     'ville', (SELECT id FROM lieu WHERE nom='États-Unis' AND type='pays'), NULL, 38.91, -77.04),
    ('New York',       'ville', (SELECT id FROM lieu WHERE nom='États-Unis' AND type='pays'), NULL, 40.71, -74.01),
    ('Port-au-Prince', 'ville', (SELECT id FROM lieu WHERE nom='Haïti' AND type='pays'), NULL, 18.54, -72.34),
    ('Bogota',         'ville', (SELECT id FROM lieu WHERE nom='Colombie' AND type='pays'), NULL, 4.71, -74.07),
    ('Lima',           'ville', (SELECT id FROM lieu WHERE nom='Pérou' AND type='pays'), NULL, -12.05, -77.04),
    -- Asie
    ('Phnom Penh',     'ville', (SELECT id FROM lieu WHERE nom='Cambodge' AND type='pays'), NULL, 11.56, 104.92),
    ('Hanoï',          'ville', (SELECT id FROM lieu WHERE nom='Vietnam' AND type='pays'), NULL, 21.03, 105.85),
    ('Dacca',          'ville', (SELECT id FROM lieu WHERE nom='Bangladesh' AND type='pays'), NULL, 23.81, 90.41),
    ('Katmandou',      'ville', (SELECT id FROM lieu WHERE nom='Népal' AND type='pays'), NULL, 27.72, 85.32),
    ('New Delhi',      'ville', (SELECT id FROM lieu WHERE nom='Inde' AND type='pays'), NULL, 28.61, 77.21)
ON CONFLICT (nom, type, parent_id) WHERE parent_id IS NOT NULL DO NOTHING;

-- ══════════════════════════════════════════════════════════════
-- LIEU_GROUPE — Appartenances secondaires
-- ══════════════════════════════════════════════════════════════

-- Sahel (zone transversale : pays d'Afrique de l'Ouest + centrale)
INSERT INTO lieu_groupe (lieu_id, groupe_id)
SELECT p.id, s.id FROM lieu p, lieu s
WHERE p.type = 'pays' AND s.nom = 'Sahel' AND s.type = 'sous_region'
  AND p.nom IN ('Sénégal', 'Mali', 'Burkina Faso', 'Niger', 'Tchad', 'Mauritanie', 'Nigeria', 'Cameroun', 'Gambie', 'Guinée')
ON CONFLICT DO NOTHING;

-- Corne de l'Afrique
INSERT INTO lieu_groupe (lieu_id, groupe_id)
SELECT p.id, s.id FROM lieu p, lieu s
WHERE p.type = 'pays' AND s.nom = 'Corne de l''Afrique' AND s.type = 'sous_region'
  AND p.nom IN ('Éthiopie', 'Érythrée', 'Djibouti', 'Somalie', 'Kenya', 'Soudan', 'Soudan du Sud', 'Ouganda')
ON CONFLICT DO NOTHING;

-- Grands Lacs
INSERT INTO lieu_groupe (lieu_id, groupe_id)
SELECT p.id, s.id FROM lieu p, lieu s
WHERE p.type = 'pays' AND s.nom = 'Grands Lacs' AND s.type = 'sous_region'
  AND p.nom IN ('République démocratique du Congo', 'Rwanda', 'Burundi', 'Ouganda', 'Tanzanie', 'Kenya')
ON CONFLICT DO NOTHING;

-- Bassin du Congo
INSERT INTO lieu_groupe (lieu_id, groupe_id)
SELECT p.id, s.id FROM lieu p, lieu s
WHERE p.type = 'pays' AND s.nom = 'Bassin du Congo' AND s.type = 'sous_region'
  AND p.nom IN ('République démocratique du Congo', 'République du Congo', 'Cameroun', 'Gabon', 'Guinée équatoriale', 'République centrafricaine')
ON CONFLICT DO NOTHING;

-- Océan Indien
INSERT INTO lieu_groupe (lieu_id, groupe_id)
SELECT p.id, s.id FROM lieu p, lieu s
WHERE p.type = 'pays' AND s.nom = 'Océan Indien' AND s.type = 'sous_region'
  AND p.nom IN ('Madagascar', 'Comores', 'Maurice', 'Seychelles', 'Mozambique', 'Tanzanie')
ON CONFLICT DO NOTHING;

-- Grand Mékong
INSERT INTO lieu_groupe (lieu_id, groupe_id)
SELECT p.id, s.id FROM lieu p, lieu s
WHERE p.type = 'pays' AND s.nom = 'Grand Mékong' AND s.type = 'sous_region'
  AND p.nom IN ('Vietnam', 'Cambodge', 'Laos', 'Thaïlande', 'Myanmar')
ON CONFLICT DO NOTHING;

-- Région andine
INSERT INTO lieu_groupe (lieu_id, groupe_id)
SELECT p.id, s.id FROM lieu p, lieu s
WHERE p.type = 'pays' AND s.nom = 'Région andine' AND s.type = 'sous_region'
  AND p.nom IN ('Colombie', 'Pérou', 'Bolivie', 'Équateur', 'Venezuela')
ON CONFLICT DO NOTHING;
