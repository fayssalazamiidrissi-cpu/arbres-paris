# import_bdd.py : crée les tables et les remplit avec les fichiers propres
import os
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv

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


def connexion():
    load_dotenv()  #lis le fichier .env
    return psycopg2.connect(     # ouvre la connexion et la renvoie pour l'utiliser
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
    )

def creer_tables(conn):
    # lit le fichier SQL et l'exécute (DROP + CREATE des 6 tables)
    with open("sql/create_tables.sql", encoding="utf-8") as f:
        sql = f.read()  #met tt le texte du fichier sql
    with conn.cursor() as cur:  #cree un curseur pour envoyer les requete
        cur.execute(sql) #envoie tt a postgresql 
    conn.commit() #valide 


def inserer(conn, table, df):
    # remplace les NaN de pandas par None (= NULL en SQL)
    df = df.astype(object).where(df.notna(), None)
    colonnes = ", ".join(df.columns) # colle les colonne avec , en une chaine
    lignes = list(df.itertuples(index=False, name=None))#transforme le tableau en liste de ligne
    with conn.cursor() as cur: # on fait l'insert de tt en une seul fois
        execute_values(cur, f"INSERT INTO {table} ({colonnes}) VALUES %s", lignes)
    conn.commit() 
    print(table, ":", len(lignes), "lignes insérées") #affiche

def importer_arrondissements(conn):
    df = pd.read_csv("data/raw/arrondissements_surface.csv", sep=";", encoding="utf-8-sig")
    df = df.rename(columns={"l_aroff":"nom_arrondissement"})
    inserer(conn, "arrondissement", df)

def importer_quartiers(conn):
    df = pd.read_csv("data/raw/quartiers_surface.csv", sep=";", encoding="utf-8-sig")
    df = df.rename(columns={"l_qu":"nom_quartier"})
    inserer(conn, "quartier", df)


def importer_types_espace(conn):
    arbres = pd.read_csv("data/clean/arbres_clean.csv", sep=";", encoding="utf-8-sig")
    valeurs = arbres["domanialite"].fillna("Non renseigné").unique()
    df = pd.DataFrame({"libelle": valeurs})
    df["description"] = df["libelle"].map(DESCRIPTIONS_TYPE_ESPACE)
    inserer(conn, "type_espace", df)

def importer_essences(conn):
    df = pd.read_csv("data/clean/arboclimat_clean.csv", sep=";", encoding="utf-8-sig")
    df = df.rename(columns={"espece":"nom_espece"})
    df = df[["genre", "nom_espece", "nom_commun", "classification", "classe_hauteur",
             "note_stockage", "resilience", "impact_chaleur", "impact_biodiversite",
             "impact_qualite_air", "potentiel_allergisant"]]
    inserer(conn, "essence_arboclimat", df)

def lire_sql(conn, requete):
    # exécute un SELECT et renvoie le résultat sous forme de DataFrame
    with conn.cursor() as cur:
        cur.execute(requete)
        colonnes = []
        for d in cur.description:
            colonnes.append(d[0])
        return pd.DataFrame(cur.fetchall(), columns=colonnes)

def importer_especes(conn):
    especes = pd.read_csv("data/clean/correspondance.csv", sep=";", encoding="utf-8-sig")
    arbres = pd.read_csv("data/clean/arbres_clean.csv", sep=";", encoding="utf-8-sig")

    # 1. id_essence : on relit les essences dans la base, avec leur nom complet
    essences = lire_sql(conn, "SELECT id_essence, genre || ' ' || nom_espece AS taxon "
                              "FROM essence_arboclimat")
    especes = pd.merge(especes, essences, on="taxon", how="left")
    especes["id_essence"] = especes["id_essence"].astype("Int64")

    # 2. nom_commun : le libellé français le plus fréquent de chaque espèce
    noms = arbres[["genre", "espece", "libelle_fr"]].drop_duplicates(subset=["genre", "espece"])

    especes = pd.merge(especes, noms, on=["genre", "espece"], how="left")

    # 3. l'espèce sans genre -> "inconnu" (genre est NOT NULL dans la table)
    especes["genre"] = especes["genre"].fillna("inconnu")

    # 4. noms et colonnes de la table SQL
    especes = especes.rename(columns={"espece": "nom_espece", "libelle_fr": "nom_commun"})
    especes = especes[["genre", "nom_espece", "nom_commun", "note_stockage",
                       "resilience", "type_correspondance", "id_essence"]]
    inserer(conn, "espece", especes)

def importer_arbres(conn):
    arbres = pd.read_csv("data/clean/arbres_clean.csv", sep=";", encoding="utf-8-sig")

    # mêmes corrections que pour les tables espece et type_espace
    arbres["genre"] = arbres["genre"].fillna("inconnu")
    arbres["domanialite"] = arbres["domanialite"].fillna("Non renseigné")

    # 1. id_espece : on relit les espèces dans la base
    especes = lire_sql(conn, "SELECT id_espece, genre, nom_espece AS espece FROM espece")
    arbres = pd.merge(arbres, especes, on=["genre", "espece"], how="left")

    # 2. id_type_espace : on relit les types d'espace
    types = lire_sql(conn, "SELECT id_type_espace, libelle AS domanialite FROM type_espace")
    arbres = pd.merge(arbres, types, on="domanialite", how="left")

    # 3. colonnes de la table SQL
    arbres = arbres[["idbase", "circonference", "hauteur", "lat", "lon",
                     "c_qu", "id_espece", "id_type_espace"]]
    inserer(conn, "arbre", arbres)

def main():
    conn = connexion()
    creer_tables(conn)
    importer_arrondissements(conn)
    importer_quartiers(conn)
    importer_types_espace(conn)
    importer_essences(conn)
    importer_especes(conn)
    importer_arbres(conn)
    conn.close()


# lance main() seulement si on exécute ce fichier directement
if __name__ == "__main__":
    main()