# Arbres de Paris : CO₂ et robustesse climatique

Mini-projet informatique de M1 Géomatique (GéoData Paris, décembre 2026), réalisé en groupe de 3.

**Question :** où, dans Paris, les arbres stockent-ils le plus de carbone, et où sont-ils le mieux adaptés au climat futur ?

On croise l'inventaire des arbres de la Ville de Paris (195 301 arbres) avec le référentiel **Arboclimat** de l'ADEME (68 essences notées), par quartier, par arrondissement et par type d'espace. Les données sont nettoyées en **Python (pandas)**, stockées dans une base **PostgreSQL**, analysées en SQL et cartographiées sous **QGIS**.

![Indice de stockage carbone par hectare, par quartier](resultats/Carte_CO2.png)

## Résultats clés

- **87,9 % des arbres** ont pu être reliés à une note Arboclimat (correspondance exacte, synonymes botaniques ou moyenne du genre).
- **Le platane commun représente 57 % de l'indice CO₂ de Paris**, alors qu'il ne compte que pour 19 % des arbres.
- **Seulement 24 % des arbres** sont d'une essence adaptée au climat futur, de 1 % à 37 % selon les quartiers.
- Les quartiers qui stockent le plus de carbone ne sont pas les mieux adaptés : les **Champs-Élysées** sont 3e pour le stockage, mais n'ont que 3 % d'essences adaptées.
- Les **alignements** (arbres de rue) stockent le plus, mais ne sont adaptés qu'à 16,5 %.

| Essences adaptées au climat | Arbres reconnus dans Arboclimat |
|---|---|
| ![Part d'essences adaptées, par quartier](resultats/Carte_Robustesse.png) | ![Part d'arbres reconnus, par quartier](resultats/Carte_Reconnaissance.png) |

Le rapport complet (méthode, résultats, recommandations) est dans [`resultats/`](resultats/).

## Chaîne de traitement

```
CSV bruts ──> nettoyage.py ──> correspondance.py ──> import_bdd.py ──> PostgreSQL ──> analyse.py ──> CSV ──> cartes QGIS
             (pandas)         (3 niveaux de         (6 tables,                       (vue SQL,
                               correspondance)        clés étrangères)                  indicateurs)
```

## Structure du projet

```
arbres-paris/
├── data/
│   ├── raw/            données brutes (non versionnées, voir « Récupérer les données »)
│   ├── clean/          données nettoyées, recréées par les scripts (pas sur Git)
│   └── exports/        CSV de résultats pour QGIS (produits par analyse.py)
├── docs/               sujet, diagramme de la base (modele_bdd.drawio / .png)
├── resultats/          cartes (PNG) et rapport (PDF)
├── scripts/
│   ├── nettoyage.py        nettoie les données brutes → data/clean/
│   ├── correspondance.py   relie les espèces de Paris à Arboclimat
│   ├── import_bdd.py       crée les tables et remplit la base
│   ├── analyse.py          calcule les indicateurs et produit les exports pour QGIS
│   ├── verifier_exports.py contrôle automatique des CSV de data/exports/
│   ├── utils.py            connexion à la base (SQLAlchemy), utilisée par analyse.py
│   └── test_connexion.py   teste la connexion à PostgreSQL
├── sql/
│   ├── create_tables.sql   création des 6 tables
│   └── requetes.sql        vue d'analyse, statistiques par zone, contrôles qualité
├── .env.example        modèle du fichier de connexion
└── requirements.txt    librairies Python
```

## Installation

**1. Prérequis**
- Python 3
- PostgreSQL (avec pgAdmin si besoin), et une base vide appelée `arbres_paris`
- Git

**2. Récupérer le projet**
```
git clone https://github.com/fayssalazamiidrissi-cpu/arbres-paris.git
cd arbres-paris
```

**3. Installer les librairies**

