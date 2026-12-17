"""
import_bdd.py
Étape 3 du projet : création et remplissage de la base PostgreSQL.

1. Exécute sql/create_tables.sql (suppression puis création des 6 tables).
2. Remplit les tables dans l'ordre imposé par les clés étrangères :
   arrondissement -> quartier -> type_espace -> essence_arboclimat -> espece -> arbre

Lit : data/raw (fichiers de la partie SIG) et data/clean (fichiers nettoyés)
Les identifiants de connexion sont lus dans le fichier .env (voir .env.example).
"""

import os

import pandas as pd
import psycopg2
from dotenv import load_dotenv
from psycopg2.extras import execute_values


# Description de chaque type d'espace (colonne domanialite du fichier des arbres)
DESCRIPTIONS_TYPE_ESPACE = {
    "Alignement": "Arbres de rue",
    "Jardin": "Parcs et jardins",
    "CIMETIERE": "Cimetières",
    "DASCO": "Écoles",
    "PERIPHERIQUE": "Abords du périphérique",
    "DJS": "Équipements sportifs",
    "DFPE": "Crèches",
    "DAC": "Équipements culturels",
    "DASES": "Établissements sociaux",
    "Non renseigné": "Type d'espace inconnu",
}


# ---------------------------------------------------------------------------
# Outils de connexion et d'accès à la base
# ---------------------------------------------------------------------------

def connexion():
    """Ouvre une connexion à PostgreSQL avec les identifiants du fichier .env."""
    load_dotenv()
    return psycopg2.connect(
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
    )


def creer_tables(conn):
    """Lit le script sql/create_tables.sql et l'exécute :
    supprime les anciennes tables et crée les 6 tables vides."""
    with open("sql/create_tables.sql", encoding="utf-8") as f:
        sql = f.read()
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()


def inserer(conn, table, df):
    """Insère toutes les lignes d'un DataFrame dans une table.
    Les colonnes du DataFrame doivent avoir les mêmes noms que celles de la table.
    execute_values envoie les lignes par paquets, beaucoup plus vite qu'un INSERT par ligne."""
    # Les valeurs manquantes de pandas (NaN) deviennent None, c'est-à-dire NULL en SQL
    df = df.astype(object).where(df.notna(), None)
    colonnes = ", ".join(df.columns)
    lignes = list(df.itertuples(index=False, name=None))
    with conn.cursor() as cur:
        execute_values(cur, f"INSERT INTO {table} ({colonnes}) VALUES %s", lignes)
    conn.commit()
    print(table, ":", len(lignes), "lignes insérées")


def lire_sql(conn, requete):
    """Exécute une requête SELECT et renvoie le résultat sous forme de DataFrame."""
    with conn.cursor() as cur:
        cur.execute(requete)
        colonnes = []
        for d in cur.description:
            colonnes.append(d[0])
        return pd.DataFrame(cur.fetchall(), columns=colonnes)


# ---------------------------------------------------------------------------
# Import de chaque table (dans l'ordre des clés étrangères)
# ---------------------------------------------------------------------------

def importer_arrondissements(conn):
    """Remplit la table arrondissement (20 lignes) à partir du fichier de la partie SIG."""
    df = pd.read_csv("data/raw/arrondissements_surface.csv", sep=";", encoding="utf-8-sig")
    df = df.rename(columns={"l_aroff": "nom_arrondissement"})
    inserer(conn, "arrondissement", df)


def importer_quartiers(conn):
    """Remplit la table quartier (80 lignes). Chaque quartier pointe
    vers son arrondissement (clé étrangère c_ar)."""
    df = pd.read_csv("data/raw/quartiers_surface.csv", sep=";", encoding="utf-8-sig")
    df = df.rename(columns={"l_qu": "nom_quartier"})
    inserer(conn, "quartier", df)


def importer_types_espace(conn):
    """Remplit la table type_espace avec les valeurs différentes de la
    colonne domanialite (10 types), et leur description."""
    arbres = pd.read_csv("data/clean/arbres_clean.csv", sep=";", encoding="utf-8-sig")
    valeurs = arbres["domanialite"].fillna("Non renseigné").unique()
    df = pd.DataFrame({"libelle": valeurs})
    df["description"] = df["libelle"].map(DESCRIPTIONS_TYPE_ESPACE)
    inserer(conn, "type_espace", df)


