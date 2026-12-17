-- =============================================================================
-- requetes.sql
-- Requêtes de la partie Analyses, exécutées par scripts/analyse.py.
--
-- Chaque requête commence par une ligne "-- name: nom", qui permet à
-- analyse.py de la retrouver. Le SQL fait les comptages et les sommes ;
-- les pourcentages, les moyennes et les classes sont calculés ensuite avec pandas.
-- =============================================================================


-- name: vue
-- Vue v_arbre_analyse : une ligne par arbre, avec tout ce qu'il faut pour les
-- statistiques. Une vue ne copie aucune donnée, elle est recalculée à chaque
-- utilisation. Toutes les requêtes suivantes s'appuient dessus, ce qui garantit
-- la même logique pour les quartiers, les arrondissements et les types d'espace.
--
-- Colonnes calculées :
--   est_reconnu       : l'espèce a une correspondance dans Arboclimat
--   indice_co2        : note de stockage x circonférence² (indice relatif, pas des tonnes).
--                       Vide si l'arbre n'est pas reconnu, n'a pas de note ou a une
--                       circonférence nulle : il est exclu du CO2 sans être supprimé.
--                       CAST en double precision pour éviter un dépassement d'entier.
--   classe_robustesse : 'adaptee' si résilience >= 3,5, 'non_renseignee' si pas de note,
--                       'incertaine' sinon (le CASE s'arrête à la première condition vraie).
CREATE OR REPLACE VIEW v_arbre_analyse AS
SELECT
    a.idbase,
    a.c_qu,
    q.c_ar,
    t.libelle AS type_espace,
    e.id_espece,
    e.genre,
    e.nom_espece,
    e.type_correspondance,
    (e.type_correspondance <> 'aucune') AS est_reconnu,
    CASE
        WHEN e.type_correspondance <> 'aucune'
         AND a.circonference > 0
         AND e.note_stockage IS NOT NULL
        THEN CAST(e.note_stockage AS double precision)
             * POWER(CAST(a.circonference AS double precision), 2)
    END AS indice_co2,
    CASE
        WHEN e.type_correspondance = 'aucune' OR e.resilience IS NULL THEN 'non_renseignee'
        WHEN e.resilience >= 3.5 THEN 'adaptee'
        ELSE 'incertaine'
    END AS classe_robustesse
FROM arbre a
JOIN espece e      ON e.id_espece = a.id_espece
JOIN quartier q    ON q.c_qu = a.c_qu
JOIN type_espace t ON t.id_type_espace = a.id_type_espace;


-- name: stats_quartier
-- Une ligne par quartier (80 lignes) : nombres d'arbres et somme du CO2.
-- LEFT JOIN : on garde tous les quartiers, même un quartier sans arbre.
-- COUNT(v.idbase) ignore les valeurs vides (un quartier sans arbre donne 0) ;
-- COUNT(*) FILTER (WHERE ...) ne compte que les arbres qui vérifient la condition.
-- nb_arbres_co2 sert à calculer le CO2 moyen, surface_ha le CO2 par hectare.
SELECT
    q.c_qu AS id_zone,
    q.nom_quartier AS nom_zone,
    q.surface_ha,
    COUNT(v.idbase) AS nb_arbres,
    COUNT(*) FILTER (WHERE v.est_reconnu) AS nb_reconnus,
    COUNT(v.indice_co2) AS nb_arbres_co2,
    COALESCE(SUM(v.indice_co2), 0) AS co2_total,
    COUNT(*) FILTER (WHERE v.classe_robustesse = 'adaptee') AS nb_adaptees,
    COUNT(*) FILTER (WHERE v.classe_robustesse = 'incertaine') AS nb_incertaines,
    COUNT(*) FILTER (WHERE v.classe_robustesse = 'non_renseignee') AS nb_non_renseignees
FROM quartier q
LEFT JOIN v_arbre_analyse v ON v.c_qu = q.c_qu
GROUP BY q.c_qu, q.nom_quartier, q.surface_ha
ORDER BY q.c_qu;


-- name: stats_arrondissement
-- Même calcul, avec une ligne par arrondissement (20 lignes).
-- Les colonnes ont les mêmes noms que pour les quartiers : analyse.py traite
-- les trois échelles avec les mêmes fonctions.
SELECT
    ar.c_ar AS id_zone,
    ar.nom_arrondissement AS nom_zone,
    ar.surface_ha,
    COUNT(v.idbase) AS nb_arbres,
    COUNT(*) FILTER (WHERE v.est_reconnu) AS nb_reconnus,
    COUNT(v.indice_co2) AS nb_arbres_co2,
    COALESCE(SUM(v.indice_co2), 0) AS co2_total,
    COUNT(*) FILTER (WHERE v.classe_robustesse = 'adaptee') AS nb_adaptees,
    COUNT(*) FILTER (WHERE v.classe_robustesse = 'incertaine') AS nb_incertaines,
    COUNT(*) FILTER (WHERE v.classe_robustesse = 'non_renseignee') AS nb_non_renseignees
FROM arrondissement ar
LEFT JOIN v_arbre_analyse v ON v.c_ar = ar.c_ar
GROUP BY ar.c_ar, ar.nom_arrondissement, ar.surface_ha
ORDER BY ar.c_ar;


-- name: stats_domanialite
-- Même calcul, avec une ligne par type d'espace (10 lignes : alignement, jardin...).
-- Pas de surface : un type d'espace n'est pas une zone géographique,
-- donc pas de CO2 par hectare à cette échelle.
SELECT
    t.libelle AS id_zone,
    t.libelle AS nom_zone,
    COUNT(v.idbase) AS nb_arbres,
    COUNT(*) FILTER (WHERE v.est_reconnu) AS nb_reconnus,
    COUNT(v.indice_co2) AS nb_arbres_co2,
    COALESCE(SUM(v.indice_co2), 0) AS co2_total,
    COUNT(*) FILTER (WHERE v.classe_robustesse = 'adaptee') AS nb_adaptees,
    COUNT(*) FILTER (WHERE v.classe_robustesse = 'incertaine') AS nb_incertaines,
    COUNT(*) FILTER (WHERE v.classe_robustesse = 'non_renseignee') AS nb_non_renseignees
FROM type_espace t
LEFT JOIN v_arbre_analyse v ON v.type_espace = t.libelle
GROUP BY t.libelle
ORDER BY t.libelle;


-- name: co2_par_espece
-- CO2 total par espèce, du plus grand au plus petit (sert au rapport, par
-- exemple pour montrer le poids du platane, pas aux cartes).
-- NULLS LAST place à la fin les espèces sans CO2 (non reconnues).
SELECT
    genre,
    nom_espece,
    COUNT(*) AS nb_arbres,
    COUNT(indice_co2) AS nb_arbres_co2,
    SUM(indice_co2) AS co2_total
FROM v_arbre_analyse
GROUP BY genre, nom_espece
ORDER BY co2_total DESC NULLS LAST;
