"""
nettoyage.py
Étape 1 du projet : nettoyage des données brutes.

Lit les fichiers d'origine dans data/raw :
    - les-arbres.csv               : inventaire des arbres de Paris
    - arbre_zone.csv               : quartier et arrondissement de chaque arbre (partie SIG)
    - BDD choix des essences.csv   : référentiel Arboclimat de l'ADEME

Écrit les fichiers nettoyés dans data/clean :
    - arbres_clean.csv
    - arboclimat_clean.csv
"""

import os

import pandas as pd


# Corrections du fichier Arboclimat : fautes de frappe et noms d'auteurs
# botaniques collés au nom de l'espèce. Sans elles, ces essences ne
# pourraient pas être reliées aux arbres de Paris.
CORRECTIONS_ARBOCLIMAT = {
    "acer campestris": "acer campestre",
    "betula pendula roth.": "betula pendula",
    "crataegus laevigata (poiret)": "crataegus laevigata",
    "quercus petraea lieblein": "quercus petraea",
    "salix atrocinerea brot.": "salix atrocinerea",
    "salix triandra l.": "salix triandra",
    "salix viminalis l.": "salix viminalis",
    "ulmus glabra huds.": "ulmus glabra",
    "ulmus minor mill.": "ulmus minor",
    "pyrus caleryana ' chanticleer'": "pyrus calleryana",
    "ginko biloba": "ginkgo biloba",
    "thuya occidentalis": "thuja occidentalis",
    "pinus nigra ssp. nigra": "pinus nigra subsp. nigra",
}


# ---------------------------------------------------------------------------
# Arbres de Paris
# ---------------------------------------------------------------------------

def charger_arbres():
    """Lit l'inventaire brut des arbres de Paris."""
    return pd.read_csv("data/raw/les-arbres.csv", sep=";", encoding="utf-8-sig")


def nettoyer_arbres(df):
    """Garde uniquement les colonnes utiles au projet et les renomme
    en minuscules, sans espaces ni accents (plus simple pour le SQL)."""
    colonnes = df[["IDBASE", "DOMANIALITE", "LIBELLE FRANCAIS",
                   "GENRE", "ESPECE", "CIRCONFERENCE (cm)",
                   "HAUTEUR (m)", "geo_point_2d", "ARRONDISSEMENT"]]
    df = colonnes.rename(columns={"IDBASE": "idbase",
                                  "DOMANIALITE": "domanialite",
                                  "LIBELLE FRANCAIS": "libelle_fr",
                                  "GENRE": "genre",
                                  "ESPECE": "espece",
                                  "CIRCONFERENCE (cm)": "circonference",
                                  "HAUTEUR (m)": "hauteur",
                                  "geo_point_2d": "geo_point",
                                  "ARRONDISSEMENT": "arrondissement"})
    return df


def separer_coordonnees(df):
    """Sépare la colonne geo_point ("lat, lon") en deux colonnes
    numériques lat et lon, puis supprime la colonne d'origine."""
    coords = df["geo_point"].str.split(", ", expand=True)
    df["lat"] = coords[0].astype(float)
    df["lon"] = coords[1].astype(float)
    df = df.drop(columns=["geo_point"])
    return df


def charger_zones():
    """Lit le fichier produit par la partie SIG, qui donne pour chaque
    arbre de Paris son quartier (c_qu) et son arrondissement (c_ar)."""
    return pd.read_csv("data/raw/arbre_zone.csv", sep=";", encoding="utf-8-sig")


def ajouter_zones(df, zones):
    """Ajoute le quartier et l'arrondissement à chaque arbre.
    Jointure interne sur l'identifiant : les arbres de banlieue, absents
    du fichier des zones, sont retirés. Il reste les arbres de Paris."""
    return pd.merge(df, zones, on="idbase", how="inner")


def marquer_circonference(df):
    """Ajoute une colonne circonference_valide (True si la circonférence
    est > 0). Les arbres à 0 sont gardés, mais exclus du calcul du CO2."""
    df["circonference_valide"] = df["circonference"] > 0
    return df


def normaliser_nom(serie):
    """Met des noms d'espèces au même format : minuscules, sans espaces
    au début et à la fin, et un seul espace entre les mots."""
    return serie.str.lower().str.strip().str.replace(r"\s+", " ", regex=True)


def nettoyer_especes(df):
    """Normalise le genre et l'espèce des arbres de Paris."""
    df["genre"] = normaliser_nom(df["genre"])
    df["espece"] = normaliser_nom(df["espece"])
    return df


# ---------------------------------------------------------------------------
# Arboclimat
# ---------------------------------------------------------------------------

def charger_arboclimat():
    """Lit le référentiel Arboclimat (68 essences notées)."""
    return pd.read_csv("data/raw/BDD choix des essences.csv", sep=",", encoding="utf-8-sig")


def nettoyer_arboclimat(df):
    """Renomme les colonnes d'Arboclimat, normalise le nom de l'essence
    (taxon) et applique les corrections de CORRECTIONS_ARBOCLIMAT."""
    df = df.rename(columns={"Taxon": "taxon",
                            "Nom commun": "nom_commun",
                            "Classification": "classification",
                            "Hauteur ": "classe_hauteur",   # espace en trop dans le fichier d'origine
                            "Stockage de carbone": "note_stockage",
                            "Résilience de l'essence": "resilience",
                            "Impact sur les ICU": "impact_chaleur",
                            "Impact sur la biodiversité": "impact_biodiversite",
                            "Impact sur la qualité de l'air": "impact_qualite_air",
                            "Potentiel allergisant": "potentiel_allergisant",
                            "Valeur Moyenne": "valeur_moyenne",
                            "Nbre de valeurs": "nb_valeurs"})
    df["taxon"] = normaliser_nom(df["taxon"])
    df["taxon"] = df["taxon"].replace(CORRECTIONS_ARBOCLIMAT)
    return df


def separer_genre_espece(df):
    """Découpe le taxon ("acer campestre") en genre ("acer") et espèce
    ("campestre"), pour pouvoir le comparer aux arbres de Paris."""
    morceaux = df["taxon"].str.split(" ", n=1, expand=True)
    df["genre"] = morceaux[0]
    df["espece"] = morceaux[1]
    return df


# ---------------------------------------------------------------------------
# Sauvegarde et programme principal
# ---------------------------------------------------------------------------

def sauvegarder(df, nom_fichier):
    """Enregistre un tableau dans data/clean. L'encodage utf-8-sig
    permet d'afficher correctement les accents dans Excel."""
    os.makedirs("data/clean", exist_ok=True)
    df.to_csv("data/clean/" + nom_fichier, sep=";", index=False, encoding="utf-8-sig")


def main():
    """Enchaîne toutes les étapes du nettoyage et affiche la taille
    des fichiers obtenus (lignes, colonnes)."""
    # Arbres de Paris
    df = charger_arbres()
    df = nettoyer_arbres(df)
    df = separer_coordonnees(df)
    zones = charger_zones()
    df = ajouter_zones(df, zones)
    df = marquer_circonference(df)
    df = nettoyer_especes(df)
    sauvegarder(df, "arbres_clean.csv")
    print("arbres :", df.shape)

    # Arboclimat
    arbo = charger_arboclimat()
    arbo = nettoyer_arboclimat(arbo)
    arbo = separer_genre_espece(arbo)
    sauvegarder(arbo, "arboclimat_clean.csv")
    print("arboclimat :", arbo.shape)


# Lance main() seulement si on exécute ce fichier directement (pas s'il est importé)
if __name__ == "__main__":
    main()
