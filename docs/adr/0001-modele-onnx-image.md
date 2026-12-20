# 0001 — Modèle figé dans l'image au build

- Statut : Acceptée
- Date : 2026-12-08
- Décideur : Zayani-amine

## Contexte

Le serving doit être reproductible, rapide à démarrer (autoscaling Knative) et traçable.
Trois options étaient possibles : télécharger `@champion` depuis MLflow au démarrage, charger
le modèle depuis S3 dans un init container, ou figer le modèle dans l'image au build.

## Décision

Exporter le modèle en ONNX (`packaging/model/`), le versionner dans Git et le copier dans
l'image Docker. Le conteneur ne dépend ni de MLflow, ni de S3, ni de réseau au démarrage.

## Conséquences

- Une image = une version du modèle, immuable ; le rollback est un redéploiement de l'image.
- Une nouvelle version du modèle passe par un commit, la CI et un canary KServe.
- Le modèle reste petit (11 ko) ; au-delà de quelques dizaines de Mo, prévoir Git LFS.
- Le code de la CI ne peut pas joindre le MLflow du cluster : c'est ce choix qui le rend possible.
