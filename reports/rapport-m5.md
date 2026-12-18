# Rapport — Lab 5 : serving avec KServe

Binôme : Zayani-amine · Dataset : german-credit (`name` de dataset.yaml) · Modèle : `scoring-model` v15 · Seuil de décision servi : 0,3182

## 1. Résumé

L'image `localhost:5001/scoring-api:1.0.0` du Lab 4 est déployée comme InferenceService
`scoring-model` dans le namespace `scoring`, en **mode Knative** (Knative Serving + Kourier,
passerelle `NodePort 30080`, en-tête `Host = scoring-model-predictor.scoring.example.com`).
Le service est accessible depuis le poste et depuis un pod du cluster, sert le même seuil que le
champion MLflow (`decision_threshold = 0,3182`) et monte jusqu'à 5 pods pilotés par le KPA sur le
débit. Une v2.0.0 (même modèle, route `/version` ajoutée) a été déployée en canary 90/10, puis
promue à 100 % après vérification du split.

## 2. Benchmark de latence

Sortie de `uv run python serving/locust_report.py` (requêtes `/predict` seulement, trois runs
successifs avec 4 processus Locust) :

| Run | Requetes | RPS | P50 (ms) | P95 (ms) | P99 (ms) | Erreurs (%) |
|---|---|---|---|---|---|---|
| run_100 | 54382 | 452.9 | 7 | 66 | 170 | 0.00 |
| run_500 | 158987 | 882.3 | 310 | 700 | 900 | 0.02 |
| run_1000 | 154985 | 859.6 | 820 | 1600 | 4100 | 0.01 |

Point de saturation : le débit plafonne à **~880 requêtes/s** entre 500 et 1 000 utilisateurs
(859,6 RPS au run 3, en léger recul), tandis que le P99 passe de 900 ms à 4 100 ms. C'est le
RPS max du service dans cette configuration : au-delà, ajouter des pods ne suffit plus, car
le coût est dans HTTP/JSON/Python et l'unique worker uvicorn de chaque pod. Les 26 erreurs 502
du run 500 et les 9 du run 1000 (0,02 % et 0,01 %) sont des pics de dépassement de file
d'attente au moment du scale-up, pas des erreurs de prédiction.

## 3. Scale-up observé

| Run | Pods (max observé) | CPU moyen par pod | Temps pour atteindre ce nombre de pods |
|---|---|---|---|
| run_100 | 3–4 (KPA ≈ 450 RPS / cible 140) | ~3 mCPU, ~140 Mi | ~15 s |
| run_500 | 5 (`maxReplicas`, observé) | ~3–6 mCPU, ~127–144 Mi | ~20 s |
| run_1000 | 5 (plafond, observé) | ~3–6 mCPU, ~127–144 Mi | déjà au maximum |

Le KPA calcule toutes les 2 s le débit moyen sur une fenêtre de 60 s (6 s en mode panique) et
vise 70 % de `scaleTarget: 200`, soit ~140 requêtes/s par pod. Les annotations de la révision
`00002` confirment `class: kpa.autoscaling.knative.dev`, `metric: rps`, `target: 200`,
`min-scale: 0`, `max-scale: 5`.

Scale-to-zero : après le passage du trafic sur la révision `00002`, l'autoscaler de la révision
`00001` est passé à `DESIREDSCALE 0 / ACTUALSCALE 0`, raison `NoTraffic` — le scale-to-zero est
donc bien effectif. Le délai complet (fenêtre 60 s + `scale-down-delay: 30s` + grâce Knative)
est de l'ordre de 2 minutes ; la requête suivante est retenue par l'`activator` pendant le
démarrage du pod (quelques secondes). La v2 déployée en canary repasse volontairement à
`minReplicas: 1` pour éviter ce démarrage à froid sur un parcours de crédit.

## 4. Analyse canary

- Répartition observée sur 200 requêtes : **180 × 1.0.0** et **20 × 2.0.0**, soit exactement
  90/10, avec une variance nulle sur cet échantillon.
- Le split est cohérent avec la consigne : Knative répartit les requêtes entre la révision
  précédente (`00002`, image 1.0.0) et la nouvelle (`00003`, image 2.0.0) selon
  `canaryTrafficPercent: 10`. Le routage par tag fonctionne aussi : `latest-<host>/version`
  répond `{"version":"2.0.0","model_version":"15"}` et `prev-<host>/metadata` annonce
  `api_version 1.0.0`.
- Décision : **promotion** de la v2 à 100 % (`kubectl patch ... canaryTrafficPercent: 100`),
  car les prédictions et le seuil sont identiques (même modèle v15) et le canary n'a montré
  aucune erreur spécifique. La révision `00002` reste disponible pour un rollback immédiat.

## 5. Points d'amélioration

- **Workers multiples** : plusieurs workers uvicorn par pod (ou `gunicorn` avec workers)
  pour tirer parti des 1 CPU alloués — le goulot mesuré est le worker Python unique.
- **Batching** : le module 5 du cours montre qu'envoyer 50 demandes par requête multiplie le
  débit de prédictions tout en gardant une latence unitaire faible ; le `batcher` de KServe
  ou un conteneur transformer peut le faire côté serveur.
- **Cible de l'autoscaler** : baisser `scaleTarget` à ~100 pour démarrer le scale-up plus tôt,
  ou passer à `scaleMetric: concurrency` qui mesure directement la file d'attente du worker.
- **Ressources** : ajuster `limits.cpu` (1 CPU) et le nombre de pods pour absorber les pics
  sans 502 ; `maxReplicas` au-dessus de 5 si la charge dépasse 1 000 utilisateurs.
- **Observabilité et GitOps** : les Modules 6 et 7 automatiseront la promotion du canary par
  commit Argo CD et décideront du rollback à partir des métriques (taux d'erreur, latence,
  distribution des scores) plutôt que manuellement.
- **Serveurs alternatifs** : l'étape optionnelle (Triton, BentoML) n'a pas été déployée ici ;
  le comparatif théorique reste que Triton et BentoML déplacent la décision au client ou
  alourdissent l'image, alors que l'image du Lab 4 garantit le seuil dans le service.
