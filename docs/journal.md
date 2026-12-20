# Journal de bord

**Binôme :** Zayani-amine (travail individuel) · **Repo :** https://github.com/Zayani-amine/mlops-cours-2026
**Dataset :** german-credit (fil rouge, licence pédagogique UCI 522) · **Extensions :** rag-projet (Lab 9), monitoring-alerts (Lab 7)

## S1 — 2026-12-08 — Socle et versioning

Mise en place du cluster kind, du registry local et des port-forwards (`make up`, `make pf`).
Dataset german-credit versionné par DVC sur SeaweedFS, premier entraînement loggé dans MLflow
et promotion du modèle `scoring-model@champion` (seuil métier 0,3182). `make check-m1` vert.
Prochaine étape : orchestrer l'entraînement.

## S2 — 2026-12-08 — Pipelines et validation

Pipelines Kubeflow et DAG Airflow mis en place (`make check-m2` 19/19), puis gates de
validation ajoutés : Great Expectations, Evidently, tests comportementaux (`make check-m3`
20/20). Le drift détecté bloque le run : c'est le point de départ du ré-entraînement continu.
Prochaine étape : packaging du modèle.

## S3 — 2026-12-08 — Packaging et serving

Export ONNX vérifié (écart 8,7·10⁻⁸), API FastAPI générique depuis `dataset.yaml`, image
 Docker multi-stage non-root (< 500 Mo), benchmark ×76, variante BentoML et scans
 (`make check-m4` 16/16). Déploiement KServe avec autoscaling KPA, canary 90/10 promu
 (`make check-m5` 14/14). Prochaine étape : CI/CD.

## S4 — 2026-12-19 — CI/CD/CT et monitoring

GitHub Actions + Argo CD + webhook CT : dérive 15 % → run KFP réussi → champion v16 →
canary puis promotion (`make check-m6` 18/18). Stack Prometheus/Grafana/Pushgateway/Loki/
Alloy, CronJob Evidently, analyse de canary par les métriques (`make check-m7` 15/15).
Gouvernance : image durcie sans shell, Fairlearn, SHAP, Model Card, ESO (`make check-m8`
29/29). Prochaines étapes : Lab 9 (RAG) et capstone.

## S5 — 2026-12-19 — Lab 9 (RAG)

Code du RAG extrait et versionn dans rag/ (config, ingestion, chane LCEL, guardrails,
valuateur Ragas, API et tracing). Golden set porte 28 questions dont deux ajoutees sur le seuil
et les alias MLflow. Ollama, Qdrant et Phoenix n'ont pas pu etre lances (disque hote plein,
telechargements d'images interrupts) : le rapport documente cet etat sans inventir de metriques.

## S6 — 2026-12-20 — Mini-projet et jalons

Journal, ADR, dataset card et README du projet completes ; tags j0, j1 et j2 poses et pousses.
Deux extensions fusionnees : ext/rag-projet et ext/monitoring-alerts. Pre-controle j2 au vert
avec un seul auteur (AUTEURS_MIN=1, projet individuel). Prochaine etape : rapport et slides.
