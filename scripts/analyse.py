
import os
import re

import pandas as pd
from sqlalchemy import text

from utils import get_engine


DOSSIER_PROJET = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FICHIER_REQUETES = os.path.join(DOSSIER_PROJET, "sql", "requetes.sql")
DOSSIER_EXPORT = os.path.join(DOSSIER_PROJET, "data", "exports")

NB_CLASSES = 5
METHODE_CLASSES = "quantiles"  # ou "jenks"

COLONNES_EXPORT = [
    "id_zone", "nom_zone", "nb_arbres", "nb_reconnus", "pct_reconnus",
    "nb_arbres_co2", "co2_total", "co2_moyen", "surface_ha", "co2_ha",
    "pct_adaptees", "pct_incertaines", "pct_non_renseignees",
    "classe_co2", "classe_robustesse",
]


def charger_requetes(chemin):
    """Charge les différentes requêtes du fichier SQL."""
    with open(chemin, encoding="utf-8") as f:
        contenu = f.read()

    morceaux = re.split(r"^-- name:\s*(\w+)\s*$", contenu, flags=re.MULTILINE)

    requetes = {}
    for nom, corps in zip(morceaux[1::2], morceaux[2::2]):
        requetes[nom] = corps.strip().rstrip(";")

    return requetes


def executer(engine, sql):
    """Exécute une requête SQL."""
    with engine.begin() as conn:
        conn.execute(text(sql))


def lire(engine, sql):
    """Récupère le résultat d'une requête dans un DataFrame."""
    return pd.read_sql(text(sql), engine)


def diviser(numerateur, denominateur):
    """Évite les divisions par zéro."""
    return numerateur / denominateur.where(denominateur > 0)


def ajouter_indicateurs(df, avec_surface):
    """Calcule les différents indicateurs pour chaque zone."""
    df["pct_reconnus"] = 100 * diviser(df["nb_reconnus"], df["nb_arbres"])
    df["co2_moyen"] = diviser(df["co2_total"], df["nb_arbres_co2"])

    df["pct_adaptees"] = 100 * diviser(df["nb_adaptees"], df["nb_arbres"])
    df["pct_incertaines"] = 100 * diviser(df["nb_incertaines"], df["nb_arbres"])
    df["pct_non_renseignees"] = 100 * diviser(
        df["nb_non_renseignees"], df["nb_arbres"]
    )

    if avec_surface:
        df["co2_ha"] = diviser(df["co2_total"], df["surface_ha"])

    return df


def classer(serie, nb_classes=NB_CLASSES, methode=METHODE_CLASSES):
    """Répartit les valeurs en classes de 1 à 5."""
    resultat = pd.Series(pd.NA, index=serie.index, dtype="Int64")
    valeurs = serie.dropna()

    if valeurs.nunique() < 2:
        return resultat

    if methode == "jenks":
        import mapclassify

        k = min(nb_classes, valeurs.nunique())
        classes = mapclassify.NaturalBreaks(valeurs.to_numpy(), k=k).yb + 1
    else:
        classes = pd.qcut(
            valeurs,
            nb_classes,
            labels=False,
            duplicates="drop"
        ) + 1

    resultat.loc[valeurs.index] = classes

    return resultat


def construire_stats(df, avec_surface):
    """Prépare les statistiques avant leur export."""
    df = ajouter_indicateurs(df, avec_surface)

    if avec_surface:
        colonne_co2 = "co2_ha"
    else:
        colonne_co2 = "co2_moyen"

    df["classe_co2"] = classer(df[colonne_co2])
    df["classe_robustesse"] = classer(df["pct_adaptees"])

    colonnes = [c for c in COLONNES_EXPORT if c in df.columns]
    df = df[colonnes].copy()

    for col in [
        "pct_reconnus",
        "pct_adaptees",
        "pct_incertaines",
        "pct_non_renseignees"
    ]:
        df[col] = df[col].round(2)

    for col in ["co2_total", "co2_moyen", "co2_ha"]:
        if col in df.columns:
            df[col] = df[col].round(1)

    return df


def exporter_csv(df, nom_fichier):
    """Enregistre un DataFrame au format CSV."""
    os.makedirs(DOSSIER_EXPORT, exist_ok=True)

    chemin = os.path.join(DOSSIER_EXPORT, nom_fichier)
    df.to_csv(chemin, index=False, encoding="utf-8")

    print(f"  -> {chemin} ({len(df)} lignes)")


def exporter_niveau(engine, requetes, nom_requete, avec_surface, fichier):
    """Récupère les données, calcule les indicateurs et exporte le résultat."""
    df = lire(engine, requetes[nom_requete])
    df = construire_stats(df, avec_surface)

    exporter_csv(df, fichier)

    return df


def main():
    engine = get_engine()
    requetes = charger_requetes(FICHIER_REQUETES)


    executer(engine, requetes["vue"])
    print("\n=== Exports ===")

    exporter_niveau(
        engine, requetes, "stats_quartier", True, "stats_quartier.csv"
    )

    exporter_niveau(
        engine, requetes, "stats_arrondissement", True,
        "stats_arrondissement.csv"
    )

    exporter_niveau(
        engine, requetes, "stats_domanialite", False,
        "stats_domanialite.csv"
    )

    df = lire(engine, requetes["co2_par_espece"])
    exporter_csv(df, "co2_par_espece.csv")

    print("\nTerminé.")


if __name__ == "__main__":
    main()
