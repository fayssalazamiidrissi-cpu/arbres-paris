"""
analyse.py
Étape 4 du projet : calcul des indicateurs et export pour QGIS.

1. Crée la vue v_arbre_analyse (une ligne par arbre avec tout ce qu'il faut).
2. Calcule les statistiques par quartier, par arrondissement et par type
   d'espace (domanialité) : CO2 total, moyen et par hectare, part d'arbres
   adaptés, incertains et non renseignés, classes de 1 à 5.
3. Exporte les résultats en CSV dans data/exports, pour les cartes QGIS.

Les requêtes SQL sont dans sql/requetes.sql.
La connexion à la base est gérée par utils.py (identifiants dans le .env).
"""

import os
import re

import pandas as pd
from sqlalchemy import text

from utils import get_engine


# Chemins construits à partir de l'emplacement du script :
# le programme marche quel que soit le dossier depuis lequel on le lance
DOSSIER_PROJET = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FICHIER_REQUETES = os.path.join(DOSSIER_PROJET, "sql", "requetes.sql")
DOSSIER_EXPORT = os.path.join(DOSSIER_PROJET, "data", "exports")

# Découpage en classes pour les cartes
NB_CLASSES = 5
METHODE_CLASSES = "quantiles"  # ou "jenks" (seuils naturels, nécessite mapclassify)

# Colonnes des fichiers exportés, dans cet ordre
COLONNES_EXPORT = [
    "id_zone", "nom_zone", "nb_arbres", "nb_reconnus", "pct_reconnus",
    "nb_arbres_co2", "co2_total", "co2_moyen", "surface_ha", "co2_ha",
    "pct_adaptees", "pct_incertaines", "pct_non_renseignees",
    "classe_co2", "classe_robustesse",
]


# ---------------------------------------------------------------------------
# Accès aux requêtes et à la base
# ---------------------------------------------------------------------------

def charger_requetes(chemin):
    """Lit sql/requetes.sql et renvoie un dictionnaire {nom: requête}.
    Dans le fichier, chaque requête commence par une ligne "-- name: nom"."""
    with open(chemin, encoding="utf-8") as f:
        contenu = f.read()

    # Découpe le fichier à chaque ligne "-- name: ..." ;
    # on obtient une liste qui alterne nom, requête, nom, requête...
    morceaux = re.split(r"^-- name:\s*(\w+)\s*$", contenu, flags=re.MULTILINE)

    requetes = {}
    for nom, corps in zip(morceaux[1::2], morceaux[2::2]):
        requetes[nom] = corps.strip().rstrip(";")
    return requetes


def executer(engine, sql):
    """Exécute une requête qui ne renvoie rien (ici, la création de la vue)."""
    with engine.begin() as conn:
        conn.execute(text(sql))


def lire(engine, sql):
    """Exécute une requête SELECT et renvoie le résultat dans un DataFrame."""
    return pd.read_sql(text(sql), engine)


# ---------------------------------------------------------------------------
# Calcul des indicateurs
# ---------------------------------------------------------------------------

def diviser(numerateur, denominateur):
    """Divise deux colonnes en évitant les divisions par zéro :
    si le dénominateur vaut 0, le résultat est vide au lieu d'une erreur."""
    return numerateur / denominateur.where(denominateur > 0)


def ajouter_indicateurs(df, avec_surface):
    """Ajoute à chaque zone les indicateurs calculés : part d'arbres
    reconnus, CO2 moyen par arbre, parts d'arbres adaptés, incertains
    et non renseignés, et CO2 par hectare si la zone a une surface."""
    df["pct_reconnus"] = 100 * diviser(df["nb_reconnus"], df["nb_arbres"])
    df["co2_moyen"] = diviser(df["co2_total"], df["nb_arbres_co2"])

    df["pct_adaptees"] = 100 * diviser(df["nb_adaptees"], df["nb_arbres"])
    df["pct_incertaines"] = 100 * diviser(df["nb_incertaines"], df["nb_arbres"])
    df["pct_non_renseignees"] = 100 * diviser(df["nb_non_renseignees"], df["nb_arbres"])

    # Les types d'espace n'ont pas de surface : pas de CO2 par hectare pour eux
    if avec_surface:
        df["co2_ha"] = diviser(df["co2_total"], df["surface_ha"])

    return df


