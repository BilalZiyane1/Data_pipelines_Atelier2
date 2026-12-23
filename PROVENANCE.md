# Provenance des données de l'atelier 2

L'atelier 2 n'a pas de source propre : son entrée est l'entrepôt de l'atelier 1 (`..\atelier1\var\warehouse.duckdb`).

`donnees_decembre\cours_virement.json` remplace le fichier du même nom dans `atelier1\serveur\donnees\bam`. C'est le même fichier, aux valeurs reconstituées (voir `atelier1\serveur\PROVENANCE.md`), dans lequel trois journées de décembre 2026 portent des incidents ajoutés pour l'atelier :

- 2 décembre : l'euro est publié sous le code `EURO` ; le yen est coté pour 1 yen au lieu de 100 ; le dollar est majoré de 9 %.
- 3 décembre : une devise nouvelle, le franc CFA (`XOF`, coté pour 100), calculée à partir du cours de l'euro et de la parité fixe de 655,957 francs CFA pour un euro.
- 4 décembre : les cours du dollar canadien, du franc suisse et du yuan valent 0. Les valeurs d'origine (6,3969, 11,6038 et 1,2719) sont celles que l'atelier déclare comme corrections à l'étape 7.

Les autres jours sont inchangés. Les données du HCP et de la Banque mondiale, lues par l'atelier 1, sont réelles.
