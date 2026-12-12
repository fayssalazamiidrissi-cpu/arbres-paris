-- requetes.sql : requetes de la partie Analyses
-- Chaque bloc commence par une ligne "-- name: nom" que analyses.py utilise pour le retrouver.
-- Les pourcentages, moyennes et classes sont calcules ensuite dans pandas.


-- name: vue
-- Vue qui prepare une ligne par arbre avec son indice CO2 et sa classe de robustesse.
-- indice_co2 = note_stockage x circonference au carre (indice relatif, pas des tonnes).
-- Vide si l'arbre n'est pas reconnu, a une circonference de 0 ou n'a pas de note.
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
-- Pas de surface pour les types d'espace.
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
SELECT
    genre,
    nom_espece,
    COUNT(*) AS nb_arbres,
    COUNT(indice_co2) AS nb_arbres_co2,
    SUM(indice_co2) AS co2_total
FROM v_arbre_analyse
GROUP BY genre, nom_espece
ORDER BY co2_total DESC NULLS LAST;


-- name: controle_correspondance
SELECT e.type_correspondance, COUNT(*) AS nb_arbres
FROM arbre a
JOIN espece e ON e.id_espece = a.id_espece
GROUP BY e.type_correspondance
ORDER BY nb_arbres DESC;


-- name: controle_circonference
SELECT
    COUNT(*) AS nb_arbres,
    COUNT(*) FILTER (WHERE circonference = 0) AS nb_circ_zero,
    COUNT(*) FILTER (WHERE circonference IS NULL) AS nb_circ_vide,
    MAX(circonference) AS circ_max,
    PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY circonference) AS circ_p99
FROM arbre;


-- name: especes_non_trouvees
SELECT e.genre, e.nom_espece, COUNT(*) AS nb_arbres
FROM arbre a
JOIN espece e ON e.id_espece = a.id_espece
WHERE e.type_correspondance = 'aucune'
GROUP BY e.genre, e.nom_espece
ORDER BY nb_arbres DESC
LIMIT 20;