def classer(serie, nb_classes=NB_CLASSES, methode=METHODE_CLASSES):
    """Répartit les valeurs en classes de 1 à 5 pour les cartes.
    Par quantiles : chaque classe contient le même nombre de zones.
    Les valeurs vides restent sans classe."""
    resultat = pd.Series(pd.NA, index=serie.index, dtype="Int64")
    valeurs = serie.dropna()

    # Pas de classement possible s'il n'y a pas au moins deux valeurs différentes
    if valeurs.nunique() < 2:
        return resultat

    if methode == "jenks":
        import mapclassify

        k = min(nb_classes, valeurs.nunique())
        classes = mapclassify.NaturalBreaks(valeurs.to_numpy(), k=k).yb + 1
    else:
        # qcut numérote les classes à partir de 0, d'où le + 1
        classes = pd.qcut(valeurs, nb_classes, labels=False, duplicates="drop") + 1

    resultat.loc[valeurs.index] = classes
    return resultat


def construire_stats(df, avec_surface):
    """Calcule les indicateurs et les classes d'une échelle (quartier,
    arrondissement ou type d'espace), garde les colonnes d'export
    et arrondit les valeurs."""
    df = ajouter_indicateurs(df, avec_surface)

    # Classe de CO2 : par hectare si la zone a une surface, sinon par arbre
    if avec_surface:
        colonne_co2 = "co2_ha"
    else:
        colonne_co2 = "co2_moyen"

    df["classe_co2"] = classer(df[colonne_co2])
    df["classe_robustesse"] = classer(df["pct_adaptees"])

    colonnes = [c for c in COLONNES_EXPORT if c in df.columns]
    df = df[colonnes].copy()

    for col in ["pct_reconnus", "pct_adaptees", "pct_incertaines", "pct_non_renseignees"]:
        df[col] = df[col].round(2)

    for col in ["co2_total", "co2_moyen", "co2_ha"]:
        if col in df.columns:
            df[col] = df[col].round(1)

    return df


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

def exporter_csv(df, nom_fichier):
    """Enregistre un DataFrame en CSV dans data/exports et affiche son chemin."""
    os.makedirs(DOSSIER_EXPORT, exist_ok=True)
    chemin = os.path.join(DOSSIER_EXPORT, nom_fichier)
    df.to_csv(chemin, index=False, encoding="utf-8")
    print(f"  -> {chemin} ({len(df)} lignes)")


def exporter_niveau(engine, requetes, nom_requete, avec_surface, fichier):
    """Pour une échelle donnée : lance la requête SQL, calcule les
    indicateurs et exporte le résultat en CSV."""
    df = lire(engine, requetes[nom_requete])
    df = construire_stats(df, avec_surface)
    exporter_csv(df, fichier)
    return df


# ---------------------------------------------------------------------------
# Programme principal
# ---------------------------------------------------------------------------

def main():
    """Crée la vue d'analyse, puis exporte les statistiques des trois
    échelles et le CO2 par espèce."""
    engine = get_engine()
    requetes = charger_requetes(FICHIER_REQUETES)

    executer(engine, requetes["vue"])
    print("\n=== Exports ===")

    exporter_niveau(engine, requetes, "stats_quartier", True, "stats_quartier.csv")
    exporter_niveau(engine, requetes, "stats_arrondissement", True, "stats_arrondissement.csv")
    exporter_niveau(engine, requetes, "stats_domanialite", False, "stats_domanialite.csv")

    df = lire(engine, requetes["co2_par_espece"])
    exporter_csv(df, "co2_par_espece.csv")

    print("\nTerminé.")


# Lance main() seulement si on exécute ce fichier directement (pas s'il est importé)
if __name__ == "__main__":
    main()
