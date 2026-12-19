# Rapport de conformité — AI Act et RGPD — `scoring-model` v16

Binôme : Zayani-amine · Date : 19/12/2026 · Système : API `/predict`, InferenceService
`scoring-model`, namespace `scoring` (cluster kind de TP).

## 1. Classification du risque

En usage pédagogique (cluster local, jeu UCI public), aucun système n'est mis sur le marché :
l'AI Act ne crée pas d'obligation. **Déployé pour décider de vrais crédits, ce système serait
à haut risque** : l'annexe III du règlement (UE) 2024/1689, point 5 b, vise expressément les
systèmes destinés à évaluer la solvabilité des personnes physiques ou à établir leur score de
crédit (sauf détection de fraude). Les interdictions de l'art. 5 sont applicables depuis le
2 février 2025 ; les obligations des systèmes à haut risque de l'annexe III ont été reportées
au **2 décembre 2027** par le règlement « Digital Omnibus » (UE) 2026/1744 (24 juillet 2026).
Ce report ne touche ni au RGPD (art. 22 applicable depuis 2018) ni à la directive (UE)
2023/2225 sur le crédit aux consommateurs, applicable depuis le 20 novembre 2026.

## 2. Checklist AI Act

| Obligation (système à haut risque) | Comment le projet y répond | Preuve |
|---|---|---|
| Gestion des risques (art. 9) | Mesure des disparités, atténuations comparées, décision documentée | `reports/fairness_baseline.json`, `fairness_mitigated.json`, Model Card §7 |
| Données et gouvernance (art. 10) | Données versionnées DVC, contrat `dataset.yaml`, attributs sensibles déclarés | `dvc.lock`, `dataset.yaml`, Model Card §5-6 |
| Documentation technique (art. 11) | Code, manifests, image et modèle traçables par Git | dépôt, `packaging/model/metadata.json` |
| Journalisation (art. 12) | Chaque prédiction journalisée en JSON, collectée dans Loki (72 h) | `packaging/app/serve.py`, `monitoring/` |
| Transparence (art. 13) | Model Card, explications locales des décisions | `model-card/model-card.md`, `reports/explanations_local.md` |
| Contrôle humain (art. 14) | Usage prévu = aide à la décision ; non automatisé en production réelle | Model Card §2, §9 (écart : pas de vrai workflow humain) |
| Exactitude, robustesse, cybersécurité (art. 15) | Métriques au seuil métier, monitoring, image durcie, scans, RBAC | `reports/trivy_*.txt`, `modelscan_*.txt`, `k8s/rbac-scoring.yaml` |

## 3. Preuves produites

- `reports/trivy_full.txt`, `trivy_critical.txt`, `trivy_distroless.txt` : CVE de l'image de
  référence et de l'image durcie ; `packaging/Dockerfile.distroless` (non-root, sans shell).
- `reports/modelscan_pickle.txt` (CRITICAL `posix.system`), `modelscan_onnx.txt` (`No issues`),
  `skops.io.get_untrusted_types` : audit des trois formats de sérialisation.
- `reports/fairness_baseline.json` et `.txt` : un rapport par attribut sensible, au seuil du
  champion v16 (0,3182), avec IC 95 % bootstrap et alerte sur les groupes < 30.
- `reports/fairness_mitigated.json` : trois familles d'atténuation + test de proxy par attribut.
- `reports/shap_summary_bar.png`, `shap_beeswarm.png`, `shap_importance.json`, trois
  `shap_waterfall_*.png` et `explanations_local.md` : importance globale et motifs individuels.
- `model-card/model-card.md` (11 sections), `k8s/rbac-scoring.yaml` (moindre privilège),
  `k8s/mlflow-creds-source.yaml` (ExternalSecret, aucune valeur en clair).

## 4. Écarts identifiés

- Aucun workflow de **supervision humaine** réel : l'API rend une probabilité et une décision,
  mais personne ne valide le refus dans le prototype.
- Les attributs sensibles sont petit effectifs (`foreign_worker=no` : 6 demandes) et le codage
  du sexe via `personal_status` est contesté : les écarts mesurés ne sont pas tous concluants.
- Aucune analyse d'impact sur les droits fondamentaux (art. 27), aucune AIPD (RGPD art. 35),
  pas de conservation de la documentation à 10 ans ni d'enregistrement dans la base de l'UE.
- Les alertes de dérive et l'analyse du canary sont encore expérimentales (Lab 7) ; la
  dérive d'équité en production n'est pas mesurée en continu.

## 5. Recommandations

Pour un usage réel à haut risque : nommer un responsable et un comité d'éthique, réaliser
l'AIPD et l'analyse d'impact art. 27, intégrer une intervention humaine obligatoire avant tout
refus, valider une politique d'équité (et son coût) avec les parties prenantes, signer l'image
(Cosign) et vérifier le digest, conserver journaux et documentation 10 ans, enregistrer le
système dans la base de l'UE et prévoir un audit annuel. Sur le plan technique, surveiller les
taux d'acceptation par groupe en Prometheus et déclencher un ré-entraînement sur dérive
d'équité, pas seulement sur dérive des variables.

## Sources

- Règlement (UE) 2024/1689 (AI Act), annexe III point 5 b, art. 9 à 15, 27 et 86.
- Règlement « Digital Omnibus » (UE) 2026/1744, JO du 24/07/2026 (report annexe III au
  02/12/2027).
- RGPD : règlement (UE) 2016/679, art. 22 (décisions automatisées) et art. 35 (AIPD) ;
  CJUE C-634/21 (SCHUFA, 07/12/2023) et C-203/22 (27/02/2025).
- Directive (UE) 2023/2225, applicable depuis le 20/11/2026.
- Mitchell et al., *Model Cards for Model Reporting*, FAT* 2019.
- Grömping, *South German Credit Data*, 2019 (codage de `personal_status`).
