# 0003 — Secrets via External Secrets Operator

- Statut : Acceptée
- Date : 2026-12-19
- Décideur : Zayani-amine

## Decision

Voir le contexte et le choix ci-dessous.

## Contexte

Le Secret S3 était créé à la main depuis `.env` : aucune traçabilité, rotation impossible,
valeurs potentiellement recopiées dans un manifest versionné.

## Décision

Installer ESO, utiliser le namespace `storage` comme coffre simulé, un ServiceAccount dédié
en lecture d'un seul Secret, un SecretStore `kubernetes` et un ExternalSecret qui recopie les
deux clés dans `scoring` avec les annotations `serving.kserve.io/s3-*`.

## Conséquences

Secret possédé par l'ExternalSecret, resynchronisé toutes les minutes, aucune valeur secrète
dans Git ; en production, seul le provider du SecretStore change (Vault, AWS…).