Windows :
```
py -m pip install -r requirements.txt
```
Linux :
```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

`requirements.txt` contient : `pandas`, `psycopg2-binary`, `python-dotenv`, `sqlalchemy`.

**4. Récupérer les données**

Les données brutes ne sont pas dans le dépôt (trop lourdes). Placer dans `data/raw/` :
- `les-arbres.csv` : inventaire des arbres, en open data sur opendata.paris.fr (jeu « Les arbres ») ;
- `BDD choix des essences.csv` : référentiel Arboclimat de l'ADEME ;
- `arbre_zone.csv`, `quartiers_surface.csv`, `arrondissements_surface.csv` : fichiers produits par la partie SIG (jointure spatiale et surfaces sous QGIS), disponibles sur demande.

**5. Créer le fichier `.env`**

Copier `.env.example`, renommer la copie en `.env` et y mettre son mot de passe PostgreSQL. Ce fichier n'est jamais envoyé sur GitHub.

```
DB_NAME=arbres_paris
DB_USER=postgres
DB_PASSWORD=ton_mot_de_passe_ici
DB_HOST=localhost
DB_PORT=5432
```

Tous les scripts (`import_bdd.py`, `utils.py`…) lisent ces mêmes noms de variables.

## Lancer les scripts

À lancer depuis la racine du projet, **dans cet ordre** (sous Linux, remplacer `py` par `python3`) :

```
py scripts/test_connexion.py
py scripts/nettoyage.py
py scripts/correspondance.py
py scripts/import_bdd.py
py scripts/analyse.py
py scripts/verifier_exports.py
```

`test_connexion.py` vérifie d'abord que le `.env` est correct (il affiche la version de PostgreSQL). `verifier_exports.py` contrôle à la fin les fichiers produits : il doit afficher « Tout est bon. »

| Script | Lit | Produit |
|---|---|---|
| `nettoyage.py` | `data/raw/` | `data/clean/arbres_clean.csv`, `data/clean/arboclimat_clean.csv` |
| `correspondance.py` | `data/clean/` | `data/clean/correspondance.csv` |
| `import_bdd.py` | `data/clean/` + surfaces | la base `arbres_paris` remplie |
| `analyse.py` | la base + `sql/requetes.sql` | la vue `v_arbre_analyse` et les CSV de `data/exports/` |
| `verifier_exports.py` | `data/exports/` | un bilan des contrôles (OK / ERREUR) |

`import_bdd.py` supprime et recrée les tables (et la vue d'analyse, qui en dépend) à chaque lancement : il peut être relancé sans risque de doublons. Il faut ensuite relancer `analyse.py`, qui recrée la vue.

Résultat attendu dans la base :

| Table | Lignes |
|---|---|
| arrondissement | 20 |
| quartier | 80 |
| type_espace | 10 |
| essence_arboclimat | 68 |
| espece | 1 001 |
| arbre | 195 301 |

## Résultats : les exports pour QGIS

`analyse.py` crée dans la base la vue **`v_arbre_analyse`** (une ligne par arbre, avec son indice CO₂ et sa classe de robustesse), puis écrit dans `data/exports/` :

| Fichier | Une ligne par | Jointure QGIS |
|---|---|---|
| `stats_quartier.csv` | quartier (80) | `id_zone` = `c_qu` |
| `stats_arrondissement.csv` | arrondissement (20) | `id_zone` = `c_ar` |
| `stats_domanialite.csv` | type d'espace (10) | pas de couche, tableau seul |
| `co2_par_espece.csv` | espèce | pas de couche, tableau seul |

Colonnes des fichiers de stats : `id_zone`, `nom_zone`, `nb_arbres`, `nb_reconnus`, `pct_reconnus`, `nb_arbres_co2`, `co2_total`, `co2_moyen`, `surface_ha`, `co2_ha`, `pct_adaptees`, `pct_incertaines`, `pct_non_renseignees`, `classe_co2`, `classe_robustesse`.

- `classe_co2` est calculée sur `co2_ha` (quartiers, arrondissements) ou sur `co2_moyen` (types d'espace, qui n'ont pas de surface)
- `pct_adaptees`, `pct_incertaines` et `pct_non_renseignees` sont calculés sur l'ensemble des arbres de la zone
- `classe_robustesse` est calculée sur `pct_adaptees`
- les classes vont de 1 (faible) à 5 (fort), découpées par **quantiles** (option Jenks possible dans `analyse.py`, avec `pip install mapclassify`)
- séparateur virgule, point décimal, UTF-8

## Modèle de la base

Diagramme complet : `docs/modele_bdd.png`.

```
arrondissement 1 ── * quartier 1 ── * arbre * ── 1 espece * ── 0..1 essence_arboclimat
                                          * ── 1 type_espace
```

**À savoir pour les requêtes :**
- les notes à utiliser pour les calculs (`note_stockage`, `resilience`) sont dans la table **espece** : c'est la note retenue après correspondance, y compris la moyenne du genre
- l'arrondissement d'un arbre se retrouve en passant par le quartier : `arbre.c_qu → quartier.c_ar`
- les arbres à circonférence nulle s'excluent avec `circonference > 0`
- `c_qu` (1 à 80) et `c_ar` (1 à 20) sont les mêmes codes que dans les couches QGIS

## Choix de traitement

- **Périmètre** : arbres situés dans Paris, bois de Boulogne et de Vincennes compris. Les arbres gérés par la Ville hors de Paris (92, 93, 94) sont exclus.
- **Correspondance des espèces** avec Arboclimat, dans cet ordre : synonyme botanique (ex. *Platanus × hispanica* = *Platanus × acerifolia*), nom exact, puis moyenne du genre. 87,9 % des arbres ont une note.
- **Indice CO₂** = note de stockage × circonférence². C'est un indice relatif, pas des tonnes.
- **Robustesse** : adaptée (résilience ≥ 3,5), incertaine (= 2,5), non renseignée (pas de note ou espèce sans correspondance).
- **Données manquantes** : 1 arbre sans genre (classé "inconnu") et 1 arbre sans type d'espace (classé "Non renseigné"). Les 6 597 arbres à circonférence nulle sont gardés, mais exclus de l'indice CO₂.

## Équipe

- **F. Azami Idrissi** : base de données (nettoyage, correspondance des espèces, modèle UML, PostgreSQL, import Python)
- **S. Bonami** : analyses (indicateurs, exports pour QGIS)
- **M.L. Wade** : SIG (jointure spatiale, surfaces, cartes)
