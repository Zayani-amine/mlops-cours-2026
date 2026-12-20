# 0002 — Image de serving durcie

- Statut : Acceptée
- Date : 2026-12-19
- Décideur : Zayani-amine

## Decision

Voir le contexte et le choix ci-dessous.

## Contexte

L'image `python:3.12-slim` du Lab 4 embarque un shell, apt et des paquets Debian inutiles :
62 CVE HIGH/CRITICAL. Les images DHI `dhi.io/python:3.12-debian13` exigent un compte Docker
(401 en anonyme) ; `gcr.io/distroless/python3` fournit Python 3.11 ou 3.13, incompatible avec
les wheels cp312.

## Décision

Partir de `python:3.12-slim`, installer un venv dans le builder, puis retirer du runtime
`/bin/sh`, `dash`, apt/dpkg et les listes de paquets. Utilisateur 65532, HEALTHCHECK en forme exec.

## Conséquences

0 CVE HIGH/CRITICAL mesurée par Trivy, API inchangée, débogage via `--entrypoint python`
au lieu d'un shell.
