# Rapport — Lab 4 : packaging du modèle

Binôme : Zayani-amine · Dataset : german-credit (`name` de dataset.yaml) · Modèle : `scoring-model` v15 (`scoring-model@champion`)

## 1. Comparatif des tailles

| Image | Taille (docker image inspect) | Taille (docker images) | CVE HIGH + CRITICAL |
|---|---|---|---|
| `scoring-api:naive` | 608 Mo | 2,27 Go | 594 (584 HIGH, 10 CRITICAL) |
| `scoring-api:optimized` | 125 Mo | 535 Mo | 62 (62 HIGH, 0 CRITICAL) |
| `scoring-api:bentoml` | 365 Mo | 1,44 Go | 121 (120 HIGH, 1 CRITICAL) |

Les deux colonnes de taille mesurent la même image avec deux outils différents : avec le
store d'images containerd de Docker Desktop, `docker images` affiche la somme des couches
non compressées (2,27 Go / 535 Mo / 1,44 Go), tandis que `docker image inspect -f '{{.Size}}'`
donne la taille de l'image pour la plateforme courante (608 / 125 / 365 Mo). La taille réellement occupée par le
runtime de l'image optimisée, mesurée dans un conteneur (`du -sh /`) est de **388 Mo** (dont
264 Mo de dépendances dans `/deps`) : l'image respecte bien la limite de 500 Mo, qui est
également la valeur utilisée par `make check-m4`. Le gain est d'environ **5×** sur la baseline.

La baseline `naive` est le résultat direct d'un `COPY . /app` sur `python:3.12` complet :
elle embarque `.git`, `data/`, `.env` et un interpréteur root. L'image `optimized` est multi-stage
(`python:3.12-slim` + `pip install --target=/deps` + runtime), avec une liste blanche de
`.dockerignore`, un utilisateur `ml` (UID 10001) et le modèle copié dans la dernière couche.

## 2. Comparatif des latences

Tableau recopié de `reports/benchmark.md` (x86_64, Python 3.12.15, 1000 appels par backend
après 10 appels de chauffe, modèle v15) :

| Backend | P50 (ms) | P95 (ms) | P99 (ms) |
|---|---|---|---|
| sklearn_pipeline | 10.920 | 26.557 | 32.356 |
| onnx_python | 0.143 | 0.271 | 0.417 |
| onnx_batch_100 | 0.519 | 0.807 | 1.001 |

Accélération mesurée : **×76,3** entre le pipeline scikit-learn et ONNX Runtime sur une ligne.

## 3. Interprétation

- **Taille** : l'image optimisée est plus petite car elle part de `python:3.12-slim` (pas de
  compilateurs ni d'outils Debian), installe uniquement les dépendances de serving dans un
  stage `builder` (`/deps`), n'embarque ni MLflow ni scikit-learn ni skl2onnx, et copie le
  modèle en dernière couche pour profiter du cache Docker. Le `.dockerignore` en liste blanche
  réduit le contexte de build à quelques centaines de ko et empêche `.env` de fuir.
- **Latence** : sur une seule ligne, le temps du pipeline scikit-learn est dominé par son
  surcoût fixe (validation du DataFrame, sélection des colonnes par leur nom, un appel Python
  par transformateur). Le graphe ONNX, lui, est un calcul natives compilé dans ONNX Runtime :
  l'inférence pure tombe à 0,14 ms. Un lot de 100 lignes coûte 0,52 ms, soit ~0,005 ms par
  ligne : le batching amortit encore le surcoût fixe.
- **Scans** : Trivy trouve 62 vulnérabilités HIGH dans l'image slim optimisée contre 594
  (dont 10 CRITICAL) dans la naive : réduire le nombre de paquets Debian réduit
  mécaniquement la surface d'attaque. ModelScan ne relève aucun problème dans `model.onnx`
  (`No issues found`, 1 fichier ignoré) — un graphe protobuf déclaratif ne contient pas de
  code exécutable — mais détecte un opérateur `posix.system` CRITICAL dans `malicious.pkl`.
  C'est la démonstration que le danger vient du format pickle, pas du modèle : le modèle stocké
  dans MLflow est un `skops` (types non fiables : `numpy.dtype`, autorisé au Lab 1).

## 4. Choix recommandé

Retenir **`scoring-api:optimized`** (`localhost:5001/scoring-api:1.0.0`) en production :
elle est 5× plus petite que la baseline, exécute le graphe ONNX 76× plus vite en unitaire,
tourne en non-root avec un healthcheck, n'embarque aucun secret et ne dépend d'aucun service
externe au démarrage (le modèle est figé dans l'image, traçable par les labels MLflow).
La variante BentoML reste un bon outil de développement (schéma typé, hot-reload, `/docs`
automatique) mais son image est 3× plus grosse et son modèle reste un pickle joblib ; on ne
la pousse pas en production. L'image naïve est à proscrire : root, secrets inclus et
1 Go de paquets inutiles.

## 5. Pistes d'amélioration

- **Quantization INT8** du graphe ONNX (`onnxruntime.quantization`) pour réduire encore la
  taille du modèle et accélérer l'inférence sur CPU.
- **Image distroless** (`gcr.io/distroless/python3`) ou image `scratch` avec un binaire
  statique, pour supprimer le shell et les paquets Debian restants (62 CVE HIGH).
- **Préchargement du modèle dans un Init Container** ou un `emptyDir` partagé, afin de
  découpler le cycle de vie du modèle de celui de l'image et de ne reconstruire que le code.
- **Batching dynamique** côté serveur (KServe / Triton) pour exploiter le passage de 0,14 ms
  à 0,005 ms par ligne mesuré sur `onnx_batch_100`.
- **Signature et vérification** de l'image (cosign) et du modèle (sha256 déjà dans
  `metadata.json`) dans la CI/CD du Module 6.
