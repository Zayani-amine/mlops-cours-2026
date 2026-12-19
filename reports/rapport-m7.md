# Rapport — Lab 7 : monitoring du modèle de scoring

Binôme : Zayani-amine · Dataset : german-credit · Modèle servi : `scoring-model` v16 · Image instrumentée : `ghcr.io/zayani-amine/mlops-cours-2026/scoring-api:2.1.5`

## 1. Architecture déployée

```text
 trafic (traffic.py) ──► Kourier :30080 ──► ISVC scoring-model (révisions Knative 00006/00007/00008)
                                             │  /metrics (port 8000) + journal JSON des prédictions
              ┌──────────────────────────────┼───────────────────────────────┐
              ▼                              ▼                               ▼
        PodMonitor scoring-api         Alloy (logs pods)                CronJob scoring-drift
        (labels isvc + revision)        │                               (Evidently PSI, /15 min)
              ▼                        ▼                               │  Pushgateway
        Prometheus (24 h) ─────────► Loki (72 h) ◄──────────────────────┘
              │                        │
              ├──► Alertmanager ── webhook Slack (Secret, AlertmanagerConfig scoring-slack)
              ├──► Grafana (dashboard scoring-overview, sources Prometheus + Loki)
              └──► canary_analysis.py ── décision ── commit GitOps ── Argo CD ──► KServe
```

