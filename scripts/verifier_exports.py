"""
verifier_exports.py
Contrôle automatique des fichiers CSV produits par analyse.py (data/exports).

Vérifie pour chaque fichier : les colonnes, le nombre de lignes, l'absence de
doublons, le total d'arbres, la cohérence des comptages et des pourcentages,
et les classes de 1 à 5. Vérifie aussi que le CO2 total est le même dans les
trois fichiers. Affiche OK ou ERREUR pour chaque contrôle.

Lancement :  py scripts/verifier_exports.py
Optionnel :  py scripts/verifier_exports.py 195301   (nombre total d'arbres attendu)
"""

import os
import sys

import pandas as pd


DOSSIER_PROJET = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOSSIER_EXPORT = os.path.join(DOSSIER_PROJET, "data", "exports")

# Nombre total d'arbres attendu : 195 301 par défaut, ou la valeur donnée au lancement
TOTAL_ATTENDU = int(sys.argv[1]) if len(sys.argv) > 1 else 195301

# Colonnes attendues dans les fichiers de statistiques, dans cet ordre
COLONNES_ZONES = [
    "id_zone", "nom_zone", "nb_arbres", "nb_reconnus", "pct_reconnus",
    "nb_arbres_co2", "co2_total", "co2_moyen", "surface_ha", "co2_ha",
    "pct_adaptees", "pct_incertaines", "pct_non_renseignees",
    "classe_co2", "classe_robustesse",
]

# Fichier -> (nombre de lignes attendu, ou None si non vérifié ; la zone a-t-elle une surface ?)
FICHIERS = {
    "stats_quartier.csv": (80, True),
    "stats_arrondissement.csv": (20, True),
    "stats_domanialite.csv": (None, False),
}

# Résultats partagés entre les fonctions
problemes = []   # messages des contrôles en erreur
totaux = {}      # fichier -> (nombre d'arbres, CO2 total)


def verifier(condition, message):
    """Affiche OK ou ERREUR devant le message, et garde la liste des erreurs."""
    print(("  OK      " if condition else "  ERREUR  ") + message)
    if not condition:
        problemes.append(message)


def controler_fichier(nom, nb_lignes, avec_surface):
    """Lance tous les contrôles sur un fichier de statistiques
    (quartier, arrondissement ou type d'espace)."""
    print(f"\n{nom}")
    chemin = os.path.join(DOSSIER_EXPORT, nom)
    if not os.path.exists(chemin):
        verifier(False, "fichier introuvable")
        return
    df = pd.read_csv(chemin)

    # Structure du fichier
    attendues = [c for c in COLONNES_ZONES if avec_surface or c not in ("surface_ha", "co2_ha")]
    verifier(list(df.columns) == attendues, "colonnes présentes et dans le bon ordre")
    if nb_lignes:
        verifier(len(df) == nb_lignes, f"{nb_lignes} lignes (trouvé : {len(df)})")
    verifier(df["id_zone"].is_unique, "id_zone sans doublon")

    # Chaque arbre doit être compté une fois et une seule
    totaux[nom] = (df["nb_arbres"].sum(), df["co2_total"].sum())
    verifier(totaux[nom][0] == TOTAL_ATTENDU,
             f"somme de nb_arbres = {TOTAL_ATTENDU} (trouvé : {totaux[nom][0]})")

    # Cohérence des comptages et des pourcentages
    verifier((df["nb_reconnus"] <= df["nb_arbres"]).all(), "nb_reconnus <= nb_arbres")
    verifier((df["nb_arbres_co2"] <= df["nb_reconnus"]).all(), "nb_arbres_co2 <= nb_reconnus")

    somme = (df["pct_adaptees"] + df["pct_incertaines"] + df["pct_non_renseignees"]).dropna()
    verifier(((somme - 100).abs() < 0.1).all(), "pct_adaptees + incertaines + non renseignées = 100")

    # Classes des cartes
    for col in ["classe_co2", "classe_robustesse"]:
        valeurs = set(df[col].dropna().astype(int))
        verifier(valeurs <= {1, 2, 3, 4, 5}, f"{col} entre 1 et 5 (valeurs : {sorted(valeurs)})")
        print(f"            répartition de {col} : {df[col].value_counts().sort_index().to_dict()}")

    # Valeurs anormales
    numeriques = df.select_dtypes("number")
    verifier(not numeriques.isin([float("inf"), float("-inf")]).any().any(), "aucune valeur infinie")
    if avec_surface:
        verifier(df["surface_ha"].notna().all() and (df["surface_ha"] > 0).all(),
                 "surface_ha renseignée et > 0 partout")

    print(f"            pct_reconnus : min {df['pct_reconnus'].min()}, "
          f"moyenne {df['pct_reconnus'].mean():.1f}")


def main():
    """Contrôle les trois fichiers de statistiques, compare leurs totaux de CO2,
    affiche le top 3 des espèces et le bilan final."""
    for nom, (nb_lignes, avec_surface) in FICHIERS.items():
        controler_fichier(nom, nb_lignes, avec_surface)

    # Le CO2 total de Paris doit être le même, quelle que soit l'échelle
    print("\nCohérence entre les fichiers")
    co2 = [t[1] for t in totaux.values()]
    if len(co2) > 1:
        verifier(max(co2) - min(co2) <= 0.001 * max(co2) + len(co2),
                 "co2_total identique dans les trois fichiers (à l'arrondi près)")

    print("\nco2_par_espece.csv")
    chemin = os.path.join(DOSSIER_EXPORT, "co2_par_espece.csv")
    if os.path.exists(chemin):
        especes = pd.read_csv(chemin)
        print("  Top 3 des espèces par CO2 :")
        print(especes.head(3).to_string(index=False))
        verifier(especes["nb_arbres"].sum() == TOTAL_ATTENDU, "somme de nb_arbres = total attendu")

    print("\n" + ("Tout est bon." if not problemes else f"{len(problemes)} problème(s) à regarder."))


# Lance main() seulement si on exécute ce fichier directement (pas s'il est importé)
if __name__ == "__main__":
    main()
