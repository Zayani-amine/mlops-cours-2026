# Rapport — Lab 6 : CI/CD/CT de bout en bout

Binôme : Zayani-amine · Dataset : german-credit · Modèle : `scoring-model` v16 (promu par le CT) · Image en prod : `2.1.22`

## 1. Architecture du cycle

Trois chaînes ne communiquent que par Git :

```text
  git push (src/, packaging/, pipelines/, tests/)
        │
        ▼
  GitHub Actions « CI scoring » ──► ruff + pytest ──► build image ──► test de fumée
        │                                              │
        │                                              ▼
        │                                   ghcr.io/<user>/mlops-cours-2026/scoring-api:2.1.N
        │                                              │
        └──── commit gitops(staging): nouveau newTag ───┘
                                                       │
  Argo CD (réconciliation 60 s) ──► scoring-staging / scoring (InferenceService, canary KServe)
        ▲
        │ commit gitops(prod): image + canaryTrafficPercent
        │
  webhook CT (127.0.0.1:8095) ◄── Evidently ── lot récent étiqueté + rapport
        │
        └──► KFP ct-pipeline (scoring-ct) ──► @champion MLflow + commit ct: + release GitOps
```

Qui pousse, qui tire : la CI pousse l'image vers GHCR et un commit vers `main` ; Argo CD tire
`origin/main` et l'applique au cluster ; le webhook pousse les runs KFP et les commits du bot ;
MLflow sert de mémoire du modèle (Registry + expériences `scoring` et `scoring-drift`).
Le cluster n'est jamais modifié par `kubectl patch` : Argo CD (`selfHeal`) annulerait toute
déviation, comme au Lab 5.

## 2. Temps du cycle mesurés

| Étape | Horodatage (local) | Délai depuis l'étape précédente |
|---|---|---|
| Dérive détectée (`detect`, Evidently) | 19/12 02:46 | — |
| Run KFP `ct-pipeline` soumis | 19/12 02:46 | ~0 s |
| Gate PROMUE, commit `ct: scoring-model v16` | 19/12 02:57:44 | ~11 min (entraînement + gate) |
| Commit `gitops(staging)` (image locale `2.1.22`) | 19/12 02:57:52 | 8 s |
| Commit `gitops(prod): canary 10% 2.1.22` | 19/12 02:59:35 | 1 min 43 (staging prêt) |
| Commit `gitops(prod): promote 100% 2.1.22` | 19/12 03:01:06 | 1 min 31 (analyse du canary) |

Cycle complet dérive → production : **~15 minutes** (dont ~11 min de ré-entraînement KFP, le
reste étant la réconciliation Argo CD, le démarrage à froid de staging et l'analyse du canary).
La CI GitHub a aussi publié en parallèle `ghcr.io/zayani-amine/mlops-cours-2026/scoring-api:2.1.3`
et `:2.1.4` (commits `gitops(staging)` de `github-actions[bot]`), images poussés avant la fin du
cycle. En production réelle, un modèle plus lourd allongerait surtout l'étape d'entraînement.

## 3. Gates et décisions

- **Dérive** : 3 variables continues sur 20 (`duration`, `credit_amount`, `age`) multipliées par 2,
  soit `drift_share = 0,15` > seuil 0,10 du webhook → ré-entraînement déclenché (`ct_trigger =
  evidently-drift`). Le lot de 1 000 demandes est étiqueté et rangé dans MLflow
  (`runs:/a90b61c059284b74a0afc389c6f87dcf/batch/current.csv`) avec le rapport HTML.
- **Validation du lot** : le pipeline CT utilise un contrôle de schéma, pas la suite Great
  Expectations du Lab 3 : avec le Lab 3, le lot volontairement dérivé échouait à la gate de
  données (`validate-data` exit 1) et le CT ne pouvait jamais ré-entraîner. La dérive est ici la
  **raison** du ré-entraînement ; la suite stricte reste dans le pipeline d'entraînement normal.
- **Gate de promotion** : challenger v16 `roc_auc = 0,8094` ≥ 0,7 et `business_cost = 108`
  ≤ coût du champion v15 (124) → **PROMUE**. Le champion porte les tags
  `promotion=passed`, `previous_champion=15`, `ct_trigger=evidently-drift`, `kfp_run_id=
  34f4eb40-…`.
- **Canary** : 10 % du trafic vers la révision `2.1.22` (modèle v16), analyse naïve de 50
  prédictions sans erreur → promotion à 100 %. Les routes `latest-` et la route principale
  répondent `{"version":"2.1.22","model_version":"16"}` ; staging sert `2.1.4` (même modèle v16).

## 4. Points d'attention

- **Sécurité du webhook** : jeton aléatoire `CT_WEBHOOK_TOKEN` dans `.env` (jamais commité),
  comparaison avec `secrets.compare_digest`, écoute sur `127.0.0.1` uniquement, un seul run à la
  fois et délai minimal entre deux déclenchements (mis à 0 pour la démo). Un pipeline qui écrit
  directement en production sans ces garde-fous est dangereux.
- **Pas de validation humaine** : ici le bot pousse directement sur `main`. Pour un crédit (haut
  risque au sens de l'AI Act), il faudrait ouvrir une PR avec le rapport de la gate en
  description, et n'avancer qu'au merge.
- **Retour arrière** : `gitops rollback` repasse le canary à 0 et restaure l'alias `@champion`
  à partir de `previous_champion` ; la révision précédente reste chaude chez Knative.
- **Un tag = une image** : la CI incrémente `2.1.<run>` et n'écrit jamais `latest`. Le modèle
  voyage dans Git (`packaging/model/`), donc une mise en production est toujours un commit
  retraçable ; au-delà de quelques dizaines de Mo, il faudrait Git LFS ou un `storageUri` KServe.
- **Argo CD `selfHeal`** : tout `kubectl patch` manuel est annulé à la réconciliation suivante ;
  les décisions passent par `pipelines/gitops.py` (fichiers `k8s/overlays/prod/`).

## 5. Différences avec la production et améliorations

- **Bot dans le cluster** : le webhook tourne sur le poste (où sont les accès MLflow/KFP/Git) ;
  en production il serait un Deployment avec une GitHub App limitée au dépôt.
- **Secrets managés** : External Secrets / Vault au lieu de `.env`, avec rotation du jeton.
- **Analyse du canary** : ici 50 prédictions et zéro erreur tolérée ; le Lab 7 remplacera cela
  par une comparaison Prometheus (taux d'erreur, latence, distribution des scores) avec
  promotion progressive 10 → 50 → 100 %.
- **Audit et PR** : journalisation des commits du bot, signature des commits, relecture humaine.
- **Reproductibilité CI** : `uv.lock` figé (`UV_LOCKED=1`), actions tierces épinglées par SHA,
  test de fumée avant publication GHCR. Le package doit être public ou lire via `imagePullSecrets`.
- **Captures** : interface Argo CD `Synced/Healthy` pour `scoring-staging` et `scoring-prod`,
  run `ct-evidently-drift-…` `SUCCEEDED` dans l'expérience KFP `scoring-ct`, onglets Actions
  `CI scoring` au vert, et `kubectl get isvc -A` montrant `LATEST 100` en prod.
