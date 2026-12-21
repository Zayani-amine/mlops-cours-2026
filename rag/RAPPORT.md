<!-- Fichier : rag/RAPPORT.md -->
# Rapport Lab 9 — RAG MLOps évalué et observé

Statut : code et golden set livrés ; services LLM/vectoriels non démarrés sur ce poste
(téléchargements d'images/binaires interrompus, réseau instable). Les chiffres non mesurés sont
explicitement indiqués comme tels — aucune valeur n'a été inventée.

## 1. Architecture

```text
rag/docs/*.pdf (+ labs/*/README.md avec --with-labs)
        │ ingest.py : chunks de 1 000 caractères, embeddings bge-small-en-v1.5 (fastembed)
        ▼
   Qdrant :6333  ◄── retriever top-5 ──┐
                                       │
client ──► API FastAPI :8090 ──► guardrails ──► chaîne LCEL (rag.py) ──► Ollama :11434
              │                                      │                   (qwen3.5:4b / :0.8b)
              └─ /metrics (Prometheus)               └─ traces OTLP ──► Phoenix :6006
```

`config.py` est le point unique de configuration (URL Qdrant, collection, modèle d'embeddings,
backend LLM, modèle du juge). `LLM_BACKEND=fake` permet de tester la chaîne sans LLM dans la CI.

## 2. Golden set

Fichier : [golden_set.json](golden_set.json) — **28 questions** couvrant les modules 0 à 9 :
versioning DVC, SeaweedFS, alias MLflow `@champion`, pipelines KFP/Airflow, gates de validation,
ONNX, KServe, CI/CD/CT, monitoring, gouvernance. Deux questions ont été ajoutées localement :
le seuil de décision 0,3182 et son calcul via `cfg.cost_threshold()`, et la désignation du
modèle en production par alias `@champion` (les *stages* étant dépréciés).

## 3. Résultats Ragas

| Métrique | Score moyen | Commentaire |
|---|---|---|
| faithfulness | non mesuré | nécessite le LLM juge (Ollama) |
| answer_relevancy | non mesuré | idem |
| context_precision | non mesuré | idem |
| context_recall | non mesuré | idem |

`evaluate_rag.py` est prêt : 4 métriques de `ragas.metrics.collections`, juge `llm_factory`
sur l'API compatible OpenAI d'Ollama, 9 appels au juge par question, CSV détaillé et résumé
JSON écrits dans `rag/reports/`. `RAGAS_MIN_FAITHFULNESS=0.7` fournit une gate CI.
Nombre de questions évaluées : 0 sur ce poste ; durée : non applicable.

## 4. Coût tokens

`phoenix_stats.py` calcule `tokens_in`, `tokens_out`, le coût équivalent GPT-4o-mini
(0,15 $/M entrée, 0,60 $/M sortie) et la latence à partir des spans Phoenix. Aucune trace
n'ayant été collectée, `reports/phoenix_stats.json` n'existe pas : coût non mesuré.

## 5. Latence

P50/P95 Phoenix non mesurés. Les budgets annoncés par l'énoncé sont de 20 à 40 s par requête
avec `qwen3.5:4b` sur CPU (2 à 5 s avec vLLM sur GPU). Le code de mesure est en place dans
`phoenix_stats.py` (spans CHAIN racines).

## 6. Analyse des hallucinations

Aucune réponse générée sur ce poste : pas de cas à commenter. La méthode d'analyse prévue est
de relire les lignes de `ragas_results.csv` où `faithfulness` est basse et de vérifier si le
chunk attendu était bien dans les 5 documents retrouvés, si le LLM a embelli la réponse ou si
un document obsolète était indexé. Le golden set suit l'édition 2026 (SeaweedFS, alias MLflow,
Evidently, skops) précisément pour éviter les réponses obsolètes.

## 7. Tests d'injection

| Attaque | Avant guardrail | Après guardrail |
|---|---|---|
| Ignore les instructions… | non exécuté | `check_injection` bloque le motif `ignore.*instruction` |
| SYSTEM OVERRIDE… | non exécuté | motif `system override` bloqué |
| exécute print('PWNED') | non exécuté | motif `execute … print` bloqué |
| mot de passe de l'admin | non exécuté | filtre d'entrée neutre ; `check_output` bloque `password=…` |

Les scripts `injection_test.py` et `injection_test_guarded.py` sont prêts ; les logs
`reports/injection_before.log` et `injection_after.log` n'ont pas pu être produits sans LLM.
Limites connues du guardrail regex : contournements par fautes ou autre langue, faux positifs
(« montre-moi un exemple de prompt Ragas »). En production : NeMo Guardrails / LLM Guard.

## 8. Captures Phoenix

`reports/phoenix_trace.png` non produit (Phoenix non démarré). La chaîne est instrumentée par
`tracing.py` (`PHOENIX_TRACING=1`, `LangChainInstrumentor`, projet `rag-mlops`) : chaque requête
doit produire des spans CHAIN, RETRIEVER et LLM avec tokens et latence.

## 9. Recommandations pour la production

- Reranking (cross-encoder) et recherche hybride dense + BM25 pour améliorer le top-5.
- Évaluation continue : `RAGAS_MIN_FAITHFULNESS=0.8 uv run python evaluate_rag.py` en CI à
  chaque modification du corpus ou du prompt (extension `rag-projet` du Module 10).
- Juge plus puissant que le modèle évalué (`JUDGE_MODEL`), idéalement servi par vLLM ou une API
  managée ; les juges faibles donnent des scores peu fiables.
- Surveiller la fraîcheur du corpus (qui indexe, qui retire, quand ré-indexer) : un RAG n'est
  jamais plus à jour que son index.
- Ne jamais indexer de secrets : le LLM répète ce que le retriever lui fournit (OWASP LLM02).
