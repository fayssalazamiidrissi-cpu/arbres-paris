-- create_tables.sql : création des tables de la base arbres_paris


DROP TABLE IF EXISTS arbre;
DROP TABLE IF EXISTS espece;
DROP TABLE IF EXISTS quartier;
DROP TABLE IF EXISTS essence_arboclimat;
DROP TABLE IF EXISTS type_espace;
DROP TABLE IF EXISTS arrondissement;


CREATE TABLE arrondissement (
    c_ar INTEGER PRIMARY KEY,
    nom_arrondissement TEXT,
    surface_ha REAL
);

CREATE TABLE type_espace (
    id_type_espace SERIAL PRIMARY KEY,
    libelle TEXT,
    description TEXT
);

CREATE TABLE essence_arboclimat (
    id_essence SERIAL PRIMARY KEY,
    genre TEXT,
    nom_espece TEXT,
    nom_commun TEXT,
    classification TEXT,
    classe_hauteur TEXT,
    note_stockage REAL,
    resilience REAL,
    impact_chaleur REAL,
    impact_biodiversite REAL,
    impact_qualite_air REAL,
    potentiel_allergisant REAL
);


CREATE TABLE quartier (
    c_qu INTEGER PRIMARY KEY,
    nom_quartier TEXT,
    surface_ha REAL,
    c_ar INTEGER NOT NULL REFERENCES arrondissement(c_ar)
);

CREATE TABLE espece (
    id_espece SERIAL PRIMARY KEY,
    genre TEXT NOT NULL,
    nom_espece TEXT,
    nom_commun TEXT,
    note_stockage REAL,
    resilience REAL,
    type_correspondance TEXT NOT NULL,
    id_essence INTEGER REFERENCES essence_arboclimat(id_essence)
);

CREATE TABLE arbre (
    idbase INTEGER PRIMARY KEY,
    circonference INTEGER,
    hauteur INTEGER,
    lat DOUBLE PRECISION,
    lon DOUBLE PRECISION,
    c_qu INTEGER NOT NULL REFERENCES quartier(c_qu),
    id_espece INTEGER NOT NULL REFERENCES espece(id_espece),
    id_type_espace INTEGER NOT NULL REFERENCES type_espace(id_type_espace)
);