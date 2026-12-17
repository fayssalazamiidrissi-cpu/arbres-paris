
-- requetes.sql : requetes de la partie Analyses
-- Chaque bloc commence par une ligne "-- name: nom" que analyse.py utilise pour le retrouver.
-- SQL fait les comptages et les sommes, les pourcentages, moyennes et classes sont calcules ensuite dans pandas.
 
 
-- name: vue
-- Cree la vue v_arbre_analyse, qui contient une ligne par arbre avec tout ce qu'il faut pour les statistiques.
-- Une vue est un tableau virtuel (aucune donnee n'est copiee), recalcule a chaque utilisation.
-- Toutes les requetes suivantes s'appuient dessus, ce qui evite de refaire les memes calculs
-- et garantit que quartier, arrondissement et type d'espace utilisent exactement la meme logique.
-- Les JOIN recollent chaque arbre avec son espece (note de stockage, resilience, type de correspondance),
-- son quartier (pour obtenir l'arrondissement) et le libelle de son type d'espace.
-- Trois colonnes sont calculees.
--   est_reconnu vaut vrai si l'espece a ete retrouvee dans Arboclimat (correspondance differente de "aucune").
--   indice_co2 vaut note_stockage x circonference au carre (indice relatif, pas des tonnes). Il reste vide
--   si l'arbre n'est pas reconnu, a une circonference de 0 ou n'a pas de note, ce qui l'exclut du calcul CO2
--   sans le supprimer. CAST convertit en double precision pour eviter un depassement d'entier au carre,
--   et POWER(x, 2) calcule x au carre.
--   classe_robustesse vaut non_renseignee si l'espece n'est pas reconnue ou sans resilience, adaptee si la
--   resilience est superieure ou egale a 3,5, et incertaine pour tout le reste. Le CASE WHEN s'evalue dans
--   l'ordre, la premiere condition vraie l'emporte.
-- Cette requete ne renvoie aucun resultat. Elle est recreee a chaque lancement de analyse.py.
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
-- Renvoie une ligne par quartier (80 lignes) avec des comptages et la somme du CO2.
-- On part de la table quartier et on lui rattache les arbres de la vue avec un LEFT JOIN, qui garde tous
-- les quartiers, meme ceux sans arbre (un JOIN simple les ferait disparaitre). Le GROUP BY fait ensuite un
-- paquet par quartier, et les fonctions de comptage travaillent paquet par paquet.
-- Colonnes calculees.
--   nb_arbres compte les identifiants d'arbres. COUNT(colonne) ignore les valeurs vides, donc un quartier
--   sans arbre donne 0, alors que COUNT(*) compterait la ligne vide creee par le LEFT JOIN.
--   nb_reconnus, nb_adaptees, nb_incertaines et nb_non_renseignees utilisent COUNT(*) FILTER (WHERE ...),
--   qui compte seulement les arbres verifiant la condition et permet plusieurs comptages dans une requete.
--   nb_arbres_co2 compte les arbres qui ont un indice CO2 (reconnus avec une circonference superieure a 0).
--   Il sert de denominateur au CO2 moyen calcule dans pandas.
--   co2_total additionne les indices CO2 du quartier. COALESCE remplace un resultat vide par 0.
-- surface_ha est fournie par le SIG et sert au calcul du CO2 par hectare dans pandas.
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
-- Meme requete que stats_quartier, mais avec une ligne par arrondissement (20 lignes).
-- On part de la table arrondissement et on joint la vue sur c_ar (la vue contient c_ar, prise dans la table
-- quartier). Le LEFT JOIN garde tous les arrondissements, et les colonnes ont les memes noms et le meme sens
-- que pour les quartiers, ce qui permet a analyse.py de traiter les trois niveaux avec les memes fonctions.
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
-- Meme requete que stats_quartier, mais avec une ligne par type d'espace (Alignement, Jardin, Cimetiere...).
-- On part de la table type_espace et on joint la vue sur le libelle, car la vue contient le nom du type
-- d'espace et non son identifiant. Il n'y a pas de surface_ha, car un type d'espace n'est pas une zone
-- geographique, donc pas de CO2 par hectare pour ce niveau. L'identifiant de zone est le libelle lui-meme.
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
-- Calcule la capacite de stockage de CO2 par espece, pour repondre a l'objectif du sujet. Elle sert au
-- rapport (par exemple pour montrer le poids du platane) et non aux cartes.
-- On interroge directement la vue, sans LEFT JOIN, car une ligne de la vue correspond a un arbre.
-- Le GROUP BY regroupe par genre et espece, puis on compte les arbres, ceux qui ont un indice CO2, et on
-- additionne le CO2. Le total reste vide pour une espece non reconnue (rien a calculer).
-- Le resultat est trie du plus grand CO2 au plus petit. NULLS LAST renvoie les especes sans CO2 a la fin,
-- sinon PostgreSQL les placerait en premier dans un tri decroissant.
SELECT
    genre,
    nom_espece,
    COUNT(*) AS nb_arbres,
    COUNT(indice_co2) AS nb_arbres_co2,
    SUM(indice_co2) AS co2_total
FROM v_arbre_analyse
GROUP BY genre, nom_espece
ORDER BY co2_total DESC NULLS LAST;