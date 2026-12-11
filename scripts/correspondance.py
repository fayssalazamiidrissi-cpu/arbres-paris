import pandas as pd
import os

SYNONYMES = {
    "platanus x hispanica": "platanus x acerifolia",
    "styphnolobium japonicum": "sophora japonica",
}

def charger_clean():
    arbres =  pd.read_csv("data/clean/arbres_clean.csv",sep=";",encoding="utf-8-sig")
    arbo = pd.read_csv("data/clean/arboclimat_clean.csv", sep=";", encoding="utf-8-sig")
    return arbres, arbo

def  lister_especes(arbres):
   return arbres.groupby(["genre","espece"],dropna=False).size().reset_index(name="nb_arbres") 

def ajouter_taxon(especes):
    especes["taxon"] = especes["genre"] + " " + especes["espece"]
    especes["taxon"] = especes["taxon"].replace(SYNONYMES)
    return especes

def correspondance_exacte(especes,arbo):
    return pd.merge(especes, arbo[["taxon", "note_stockage", "resilience"]], on="taxon", how="left")

def marquer_type(especes):
    trouve = especes["note_stockage"].notna()
    especes["type_correspondance"] = "aucune"
    especes.loc[trouve, "type_correspondance"] = "exacte"
    especes.loc[trouve & especes["taxon"].isin(SYNONYMES.values()), "type_correspondance"] = "synonyme"
    return especes

def correspondance_genre(especes, arbo):
    # 1. moyenne des notes par genre dans Arboclimat
    moyennes = arbo.groupby("genre")[["note_stockage", "resilience"]].mean().reset_index()
    moyennes = moyennes.rename(columns={"note_stockage": "note_genre",
                                        "resilience": "resilience_genre"})

    # 2. on colle les moyennes du genre à chaque espèce de Paris
    especes = pd.merge(especes, moyennes, on="genre", how="left")

    # 3. pour les espèces pas trouvées dont le genre existe dans Arboclimat
    a_completer = (especes["type_correspondance"] == "aucune") & especes["note_genre"].notna()
    especes.loc[a_completer, "note_stockage"] = especes.loc[a_completer, "note_genre"]
    especes.loc[a_completer, "resilience"] = especes.loc[a_completer, "resilience_genre"]
    especes.loc[a_completer, "type_correspondance"] = "genre"

    # 4. on supprime les colonnes temporaires
    especes = especes.drop(columns=["note_genre", "resilience_genre"])
    return especes

def sauvegarder(df, nom_fichier):
    os.makedirs("data/clean",exist_ok=True)
    df.to_csv("data/clean/"+nom_fichier,sep=";", index=False, encoding="utf-8-sig")


def main():
    arbres, arbo = charger_clean()
    especes = lister_especes(arbres)
    especes = ajouter_taxon(especes)
    especes = correspondance_exacte(especes, arbo)
    especes = marquer_type(especes)
    especes = correspondance_genre(especes, arbo)
    sauvegarder(especes, "correspondance.csv")

    # contrôle qualité : nombre d'arbres par type de correspondance
    print(especes.groupby("type_correspondance")["nb_arbres"].sum())


# lance main() seulement si on exécute ce fichier directement
if __name__ == "__main__":
    main()