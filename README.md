# Atelier 2 — Préparation et qualité des données

Ce projet construit une seconde étape de traitement après l’ingestion de l’Atelier 1. L’Atelier 1 conserve les données telles que les sources les ont envoyées dans `warehouse.duckdb`. L’Atelier 2 lit cet entrepôt sans le modifier, standardise et contrôle les observations, isole les lignes invalides, puis publie les données acceptées dans une base séparée, `var/clean.duckdb`.

Le résultat est recalculable : les données brutes restent la référence, tandis que la base propre peut être reconstruite à partir du brut, des règles et des référentiels.

## Objectifs

- Garder l’entrepôt de l’Atelier 1 intact et l’ouvrir en lecture seule.
- Profiler les observations avant de définir les règles de qualité.
- Déclarer les règles et leur sévérité dans `rules.toml`.
- Ramener les séries, devises et pays à des identifiants communs avec les CSV de `reference/`.
- Dédoublonner par clé métier en appliquant une règle de survie explicite.
- Conserver les lignes rejetées en quarantaine avec le motif associé.
- Écrire les données en staging, auditer le lot entier, puis le publier seulement s’il respecte les seuils.
- Produire un rapport de qualité et pouvoir chaîner l’ingestion et la préparation.

## Prérequis et emplacement

Le dossier Atelier 2 est prévu à côté de `atelier1_fourni/atelier1`. Le chemin d’entrée configuré par défaut dans `prepare.toml` est relatif au dossier Atelier 2 :

```toml
[input]
warehouse = "../../atelier1_fourni/atelier1/var/warehouse.duckdb"

[output]
database = "var/clean.duckdb"
```

L’environnement Python de l’Atelier 1 peut être réutilisé. Les dépendances nécessaires à la préparation sont DuckDB et pandas. Depuis le dossier Atelier 2, sous Bash :

```bash
source ../../atelier1_fourni/atelier1/.venv/bin/activate
```

Sous PowerShell, active l’environnement équivalent avec le script `Activate.ps1` du dossier `.venv`.

Le chemin de `warehouse` doit pointer vers la base réellement remplie par l’Atelier 1. Si les deux dossiers sont placés ailleurs, adapte cette valeur dans `prepare.toml`.

## Préparer les données de décembre

Le jeu fourni pour l’exercice est `donnees_decembre/cours_virement.json`. Pour reproduire les anomalies BAM de décembre, copie-le vers les données du serveur de l’Atelier 1, puis redémarre celui-ci afin qu’il recharge le fichier :

```bash
cp donnees_decembre/cours_virement.json ../../atelier1_fourni/atelier1/serveur/donnees/bam/
```

Lance ensuite le serveur de l’Atelier 1 dans un terminal séparé et laisse-le tourner. Depuis un autre terminal placé dans le dossier Atelier 1, charge la période demandée, par exemple :

```bash
python ingest.py --from 2026-12-02 --to 2026-12-04
```

Le serveur local est nécessaire pour `chaine.py`. S’il n’est pas en marche, l’ingestion affichera `Connection refused`; la préparation ne recevra alors aucun nouveau lot.

## Étapes du pipeline

### 1. Brut intact, propre recalculable

`pipeline/store.py` lit `prepare.toml`, ouvre la base propre et attache l’entrepôt de l’Atelier 1 sous le nom SQL `brut` en lecture seule. Les requêtes peuvent lire `brut.observations` et `brut.ingestion_batches`; les tables dérivées sont écrites dans `clean.duckdb`.

`drop_derived()` supprime les tables de la base propre courante puis recrée leur schéma. Le brut attaché n’est pas supprimé. Cette fonction est utilisée pour un recalcul complet (`--rebuild`).

### 2. Profiler avant de nettoyer

`profil.py` exécute des requêtes descriptives sur les données brutes. Il affiche les volumes par source, les types et plages, les unités, les codes de devise, les variations suspectes et les clés présentes plusieurs fois. Le profil observe les données; il ne les modifie pas.

```bash
python profil.py          # toutes les sections
python profil.py 3 4      # seulement les sections 3 et 4
python profil.py 5 6      # seulement les sections 5 et 6
```

### 3. Règles déclaratives

`rules.toml` déclare les contrôles de ligne. Chaque règle indique son nom, sa famille, sa sévérité, une condition facultative `where`, une expression SQL `check` et un motif explicatif. `pipeline/rules.py` charge ces règles et les évalue avec DuckDB.

Une règle `bloquante` envoie la ligne en quarantaine. Une règle `avertissement` laisse la ligne disponible mais inscrit un avertissement. Les règles présentes couvrent la complétude, la validité, l’unicité, la cohérence temporelle et les plages de valeurs.

### 4. Standardisation par référentiels

`pipeline/standardize.py` convertit les périodes et valeurs en types utilisables, puis associe les séries aux référentiels :

- `reference/series.csv` : source, motif de série, indicateur canonique, pays et priorité;
- `reference/currencies.csv` : alias de devise vers code ISO;
- `reference/countries.csv` : alias de pays vers code ISO3.

Les unités de change sont ramenées à une unité par devise. Les indicateurs et pays canoniques permettent de reconnaître une même série même si la source utilise plusieurs noms.

### 5. Dédoublonnage et valeur précédente

