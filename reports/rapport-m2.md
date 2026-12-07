# Rapport comparatif — Kubeflow Pipelines vs Airflow (Lab 2)

**Binôme :** Zayani-amine (solo) · **Date :** 2 novembre 2026 ·
**Machine :** Windows 11 + WSL2 Ubuntu, 16 Go de RAM ·
**Dataset :** german-credit (1 000 lignes, 30 % de mauvais payeurs)

## 1. Contexte

Ce rapport compare deux orchestrateurs sur le même pipeline de scoring de crédit. Le
pipeline comporte six étapes : ingest, validate, prepare, train, evaluate et register.
Le dataset German Credit contient 1 000 lignes et 30 % de mauvais payeurs, avec un split
stratifié 800/200 décrit dans `dataset.yaml`. Les étapes tournent dans le cluster kind :
pods Kubeflow Pipelines dans le namespace `kubeflow`, pods Kubernetes du
KubernetesPodOperator dans le namespace `airflow`. Les deux orchestrateurs utilisent la
même image `localhost:5001/scoring-pipeline:1.0.0`, qui embarque le code du Lab 1
(`src/`), `pipelines/stage.py` et le contrat `dataset.yaml`. Aucune logique métier n'est
recopiée : chaque composant KFP et chaque task Airflow relance les mêmes commandes
`python -m src.*` que DVC. Les deux écrivent dans l'expérience MLflow `scoring`, avec les
tags `launched_by=kfp` et `launched_by=airflow`, et enregistrent une version de
`scoring-model`.

## 2. Résultats quantitatifs

| Mesure | KFP | Airflow |
|---|---|---|
| Installation de zéro (min) | environ 8 | environ 5 |
| Temps jusqu'au premier run réussi (min) | environ 15 | environ 8 |
| Durée d'un run complet (min) | 4 min 48 s (premier), 2 min 11 s (cache) | 2 min 43 s (exécution effective) |
| Relance avec les mêmes paramètres (min) | 2 min 11 s (trois steps en cache) | environ 2 min 43 s (aucun cache) |
| Hot-reload : modifier un step (min) | environ 0,2 (recompiler) | environ 0,5 (rescan du DAG) |
| Lignes de code propres à l'orchestrateur | 194 (`components.py`) + 90 (`scoring_pipeline.py`) | 71 (`scoring_dag.py`) |
| Mémoire consommée par l'outil (Go) | non mesurée | non mesurée |
| Version de `scoring-model` produite | v6 et v7 | v8 |

Le second run KFP illustre le cache : les trois étapes data sont servies depuis le cache
et seul le train est réexécuté, ce qui divise la durée par deux environ. Airflow ne
dispose pas de cache natif : chaque task republie son dossier de travail sur S3.

## 3. Analyse qualitative

### Developer experience

KFP est plus agréable pour du ML : composants Python décorés, artefacts typés (Dataset,
Model, Metrics, ClassificationMetrics), compilation locale et test hors cluster en une
trentaine de secondes avec `kfp.local`. Airflow demande plus de code pour le même
résultat : le KubernetesPodOperator est verbeux, les fichiers doivent transiter par S3 via
`pipelines/stage.py`, et seules de petites valeurs passent par XCom.

### Scaling

KFP crée un pod par step et gère nativement le parallélisme et le cache par hash. Airflow
avec Celery et le KPO lance aussi un pod par task, mais le parallélisme dépend des workers
et de la file, et la gestion des ressources reste déclarative dans chaque opérateur.

### Debugging

L'UI KFP montre en un clic les entrées et sorties de chaque step, les logs et la matrice de
confusion. Airflow affiche bien les logs par task et les XCom, mais le lineage des fichiers
se retrouve en parcourant le préfixe S3 du run.

## 4. Recommandation

Je choisirais KFP lorsque le cœur du produit est le cycle de vie du modèle : artefacts,
lineage, cache, comparaison d'hyper-paramètres et registry. Je choisirais Airflow lorsque
l'entreprise possède déjà une plateforme data Airflow, que le pipeline orchestre beaucoup
de systèmes hétérogènes (ETL, API, bases) ou que l'équipe maîtrise déjà Airflow. Dans les
deux cas, il faut une image versionnée par changement de code, des ressources et des
timeouts explicites, et un stockage partagé pour les données.

## 5. Limites de la comparaison

Cette comparaison porte sur un seul petit dataset (1 000 lignes), un seul modèle et un
cluster kind local. Je n'ai pas testé KFP sur GKE ou EKS, ni le KubernetesExecutor
d'Airflow, ni le coût réel, ni une montée en charge avec plusieurs entraînements en
parallèle. Le temps Airflow exclut l'incident de démarrage du worker, qui a bloqué le
premier run pendant environ dix-huit minutes ; le port 8081, interdit par Windows, a été
remplacé par 8082 pour l'UI.