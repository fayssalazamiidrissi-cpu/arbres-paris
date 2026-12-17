"""
correspondance.py
Étape 2 du projet : correspondance entre les espèces de Paris et Arboclimat.

Chaque espèce de Paris reçoit une note de stockage et une note de résilience,
en essayant dans cet ordre :
    1. synonyme  : même arbre sous un autre nom botanique (ex. le platane)
    2. exacte    : même genre et même espèce dans Arboclimat
    3. genre     : moyenne des essences du même genre dans Arboclimat
    4. aucune    : ni l'espèce ni le genre ne sont dans Arboclimat

Lit  : data/clean/arbres_clean.csv et data/clean/arboclimat_clean.csv
Écrit : data/clean/correspondance.csv (une ligne par espèce)
"""

import os

import pandas as pd


# Espèces qui ont deux noms botaniques : nom utilisé à Paris -> nom utilisé dans Arboclimat
SYNONYMES = {
    "platanus x hispanica": "platanus x acerifolia",
    "styphnolobium japonicum": "sophora japonica",
}


def charger_clean():
    """Lit les deux fichiers produits par nettoyage.py."""
    arbres = pd.read_csv("data/clean/arbres_clean.csv", sep=";", encoding="utf-8-sig")
    arbo = pd.read_csv("data/clean/arboclimat_clean.csv", sep=";", encoding="utf-8-sig")
    return arbres, arbo


def lister_especes(arbres):
    """Renvoie la liste des espèces de Paris (couples genre / espèce),
    avec le nombre d'arbres de chacune. dropna=False garde aussi les
    arbres dont l'espèce n'est pas renseignée."""
    return arbres.groupby(["genre", "espece"], dropna=False).size().reset_index(name="nb_arbres")


def ajouter_taxon(especes):
    """Crée le nom complet "genre espèce" (taxon), comme dans Arboclimat,
    puis remplace les synonymes par le nom utilisé dans Arboclimat."""
    especes["taxon"] = especes["genre"] + " " + especes["espece"]
    especes["taxon"] = especes["taxon"].replace(SYNONYMES)
    return especes


def correspondance_exacte(especes, arbo):
    """Récupère les notes d'Arboclimat pour les espèces dont le taxon est
    identique. Jointure à gauche : toutes les espèces sont gardées, celles
    qui ne sont pas trouvées ont des notes vides."""
    return pd.merge(especes, arbo[["taxon", "note_stockage", "resilience"]], on="taxon", how="left")


def marquer_type(especes):
    """Indique comment chaque espèce a obtenu sa note : "exacte",
    "synonyme" (trouvée grâce à la table SYNONYMES) ou "aucune"."""
    trouve = especes["note_stockage"].notna()
    especes["type_correspondance"] = "aucune"
    especes.loc[trouve, "type_correspondance"] = "exacte"
    especes.loc[trouve & especes["taxon"].isin(SYNONYMES.values()), "type_correspondance"] = "synonyme"
    return especes


def correspondance_genre(especes, arbo):
    """Pour les espèces encore sans note, prend la moyenne des notes des
    essences du même genre dans Arboclimat (si ce genre y existe)."""
    # Moyenne des notes par genre dans Arboclimat
    moyennes = arbo.groupby("genre")[["note_stockage", "resilience"]].mean().reset_index()
    moyennes = moyennes.rename(columns={"note_stockage": "note_genre",
                                        "resilience": "resilience_genre"})

    # On ajoute ces moyennes à chaque espèce de Paris, selon son genre
    especes = pd.merge(especes, moyennes, on="genre", how="left")

    # Espèces sans note dont le genre existe dans Arboclimat : on prend la moyenne
    a_completer = (especes["type_correspondance"] == "aucune") & especes["note_genre"].notna()
    especes.loc[a_completer, "note_stockage"] = especes.loc[a_completer, "note_genre"]
    especes.loc[a_completer, "resilience"] = especes.loc[a_completer, "resilience_genre"]
    especes.loc[a_completer, "type_correspondance"] = "genre"

    # Les colonnes de moyennes ne servaient qu'au calcul
    especes = especes.drop(columns=["note_genre", "resilience_genre"])
    return especes


def sauvegarder(df, nom_fichier):
    """Enregistre un tableau dans data/clean (utf-8-sig pour les accents dans Excel)."""
    os.makedirs("data/clean", exist_ok=True)
    df.to_csv("data/clean/" + nom_fichier, sep=";", index=False, encoding="utf-8-sig")


def main():
    """Enchaîne les étapes de la correspondance, enregistre le résultat
    et affiche le nombre d'arbres par type de correspondance (contrôle)."""
    arbres, arbo = charger_clean()
    especes = lister_especes(arbres)
    especes = ajouter_taxon(especes)
    especes = correspondance_exacte(especes, arbo)
    especes = marquer_type(especes)
    especes = correspondance_genre(especes, arbo)
    sauvegarder(especes, "correspondance.csv")

    print(especes.groupby("type_correspondance")["nb_arbres"].sum())


# Lance main() seulement si on exécute ce fichier directement (pas s'il est importé)
if __name__ == "__main__":
    main()