`pipeline/dedup.py` définit la clé métier (`indicator, country, period`) et l’ordre de survie (`priority`, puis version et date de chargement). `rebuild_clean()` construit `clean_observations` en gardant la meilleure candidate pour chaque clé.

`add_previous()` associe chaque ligne à la dernière valeur déjà publiée avant sa période. La règle de variation journalière peut ainsi comparer un cours à sa dernière valeur publiée, et non à une ligne non publiée du lot courant.

### 6. Quarantaine et corrections déclarées

`pipeline/quarantine.py` sépare les violations bloquantes des avertissements et enregistre les lignes isolées dans `quarantine`, avec la règle et le motif. Les corrections sont déclarées dans `reference/corrections.csv`; elles sont appliquées au lot concerné et inscrites dans `corrections_applied`. Aucune correction n’est faite directement dans la base brute.

Le CSV des corrections utilise les colonnes `batch_id,series_id,period,value,reason,author`. Les corrections de l’exercice visent les cours nuls du lot BAM du 4 décembre.

### 7. Staging, audit et publication

`pipeline/publish.py` écrit les lignes acceptées en staging, contrôle le taux de quarantaine, le volume par rapport à l’historique publié et l’âge des données, puis publie les candidates si le lot passe l’audit. Les seuils sont déclarés dans `prepare.toml` sous `[publication]` et `[publication.max_age_days]`.

Les lots trop rejetés, trop petits ou trop volumineux, ou trop anciens selon leur source, sont enregistrés comme retenus. Leurs lignes ne remplacent pas les données déjà publiées.

### 8. Rapport et chaîne complète

`rapport_qualite.py` présente les lots publiés ou retenus, les quarantaines, les avertissements, les corrections, les doublons écartés et les empreintes des règles utilisées.

`chaine.py` lance successivement l’ingestion de l’Atelier 1, la préparation de l’Atelier 2, puis le rapport. Le serveur source de l’Atelier 1 doit être démarré dans un autre terminal avant de lancer la chaîne.

## Commandes principales

Depuis le dossier Atelier 2 :

```bash
python requete.py "SELECT count(*) FROM brut.observations"
python profil.py
python prepare.py
python prepare.py --batch bam-20261203
python prepare.py --replay-quarantine
python prepare.py --rebuild
python rapport_qualite.py
python chaine.py --from 2026-12-07 --to 2026-12-11
```

- `prepare.py` traite les lots chargés qui ne sont pas déjà publiés.
- `--batch` prépare un seul lot.
- `--replay-quarantine` rejoue les lots dont des lignes sont en quarantaine.
- `--rebuild` supprime et recalcule les tables propres depuis le brut.
- `chaine.py --from ... --to ...` demande d’abord une ingestion à l’Atelier 1; le serveur local doit être disponible.

`requete.py` permet d’exécuter une requête SQL sur la connexion de l’Atelier 2, où `brut` désigne la base attachée et les tables sans préfixe se trouvent dans la base propre courante. Exemples :

```bash
python requete.py "SELECT count(*) FROM brut.observations"
python requete.py "SELECT count(*) FROM clean_observations"
python requete.py "SELECT batch_id, status, rows_in, rows_ok FROM prep_batches ORDER BY batch_id"
```

## Tables produites

La base `var/clean.duckdb` contient notamment :

| Table | Rôle |
| --- | --- |
| `candidates` | Lignes acceptées provenant des lots traités |
| `clean_observations` | Une ligne survivante par clé métier |
| `quarantine` | Lignes rejetées avec règle et motif |
| `warnings` | Lignes gardées mais signalées |
| `staging` | Lignes auditées avant publication |
| `prep_batches` | Registre des lots préparés, statut et compteurs |
| `corrections_applied` | Journal des corrections déclarées et appliquées |

Les tables propres sont des résultats dérivés. `var/` est exclu du dépôt Git; il peut être supprimé et reconstruit avec `python prepare.py --rebuild`.

## Structure du projet

```text
atelier2/
├── chaine.py                 # chaîne ingestion → préparation → rapport
├── prepare.py                # interface CLI de préparation
├── profil.py                 # profil descriptif du brut
├── rapport_qualite.py        # rapport de qualité
├── requete.py                # exécution de requêtes SQL
├── prepare.toml              # chemins et seuils de publication
├── rules.toml                # règles de qualité déclaratives
├── reference/                # séries, devises, pays, corrections
├── donnees_decembre/         # jeu fourni pour les incidents BAM
└── pipeline/                 # store, standardisation, règles, dédoublonnage,
                              # quarantaine, publication et orchestration
```

## Reproductibilité et limites

Le brut de l’Atelier 1 est attaché en lecture seule. Les résultats de l’Atelier 2 peuvent être reconstruits à partir de ce brut, des fichiers de configuration et des référentiels courants. Les corrections sont versionnées comme données dans `reference/corrections.csv` et journalisées à l’exécution.

Les nombres affichés dans le TP dépendent des lots présents dans `warehouse.duckdb`. Si l’entrepôt diffère du jeu de départ, les nombres de lots, lignes ou avertissements peuvent varier. Une section de préparation vide après `chaine.py` signifie généralement qu’aucun nouveau lot chargé n’est en attente; consulte les messages d’ingestion et vérifie que le serveur de l’Atelier 1 tourne.
