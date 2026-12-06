import pandas as pd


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

df = charger_arbres()
df = nettoyer_arbres(df)
print(df.shape)     # (nb de lignes, nb de colonnes)
print(df.columns)   # le nom des colonnes
print(df.head())    # les 5 premières lignes