L'API instrumentée est déployée en production par GitOps (canary puis promotion) : Argo CD
synchronise `origin/main` et KServe crée une révision par image. Le PodMonitor vise directement
les pods (les Services Knative n'exposent que le queue-proxy) et recopie le label `revision`
dans toutes les séries — c'est ce qui rend possible la comparaison stable/canary. Le job de
drift lit les vraies demandes journalisées dans Loki et la référence DVC sur S3, puis pousse
ses métriques au Pushgateway que Prometheus scrappe.

## 2. Instrumentation et dashboard

| Métrique | Type | Labels | Question |
|---|---|---|---|
| `http_requests_total` | Counter | `method`, `handler`, `code` | trafic, 5xx, rejets 422 |
| `ml_inference_latency_seconds` | Histogram | — | P95/P99 de `/predict` |
| `ml_predictions_total` | Counter | `model`, `version`, `outcome` | volume de décisions et part de `bad` |
| `ml_prediction_score` | Histogram | — | distribution des scores servis |
| `ml_predictions_by_group_total` | Counter | `attribute`, `group`, `outcome` | taux de refus par groupe sensible |
| `ml_model_info` | Info | `model`, `model_version`, `api_version`, `threshold` | version et seuil de chaque pod |

Chaque prédiction est aussi journalisée en une ligne JSON (`event=prediction`, probabilité,
décision, features) collectée par Alloy vers Loki. `LOG_PREDICTIONS=false` coupe le journal ;
la cardinalité des groupes est plafonnée à 20 par attribut. Le dashboard versionné
`scoring-overview.json` (ConfigMap `grafana_dashboard=1`) regroupe 18 panneaux : SLO, modèle,
drift, infra et logs. En trafic normal : **7 182 demandes, 0 erreur, taux de refus 55,4 %,
score moyen 0,388** ; le taux de refus se stabilise autour de 55-56 % et les P95 restent sous
le SLO de 200 ms. Les séries de groupes sensibles (`age`, `personal_status`, `foreign_worker`,
`sex`, `employment`) sont présentes dans Prometheus.

## 3. Alertes

| Alerte | Condition (PromQL) | Sévérité | Runbook |
|---|---|---|---|
| ScoringHighLatency | `scoring:latency_p95:5m > 0.2` pendant 5 min | warning | `runbooks.md#scoringhighlatency` |
| ScoringErrorBudgetBurn | burn rate 14,4× (1 h et 5 min) ou 6× (6 h et 30 min) sur le SLO 99,5 % | critical | `runbooks.md#scoringerrorbudgetburn` |
| ScoringDataDrift | `ml_drift_detected == 1` × `ml_drift_share`, 5 min, label `ct_trigger=true` | warning | `runbooks.md#scoringdatadrift` |
| ScoringPositiveRateShift | écart > 10 points entre 5 min et 6 h, avec trafic | warning | `runbooks.md#scoringpositiverateshift` |
| ScoringNoReplicaAvailable | aucun pod de révision disponible, 2 min | critical | `runbooks.md#scoringnoreplicaavailable` |
| ScoringDriftJobStale | aucune publication du job depuis 45 min | warning | `runbooks.md#scoringdriftjobstale` |

Le groupe `scoring.alerts` est chargé avec 6 règles en santé `ok`, plus 8 recording rules
réutilisées par les alertes et le dashboard. Alerter sur le **budget d'erreur** plutôt qu'un
taux brut évite de réveiller l'astreinte pour un pic d'une minute : 14,4× consomme 2 % du
budget mensuel en une heure, et la double fenêtre (1 h **et** 5 min) éteint l'alerte dès la fin
de l'incident. Le routage `AlertmanagerConfig scoring-slack` envoie les alertes `team=ml-platform`
vers Slack via un Secret (jamais versionné), avec un canal dédié aux alertes `critical`.

## 4. Démo drift → alerte → ré-entraînement

| Horodatage (UTC) | Événement |
|---|---|
| 19/12 15:09 | Job `manual-run-1` : 5 000 demandes des 60 dernières minutes lues dans Loki |
| 19/12 15:09 | Drift normal : 0/20 variables en dérive, PSI max `credit_amount` 0,142 (seuil 0,25) |
| 19/12 15:09 | 20 séries `ml_drift_score` poussées au Pushgateway, rapport `s3://monitoring/drift-reports/drift-20261219T152919Z.html` |
| 19/12 15:03-15:06 | Canary de l'ancienne image 2.0.0 à 10 %, 1 795 demandes de trafic normal |
| 19/12 15:03 | Analyse du canary : `[FAIL] observabilité canary non scrapé`, décision `ROLLBACK`, commit `gitops(prod): rollback 0% 2.0.0` |
| 19/12 15:20 | Retour à l'image instrumentée 2.1.5 à 100 % (`gitops(prod): canary 100% 2.1.5`), révision 00008 prête |

Le job `scoring-drift` tourne toutes les 15 minutes et déclenche le webhook du Lab 6 quand
la part de variables en dérive dépasse 0,1. Ici le trafic joué reste normal : le job ne déclenche
pas de ré-entraînement, ce qui est le comportement attendu (les garde-fous ne doivent pas
réagir au bruit). La chaîne complète drift → `ScoringDataDrift` → `/alertmanager` du webhook →
run KFP reste prête : l'alerte porte le label `ct_trigger=true` et l'annotation `drift_share`.

## 5. Analyse du canary

Révisions comparées : stable `scoring-model-predictor-00006` (image 2.1.5, instrumentée) et
canary `scoring-model-predictor-00007` (ancienne image 2.0.0, sans `/metrics`), 10 % du trafic.
Garde-fous relevés dans `reports/m7/canary-analysis.json` :

| Garde-fou | Statut | Détail |
|---|---|---|
| observabilité | FAIL | canary non scrapé (`up=0`), `/metrics` absent |
| volume | WAIT | stable 1 666 / canary 0 requêtes `/predict` |
| erreurs | WAIT | 5xx canary 0,00 % (stable 0,00 %) |
| latence | WAIT | P95 indisponible sur le canary |
| scores | WAIT | histogramme des scores indisponible |
| décisions | WAIT | aucune décision sur le canary |

Décision : **ROLLBACK** (`canary_analysis.py` code retour 1, utilisable en CI). Le commit
GitOps associé ramène le trafic à la révision stable encore chaude, puis l'image instrumentée
est redéployée à 100 %. La décision est écrite dans Git : `git log -- k8s/overlays/prod/`
retrace canary → rollback → restauration. Le même mécanisme attraperait une version qui sert
les bons scores mais un mauvais seuil (garde-fou « décisions »), ou une latence dégradée.

## 6. Améliorations à prévoir

- **Fenêtres d'analyse** : garder chaque palier 10 → 50 → 100 % pendant des heures sur le vrai
  trafic ; 5 minutes de canary ne détectent pas un écart de 2 points de taux de refus.
- **Ré-entraînement automatique** : déplacer le webhook CT dans le cluster (Deployment + GitHub
  App) et brancher Alertmanager directement sur `/alertmanager` ; une alerte en silence suspend
  alors aussi le ré-entraînement.
- **Labels réels retardés** : joindre des mois plus tard l'issue des crédits aux scores servis
  pour mesurer la vraie performance (AUC, coût métier), pas seulement la distribution.
- **Dashboards par équipe** et **rétention des journaux** : limiter les 72 h de Loki, restreindre
  l'accès aux données personnelles, ajouter des vues par attribut sensible et par révision.
- **Traces OpenTelemetry** via Alloy vers Tempo, et **SLO générés** (Sloth/Pyrra) pour éviter
  d'écrire les recording rules à la main.