def importer_essences(conn):
    """Remplit la table essence_arboclimat (68 lignes) avec le référentiel
    Arboclimat nettoyé, en gardant les colonnes de la table."""
    df = pd.read_csv("data/clean/arboclimat_clean.csv", sep=";", encoding="utf-8-sig")
    df = df.rename(columns={"espece": "nom_espece"})
    df = df[["genre", "nom_espece", "nom_commun", "classification", "classe_hauteur",
             "note_stockage", "resilience", "impact_chaleur", "impact_biodiversite",
             "impact_qualite_air", "potentiel_allergisant"]]
    inserer(conn, "essence_arboclimat", df)


def importer_especes(conn):
    """Remplit la table espece (1 001 lignes) à partir de correspondance.csv.
    Chaque espèce reçoit l'identifiant de son essence Arboclimat (id_essence)
    quand la correspondance est exacte ou par synonyme, et vide sinon."""
    especes = pd.read_csv("data/clean/correspondance.csv", sep=";", encoding="utf-8-sig")
    arbres = pd.read_csv("data/clean/arbres_clean.csv", sep=";", encoding="utf-8-sig")

    # id_essence : les identifiants ont été créés par PostgreSQL (SERIAL),
    # on les relit dans la base et on les relie aux espèces par leur nom complet
    essences = lire_sql(conn, "SELECT id_essence, genre || ' ' || nom_espece AS taxon "
                              "FROM essence_arboclimat")
    especes = pd.merge(especes, essences, on="taxon", how="left")
    especes["id_essence"] = especes["id_essence"].astype("Int64")  # entier qui accepte les vides

    # nom_commun : on prend le premier nom français trouvé pour chaque espèce
    noms = arbres[["genre", "espece", "libelle_fr"]].drop_duplicates(subset=["genre", "espece"])
    especes = pd.merge(especes, noms, on=["genre", "espece"], how="left")

    # Le genre est obligatoire (NOT NULL) : l'espèce sans genre devient "inconnu"
    especes["genre"] = especes["genre"].fillna("inconnu")

    # On garde les colonnes de la table, avec les mêmes noms
    especes = especes.rename(columns={"espece": "nom_espece", "libelle_fr": "nom_commun"})
    especes = especes[["genre", "nom_espece", "nom_commun", "note_stockage",
                       "resilience", "type_correspondance", "id_essence"]]
    inserer(conn, "espece", especes)


def importer_arbres(conn):
    """Remplit la table arbre (195 301 lignes). Chaque arbre reçoit
    l'identifiant de son espèce et de son type d'espace, relus dans la base."""
    arbres = pd.read_csv("data/clean/arbres_clean.csv", sep=";", encoding="utf-8-sig")

    # Mêmes valeurs de remplacement que pour les tables espece et type_espace
    arbres["genre"] = arbres["genre"].fillna("inconnu")
    arbres["domanialite"] = arbres["domanialite"].fillna("Non renseigné")

    # id_espece : on relie chaque arbre à son espèce par le genre et l'espèce
    especes = lire_sql(conn, "SELECT id_espece, genre, nom_espece AS espece FROM espece")
    arbres = pd.merge(arbres, especes, on=["genre", "espece"], how="left")

    # id_type_espace : on relie chaque arbre à son type d'espace par son libellé
    types = lire_sql(conn, "SELECT id_type_espace, libelle AS domanialite FROM type_espace")
    arbres = pd.merge(arbres, types, on="domanialite", how="left")

    # On garde les colonnes de la table arbre
    arbres = arbres[["idbase", "circonference", "hauteur", "lat", "lon",
                     "c_qu", "id_espece", "id_type_espace"]]
    inserer(conn, "arbre", arbres)


# ---------------------------------------------------------------------------
# Programme principal
# ---------------------------------------------------------------------------

def main():
    """Crée les tables puis les remplit dans l'ordre des clés étrangères :
    une table ne peut être remplie que si les tables qu'elle référence le sont déjà."""
    conn = connexion()
    creer_tables(conn)
    importer_arrondissements(conn)
    importer_quartiers(conn)
    importer_types_espace(conn)
    importer_essences(conn)
    importer_especes(conn)
    importer_arbres(conn)
    conn.close()


# Lance main() seulement si on exécute ce fichier directement (pas s'il est importé)
if __name__ == "__main__":
    main()
