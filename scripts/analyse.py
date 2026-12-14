"""analyses.py : calcul des indicateurs CO2 et robustesse, export des CSV pour QGIS.

Étapes du script :
    1. se connecter à la base et lire les requêtes de requetes.sql
    2. créer la vue v_arbre_analyse (une ligne par arbre avec indice CO2 et robustesse)
    3. afficher des contrôles qualité
    4. pour chaque niveau (quartier, arrondissement, type d'espace) :
       requête SQL -> pourcentages et moyennes (pandas) -> classes 1 à 5 -> CSV
    5. exporter aussi le CO2 par espèce

Lancement :  python analyses.py
Programmation sans POO : uniquement des fonctions.
"""
import os
import re

import pandas as pd
from sqlalchemy import text

from utils import get_engine


# dossier du projet = le dossier au-dessus de scripts/
DOSSIER_PROJET = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FICHIER_REQUETES = os.path.join(DOSSIER_PROJET, "sql", "requetes.sql")
DOSSIER_EXPORT = os.path.join(DOSSIER_PROJET, "data", "exports")
NB_CLASSES = 5
METHODE_CLASSES = "quantiles"  # "quantiles" ou "jenks" (jenks demande : pip install mapclassify)

# Ordre des colonnes demandé dans le récap (les colonnes absentes sont ignorées)
COLONNES_EXPORT = [
    "id_zone", "nom_zone", "nb_arbres", "nb_reconnus", "pct_reconnus",
    "nb_arbres_co2", "co2_total", "co2_moyen", "surface_ha", "co2_ha",
    "pct_adaptees", "pct_incertaines", "pct_non_renseignees",
    "classe_co2", "classe_robustesse",
]


# ---------------------------------------------------------------- lecture SQL

def charger_requetes(chemin):
    """Lit requetes.sql et retourne un dictionnaire {nom_du_bloc: requete}."""
    with open(chemin, encoding="utf-8") as f:
        contenu = f.read()
    morceaux = re.split(r"^-- name:\s*(\w+)\s*$", contenu, flags=re.MULTILINE)
    requetes = {}
    # morceaux = [texte avant, nom1, requete1, nom2, requete2, ...]
    for nom, corps in zip(morceaux[1::2], morceaux[2::2]):
        requetes[nom] = corps.strip().rstrip(";")
    return requetes


def executer(engine, sql):
    """Exécute une requête sans résultat (ex : création de la vue)."""
    with engine.begin() as conn:
        conn.execute(text(sql))


def lire(engine, sql):
    """Exécute une requête SELECT et retourne un DataFrame pandas."""
    return pd.read_sql(text(sql), engine)


# ------------------------------------------------------------ calculs pandas

def diviser(numerateur, denominateur):
    """Division qui donne NaN (et non une erreur ou inf) quand le dénominateur est 0."""
    return numerateur / denominateur.where(denominateur > 0)


def ajouter_indicateurs(df, avec_surface):
    """Ajoute pourcentages, moyenne CO2 et CO2 par hectare à partir des comptages SQL."""
    df["pct_reconnus"] = 100 * diviser(df["nb_reconnus"], df["nb_arbres"])
    df["co2_moyen"] = diviser(df["co2_total"], df["nb_arbres_co2"])
    df["pct_adaptees"] = 100 * diviser(df["nb_adaptees"], df["nb_arbres"])
    df["pct_incertaines"] = 100 * diviser(df["nb_incertaines"], df["nb_arbres"])
    df["pct_non_renseignees"] = 100 * diviser(df["nb_non_renseignees"], df["nb_arbres"])
    if avec_surface:
        df["co2_ha"] = diviser(df["co2_total"], df["surface_ha"])
    return df


def classer(serie, nb_classes=NB_CLASSES, methode=METHODE_CLASSES):
    """Découpe une colonne en classes numérotées de 1 (faible) à nb_classes (fort).

    Les valeurs vides restent vides. Si la colonne n'a pas assez de valeurs
    différentes, certaines classes peuvent disparaître (duplicates='drop').
    """
    resultat = pd.Series(pd.NA, index=serie.index, dtype="Int64")
    valeurs = serie.dropna()
    if valeurs.nunique() < 2:
        return resultat
    if methode == "jenks":
        import mapclassify
        k = min(nb_classes, valeurs.nunique())
        classes = mapclassify.NaturalBreaks(valeurs.to_numpy(), k=k).yb + 1
    else:
        classes = pd.qcut(valeurs, nb_classes, labels=False, duplicates="drop") + 1
    resultat.loc[valeurs.index] = classes
    return resultat


def construire_stats(df, avec_surface):
    """Enchaîne indicateurs et classes. Retourne le tableau final prêt à exporter."""
    df = ajouter_indicateurs(df, avec_surface)
    # Classe CO2 : sur co2_ha pour les zones (quartier, arrondissement),
    # sur co2_moyen pour la domanialité (pas de surface).
    colonne_co2 = "co2_ha" if avec_surface else "co2_moyen"
    df["classe_co2"] = classer(df[colonne_co2])
    df["classe_robustesse"] = classer(df["pct_adaptees"])
    colonnes = [c for c in COLONNES_EXPORT if c in df.columns]
    df = df[colonnes].copy()
    # arrondi des valeurs décimales pour des CSV lisibles
    for col in ["pct_reconnus", "pct_adaptees", "pct_incertaines", "pct_non_renseignees"]:
        df[col] = df[col].round(2)
    for col in ["co2_total", "co2_moyen", "co2_ha"]:
        if col in df.columns:
            df[col] = df[col].round(1)
    return df


def exporter_csv(df, nom_fichier):
    """Écrit le CSV (séparateur virgule, point décimal, UTF-8) dans data/exports/."""
    os.makedirs(DOSSIER_EXPORT, exist_ok=True)
    chemin = os.path.join(DOSSIER_EXPORT, nom_fichier)
    df.to_csv(chemin, index=False, encoding="utf-8")
    print(f"  -> {chemin} ({len(df)} lignes)")


# ------------------------------------------------------------- étapes du script

def controle_qualite(engine, requetes):
    """Affiche les contrôles à regarder avant de faire confiance aux résultats."""
    print("\n=== Contrôle qualité ===")
    print("\nType de correspondance (nombre d'arbres) :")
    print(lire(engine, requetes["controle_correspondance"]).to_string(index=False))
    print("\nCirconférences :")
    print(lire(engine, requetes["controle_circonference"]).to_string(index=False))
    print("\nEspèces non trouvées (top 20) :")
    print(lire(engine, requetes["especes_non_trouvees"]).to_string(index=False))


def exporter_niveau(engine, requetes, nom_requete, avec_surface, fichier):
    """Fait toute la chaîne pour un niveau : SQL -> pandas -> classes -> CSV."""
    df = lire(engine, requetes[nom_requete])
    df = construire_stats(df, avec_surface)
    exporter_csv(df, fichier)
    return df


def main():
    engine = get_engine()
    requetes = charger_requetes(FICHIER_REQUETES)

    executer(engine, requetes["vue"])
    controle_qualite(engine, requetes)

    print("\n=== Exports ===")
    exporter_niveau(engine, requetes, "stats_quartier", True, "stats_quartier.csv")
    exporter_niveau(engine, requetes, "stats_arrondissement", True, "stats_arrondissement.csv")
    exporter_niveau(engine, requetes, "stats_domanialite", False, "stats_domanialite.csv")
    exporter_csv(lire(engine, requetes["co2_par_espece"]), "co2_par_espece.csv")

    print("\nTerminé.")


if __name__ == "__main__":
    main()