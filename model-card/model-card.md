# Model Card — `scoring-model` v16 (aide à la décision de crédit)

Binôme : Zayani-amine · Dataset : german-credit (`name` de dataset.yaml) · Date : 19/12/2026 ·
Statut : prototype pédagogique, déployé sur un cluster de TP — **usage réel interdit**.

> Format : Mitchell et al., *Model Cards for Model Reporting* (FAT* 2019), sections 1 à 9,
> complétées par la sécurité de la chaîne (10) et le cadre réglementaire (11). Chiffres issus
> de `reports/fairness_baseline.json`, `fairness_mitigated.json`, `shap_importance.json` et
> du Registry MLflow.

## 1. Détails du modèle

- **Nom / version** : `scoring-model` v16, alias `@champion`, run MLflow issu du CT du Lab 6
  (`kfp_run_id = 34f4eb40-…`, `ct_trigger = evidently-drift`).
- **Type** : `Pipeline` scikit-learn — `ColumnTransformer` (imputation médiane/mode,
  standardisation, one-hot) puis `LogisticRegression(class_weight="balanced", C=1)`.
- **Sortie et décision** : P(`bad`) ; refus si P ≥ **0,3182**, seuil calculé au Lab 1 pour
  minimiser le coût métier (faux négatif 5× plus coûteux qu'un faux positif), loggé dans le run.
- **Artefacts** : `model.skops` dans MLflow 3, `packaging/model/model.onnx` (11,1 kB, opset 17)
  figé dans l'image Docker `ghcr.io/…/scoring-api:2.1.5`, code et modèle versionnés dans Git.
- **Traçabilité** : données versionnées par DVC (`dvc.lock`), entraînement reproductible
  (`uv.lock`), image construite par GitHub Actions, déploiement par Argo CD.
- **Auteurs / contact / licence / données** : Zayani-amine (cours MLOps 2026) ·
  dataset allemand « South German Credit » (UCI 522, Grömping 2019), usage pédagogique.

## 2. Usage prévu

- **Usage primaire** : aider un analyste crédit à classer une demande de crédit à risque ;
  la décision finale reste humaine.
- **Utilisateurs visés** : équipe d'analyse crédit dans un cadre de démonstration.
- **Usages interdits** : (1) refus automatique sans intervention humaine ; (2) fixer un
  plafond, un taux ou une prime à partir du score ; (3) appliquer le modèle à une autre
  population (autre pays, autre époque) ou à l'assurance/logement ; (4) utiliser les attributs
  sensibles pour cibler un groupe ; (5) utiliser le score comme preuve de fraude.

## 3. Facteurs

- **Attributs sensibles** (section `sensitive`) : `age` (bins `<25`, `>=25`), `personal_status`,
  `foreign_worker` — tous présents parmi les 20 features.
- **Le modèle les utilise-t-il directement ?** oui, via le one-hot du préprocesseur ; ils sont
  aussi recomposables depuis d'autres variables (proxies).
- **Proxies** (AUC en validation croisée, `fairness_mitigated.json`) : `age` 0,77
  (housing, personal_status, employment), `personal_status` 0,71 (age, housing, employment),
  `foreign_worker` 0,78 (duration, property_magnitude, purpose). Retirer la colonne ne suffit pas.
- **Facteurs d'environnement** : le jeu date des années 1970-80 en Allemagne de l'Ouest ;
  la campagne de publicité simulée au Lab 7 montre à quel point une population peut changer.

## 4. Métriques

### Performance globale (jeu de test, seuil 0,3182)

| Métrique | Valeur |
|---|---|
| Taux de refus | 55,5 % |
| Coût métier total | 105 |
| ROC AUC (évaluation du Lab 1) | 0,8094 |
| Référence « tout accepter » | coût 5 × FN (très supérieur) |
| Référence « tout refuser » | coût FP + perte d'activité |

### Performance par groupe

| Attribut | Groupe le plus refusé | n | Détail |
|---|---|---|---|
| `age` | `<25` | 39 | voir le tableau complet généré dans `reports/fairness_baseline.json` |
| `personal_status` | `female div/dep/mar` | 61 | certains groupes ont moins de 30 individus |
| `foreign_worker` | `yes` | 194 | le groupe `no` (6 individus) n'est pas mesurable |

### Indicateurs d'équité

| Attribut | Écart de parité (refus) | Ratio d'acceptation (4/5) | Écart equalized odds |
|---|---|---|---|
| `age` | 0,139 | 0,706 | 0,083 |
| `personal_status` | 0,239 | 0,553 | 0,333 |
| `foreign_worker` | 0,229 | 0,657 | 0,237 |

Les trois attributs sont sous la règle des 4/5 ; les intervalles de confiance bootstrap
signalent les groupes trop petits pour conclure.

## 5. Données d'évaluation

200 demandes du jeu de test (`data/processed/test.csv`, split stratifié du Lab 1), tirage
déterministe, effectifs par groupe détaillés dans `fairness_baseline.json`. Limites : petits
groupes (6 à 12 individus), étiquettes « risque » connues seulement après remboursement, et
codage du sexe dans `personal_status` réputé erroné dans la documentation UCI.

## 6. Données d'entraînement

800 demandes (`data/processed/train.csv`), même source UCI, licence pédagogique, période
historique non documentée par UCI — donc **non représentative** de la population actuelle.
Qualité des attributs sensibles : `personal_status` utilise des libellés `male/female` dont la
fiabilité est contestée (Grömping 2019). Le Lab 7 a montré qu'une population plus jeune et
plus endettée fait monter le taux de refus.

## 7. Analyse quantitative

Disparités : les moins de 25 ans sont plus refusés que les autres ; pour le `cas_limite`
(demande 978, P = 0,318), changer uniquement `age` en `<25` ou `personal_status` bascule la
décision. Les explications SHAP locales sont dans `reports/explanations_local.md`.

| Stratégie (`age`) | Coût | Écart de parité | Ratio d'acceptation | Écart EO | Attribut en prod |
|---|---|---|---|---|---|
| Champion | 105 | 0,139 | 0,706 | 0,083 | oui |
| Sans la colonne | 111 | — | — | 0,094 | non |
| ThresholdOptimizer (coût) | 123 | — | — | 0,125 | oui |
| ExponentiatedGradient | 116 | — | — | 0,118 | non |

Importance SHAP (|SHAP| moyen) : `checking_status` 0,534, `savings_status` 0,278,
`installment_commitment` 0,253 ; `personal_status` est **6ᵉ** (0,229), `age` 17ᵉ et
`foreign_worker` 16ᵉ. **Décision** : aucune atténuation déployée dans ce prototype ; un
ré-entraînement sous contrainte, validé sur plus de données et avec contrôle humain, est
recommandé avant tout usage réel.

## 8. Considérations éthiques

Biais historiques du jeu (population allemande des années 1970) et risque de discrimination
directe (`age`, `personal_status` dans les motifs SHAP) ou indirecte (proxies). Le coût d'un
faux négatif (accorder à un mauvais payeur) est assumé cinq fois supérieur à celui d'un faux
positif, mais ce réglage pénalise les groupes déjà plus refusés. Un score de crédit est une
décision à haut risque au sens de l'AI Act et déclenche le droit à l'explication (RGPD art. 22).

## 9. Mises en garde et recommandations

Ne pas utiliser pour décider automatiquement d'un refus, ne pas réutiliser pour un autre
produit financier, ne pas traiter le score comme une causalité (SHAP décrit le modèle, pas
le monde). Avant tout usage réel : audit d'impact sur les droits fondamentaux (AI Act art. 27),
AIPD (RGPD art. 35), validation d'un seuil et d'une politique d'équité par un comité,
surveillance en production des taux par groupe et intervention humaine effective.

## 10. Sécurité de la chaîne

Image `scoring-api:distroless` (utilisateur 65532, aucun shell, Python 3.12) et rapports
`reports/trivy_*.txt` ; ModelScan : pickle piégé détecté (`posix.system`), ONNX sans problème
(graphe déclaratif), skops audité via `get_untrusted_types`. Kubernetes : ServiceAccount
`scoring-sa` sans jeton monté, Role en lecture d'un seul Secret, ExternalSecret synchronisé
depuis le namespace `storage` — aucune valeur secrète dans Git.

## 11. Cadre réglementaire

Système **à haut risque** (AI Act, annexe III point 5 b — score de crédit) pour un usage réel ;
obligations différées au 2 décembre 2027 par le règlement « Digital Omnibus » (UE) 2026/1744.
Le RGPD art. 22 (décision automatisée) et la directive (UE) 2023/2225 (20 novembre 2026)
sont déjà applicables. Détails et sources dans `reports/compliance-ai-act.md`.
