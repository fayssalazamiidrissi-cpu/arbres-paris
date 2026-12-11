# nettoyage.py : lit les fichiers bruts (data/raw), les nettoie
# et enregistre des versions propres dans data/clean
# (arbres_clean.csv et arboclimat_clean.csv), prêtes pour l'import en base.
import pandas as pd
import os

    # corrections des fautes et des noms d'auteurs dans Arboclimat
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


def charger_arbres():
    return pd.read_csv("data/raw/les-arbres.csv",sep=";",encoding="utf-8-sig")

def nettoyer_arbres(df):
    #garder les colonnes qu'on veut 
    colums = df[["IDBASE","DOMANIALITE","LIBELLE FRANCAIS"
               ,"GENRE","ESPECE","CIRCONFERENCE (cm)"
               ,"HAUTEUR (m)","geo_point_2d","ARRONDISSEMENT"]]
    #les renommer
    df = colums.rename(columns={"IDBASE": "idbase", "DOMANIALITE": "domanialite"
                                  ,"LIBELLE FRANCAIS":"libelle_fr"
                                  ,"GENRE":"genre"
                                  ,"ESPECE":"espece"
                                  ,"CIRCONFERENCE (cm)":"circonference"
                                  ,"HAUTEUR (m)":"hauteur"
                                  ,"geo_point_2d":"geo_point"
                                  ,"ARRONDISSEMENT":"arrondissement"})
    return df

def separer_coordonnees(df):
    coords = df["geo_point"].str.split(", ",expand = True)
    df["lat"] = coords[0].astype(float)
    df["lon"] = coords[1].astype(float)
    df = df.drop(columns=["geo_point"])
    return df

def charger_zones():
    return pd.read_csv("data/raw/arbre_zone.csv",sep=";",encoding="utf-8-sig")

def ajouter_zones(df, zones):
    return pd.merge(df,zones,on="idbase",how="inner")

def marquer_circonference(df):
    df["circonference_valide"] = df["circonference"] > 0
    return df

def normaliser_nom(serie):
    return serie.str.lower().str.strip().str.replace(r"\s+", " ", regex=True)

def nettoyer_especes(df):
    df["genre"] = normaliser_nom(df["genre"])
    df["espece"] = normaliser_nom(df["espece"])
    return df 

def charger_arboclimat():
    return pd.read_csv("data/raw/BDD choix des essences.csv",sep=",",encoding="utf-8-sig")

def nettoyer_arboclimat(df):
    df = df.rename(columns={"Taxon": "taxon"
                        ,"Nom commun": "nom_commun"
                        ,"Classification": "classification"
                        ,"Hauteur ": "classe_hauteur"
                        ,"Stockage de carbone": "note_stockage"
                        ,"Résilience de l'essence": "resilience"
                        ,"Impact sur les ICU": "impact_chaleur"
                        ,"Impact sur la biodiversité": "impact_biodiversite"
                        ,"Impact sur la qualité de l'air": "impact_qualite_air"
                        ,"Potentiel allergisant": "potentiel_allergisant"
                        ,"Valeur Moyenne": "valeur_moyenne"
                        ,"Nbre de valeurs": "nb_valeurs"})
    df["taxon"] = normaliser_nom(df["taxon"])
    df["taxon"] = df["taxon"].replace(CORRECTIONS_ARBOCLIMAT)
    return df

def separer_genre_espece(df):
    morceaux = df["taxon"].str.split(" ",n=1,expand=True)
    df["genre"] = morceaux[0]
    df["espece"] = morceaux[1]
    return df 

def sauvegarder(df, nom_fichier):
    os.makedirs("data/clean",exist_ok=True)
    df.to_csv("data/clean/"+nom_fichier,sep=";", index=False, encoding="utf-8-sig")


#print(df.shape)     # (nb de lignes, nb de colonnes)
#print(df.columns)   # le nom des colonnes
#print(df.head())    # les 5 premières lignes

def main():
    # ---- arbres de Paris ----
    df = charger_arbres()
    df = nettoyer_arbres(df)
    df = separer_coordonnees(df)
    zones = charger_zones()
    df = ajouter_zones(df, zones)
    df = marquer_circonference(df)
    df = nettoyer_especes(df)
    sauvegarder(df, "arbres_clean.csv")
    print("arbres :", df.shape)

    # ---- arboclimat ----
    arbo = charger_arboclimat()
    arbo = nettoyer_arboclimat(arbo)
    arbo = separer_genre_espece(arbo)
    sauvegarder(arbo, "arboclimat_clean.csv")
    print("arboclimat :", arbo.shape)

# lance main() seulement si on exécute ce fichier directement (pas s'il est importé)
if __name__ == "__main__":
    main()