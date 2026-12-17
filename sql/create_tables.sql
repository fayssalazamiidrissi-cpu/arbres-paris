-- =============================================================================
-- create_tables.sql
-- Création des 6 tables de la base arbres_paris.
-- Ce script est exécuté par scripts/import_bdd.py avant le remplissage.
--
-- Modèle : l'arbre est au centre. Il pointe vers son quartier (lui-même dans
-- un arrondissement), son espèce (liée si possible à une essence Arboclimat)
-- et son type d'espace.
-- =============================================================================


-- -----------------------------------------------------------------------------
-- Suppression des anciens objets, pour pouvoir relancer le script à volonté.
-- On supprime d'abord ce qui dépend des autres :
-- la vue d'analyse (créée par analyse.py) dépend de la table arbre,
-- arbre dépend d'espece, quartier et type_espace, etc.
-- -----------------------------------------------------------------------------
DROP VIEW IF EXISTS v_arbre_analyse;

DROP TABLE IF EXISTS arbre;
DROP TABLE IF EXISTS espece;
DROP TABLE IF EXISTS quartier;
DROP TABLE IF EXISTS essence_arboclimat;
DROP TABLE IF EXISTS type_espace;
DROP TABLE IF EXISTS arrondissement;


-- -----------------------------------------------------------------------------
-- Tables sans clé étrangère (créées en premier)
-- -----------------------------------------------------------------------------

-- Les 20 arrondissements de Paris, avec leur surface (calculée dans QGIS)
CREATE TABLE arrondissement (
    c_ar               INTEGER PRIMARY KEY,
    nom_arrondissement TEXT,
    surface_ha         REAL
);

-- Les types d'espace où sont plantés les arbres (alignement, jardin, cimetière...)
CREATE TABLE type_espace (
    id_type_espace SERIAL PRIMARY KEY,
    libelle        TEXT,
    description    TEXT
);

-- Le référentiel Arboclimat de l'ADEME, tel quel (68 essences)
CREATE TABLE essence_arboclimat (
    id_essence            SERIAL PRIMARY KEY,
    genre                 TEXT,
    nom_espece            TEXT,
    nom_commun            TEXT,
    classification        TEXT,
    classe_hauteur        TEXT,
    note_stockage         REAL,
    resilience            REAL,
    impact_chaleur        REAL,
    impact_biodiversite   REAL,
    impact_qualite_air    REAL,
    potentiel_allergisant REAL
);


-- -----------------------------------------------------------------------------
-- Tables avec clés étrangères (créées après les tables qu'elles référencent)
-- -----------------------------------------------------------------------------

-- Les 80 quartiers administratifs. Chaque quartier appartient à un arrondissement.
CREATE TABLE quartier (
    c_qu         INTEGER PRIMARY KEY,
    nom_quartier TEXT,
    surface_ha   REAL,
    c_ar         INTEGER NOT NULL REFERENCES arrondissement(c_ar)
);

-- Les 1 001 espèces présentes à Paris, avec la note retenue pour chacune.
-- type_correspondance indique d'où vient la note : exacte, synonyme, genre ou aucune.
-- id_essence n'est rempli que pour les correspondances exactes et par synonyme
-- (une moyenne de genre n'existe pas dans Arboclimat) : lien 0..1.
CREATE TABLE espece (
    id_espece           SERIAL PRIMARY KEY,
    genre               TEXT NOT NULL,
    nom_espece          TEXT,
    nom_commun          TEXT,
    note_stockage       REAL,
    resilience          REAL,
    type_correspondance TEXT NOT NULL,
    id_essence          INTEGER REFERENCES essence_arboclimat(id_essence)
);

-- Les 195 301 arbres de Paris. Les trois clés étrangères sont obligatoires
-- (NOT NULL) : chaque arbre a forcément un quartier, une espèce et un type d'espace.
CREATE TABLE arbre (
    idbase         INTEGER PRIMARY KEY,
    circonference  INTEGER,            -- en cm (0 = non mesurée)
    hauteur        INTEGER,            -- en m
    lat            DOUBLE PRECISION,
    lon            DOUBLE PRECISION,
    c_qu           INTEGER NOT NULL REFERENCES quartier(c_qu),
    id_espece      INTEGER NOT NULL REFERENCES espece(id_espece),
    id_type_espace INTEGER NOT NULL REFERENCES type_espace(id_type_espace)
);
