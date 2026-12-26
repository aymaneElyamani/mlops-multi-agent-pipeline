# Pipeline MLOps Multi-Agents — Architecture, Déploiement et Évaluation

# Introduction et Objectifs

Le projet **Pipeline MLOps Multi-Agents** est une plateforme web MLOps orientée **Human-in-the-Loop (HITL)** qui automatise le cycle complet d’un pipeline de Machine Learning supervisé (régression et classification) grâce à quatre agents IA spécialisés collaborant sous supervision humaine.

> La simplicité est une grande vertu, mais elle exige beaucoup de travail pour être atteinte et de l’éducation pour être appréciée.
>
> —  Edsger W. Dijkstra On the nature of Computing Science

## Aperçu des Exigences

<div class="formalpara">

<div class="title">

Qu’est-ce que la plateforme Pipeline MLOps Multi-Agents ?

</div>

L’objectif principal de la plateforme est de permettre à un utilisateur métier, un Data Scientist ou un ingénieur ML d’importer un jeu de données au format CSV, de formuler en langage naturel l’objectif prédictif souhaité, puis de superviser un pipeline automatisé qui prépare les données, entraîne plusieurs modèles candidats, sélectionne le meilleur et livre un modèle complet prêt à être testé en ligne et téléchargé.

</div>

<div>

<div class="title">

Fonctionnalités principales

</div>

- **Authentification et isolation multi-utilisateurs** : inscription et connexion sécurisées par identifiant et mot de passe. Chaque utilisateur dispose d’un espace privé regroupant ses jeux de données, ses conversations de pipeline et ses modèles validés.

- **Gestion des jeux de données** : téléversement direct de fichiers CSV vers un espace de stockage objet sécurisé, consultation de la bibliothèque personnelle, réutilisation sur plusieurs expériences et suppression contrôlée.

- **Orchestration multi-agents spécialisée** :

  - **Agent Data** : analyse du schéma et des statistiques du jeu de données (sans exposer les données individuelles au modèle de langage), séparation en jeux d’entraînement, de validation et de test, puis proposition et application d’un plan de nettoyage et d’encodage.

  - **Agent Training** : proposition d’un plan d’entraînement adapté à la tâche (régression linéaire, arbre de décision, forêt aléatoire, régression logistique), entraînement des modèles candidats et évaluation sur le jeu de validation.

  - **Agent QA** : sélection déterministe du meilleur modèle selon la métrique de référence de la tâche (erreur absolue moyenne en régression, score F1 macro en classification), suivie d’une évaluation finale unique sur le jeu de test indépendant.

  - **Agent Release** : assemblage et vérification d’un paquetage final autonome regroupant le prétraitement appris et le modèle retenu, prêt à prédire directement sur des données brutes.

- **Contrôle humain (Human-in-the-Loop)** : mise en pause persistante avant chaque décision critique (nettoyage des données, entraînement des modèles et mise en production), avec possibilité d'**Approuver**, de **Modifier le plan** via un éditeur visuel ou de **Demander une révision** par retour en langage naturel.

- **Dialogue multi-tours et gestion d’ambiguïté** : lorsque l’objectif ou la colonne cible est ambigu, l’assistant interrompt l’automatisation et pose une question claire dans la conversation, permettant à l’utilisateur de répondre ou de changer de fichier CSV en cours de route.

- **Restitution claire, téléchargement et test en direct** : chaque étape est résumée dans un langage naturel accessible sans exposer de détails techniques internes ; une fois le modèle validé, l’utilisateur peut télécharger les artefacts finaux ou partager un lien public vers une interface interactive permettant de tester des prédictions en direct.

</div>

## Objectifs de Qualité

| N° | Qualité | Motivation |
|----|----|----|
| 1 | Fiabilité ML (Zéro fuite de données) | Le découpage entre entraînement, validation et test est réalisé avant toute transformation ; les paramètres de nettoyage sont appris uniquement sur l’entraînement et le jeu de test n’est évalué qu’une seule fois sur le modèle gagnant. |
| 2 | Contrôle Humain et Traçabilité | Chaque décision critique passe par une porte de validation humaine enregistrée de façon persistante, permettant d’auditer l’historique des approbations et de reprendre une exécution à tout moment. |
| 3 | Simplicité de Déploiement et d’Usage | Le livrable final est un artefact autonome capable de traiter directement des données brutes, accompagné d’une interface web interactive de prédiction et d’un point d’accès prêt à être consommé par des applications tierces. |
| 4 | Sécurité et Confidentialité | Les jeux de données, exécutions et modèles sont strictement cloisonnés par utilisateur. Les lignes brutes des fichiers CSV ne sont jamais envoyées au fournisseur de modèle de langage et les chemins internes de stockage restent invisibles côté utilisateur. |
| 5 | Testabilité et Maintenabilité | L’ensemble de la chaîne fonctionnelle peut être vérifié de manière reproductible et hors-ligne grâce à des tests automatisés couvrant les scénarios nominaux, les cas limites et les erreurs. |

Objectifs de qualité prioritaires

## Parties Prenantes (Stakeholders)

| Rôle | Attentes et objectifs |
|----|----|
| Data Scientist / Utilisateur métier | Importer un jeu de données, exprimer son besoin en langage naturel, examiner ou ajuster les plans proposés, tester le modèle en ligne et récupérer un artefact fiable. |
| Ingénieur MLOps / DevOps | Disposer d’une plateforme reproductible en environnement de développement local, automatisée par intégration et déploiement continus, et déployable sur Kubernetes. |
| Équipe de développement | Maintenir une séparation claire entre l’interface utilisateur, les services métier, l’orchestration des agents et l’accès aux données pour faciliter les évolutions. |
| Encadrants et jury académique | Évaluer la conformité aux exigences du projet : collaboration multi-agents sécurisée, absence de fuite de données, validation humaine, déploiement de bout en bout et comparaison rigoureuse entre approche agentique et approche classique. |

Parties prenantes du projet

# Contraintes d’Architecture

Cette section synthétise les principales contraintes techniques, de sécurité et d’infrastructure qui cadrent la conception du système.

## Contraintes Techniques et d’Infrastructure

| ID | Contrainte | Contexte et motivation |
|----|----|----|
| CT1 | Backend Python 3.12+ (FastAPI & LangGraph) | L’écosystème Data Science (`pandas`, `scikit-learn`, `joblib`) et l’orchestration multi-agents (`langchain`, `langgraph`) s’appuient sur Python 3.12+ avec gestion reproductible des dépendances (`uv`). |
| CT2 | Frontend Web SPA (React + TypeScript) | Interface réactive permettant le suivi des conversations, l’édition visuelle des plans HITL, la gestion des jeux de données et le test en direct des modèles déployés. |
| CT3 | Artefact ML autonome (`scikit-learn`) | Le modèle final (`pipeline.joblib`) ne dépend d’aucune classe Python personnalisée afin d’être chargeable et exécutable dans n’importe quel environnement `scikit-learn`. |
| CT4 | Inférence LLM externe (Groq API) | Le raisonnement des agents repose sur l’API Groq ; la clé d’accès est injectée par Secret Kubernetes et n’est jamais versionnée dans Git. |
| CT5 | Persistance PostgreSQL & Stockage Objet MinIO (S3) | PostgreSQL 16 stocke les métadonnées applicatives et les checkpoints LangGraph ; MinIO stocke les jeux de données CSV et les artefacts versionnés par exécution. |
| CT6 | Déploiement Kubernetes et automatisation CI/CD | Déploiement déclaratif sur Kubernetes/Minikube via Kustomize, couplé aux workflows GitHub Actions (CI + CD) et au registre d’images GHCR. |

Contraintes techniques majeures

## Contraintes de Sécurité et de Gouvernance

| ID | Contrainte | Contexte et motivation |
|----|----|----|
| CS1 | Isolation des outils par agent | Chaque agent ne dispose que des outils de son périmètre ; seul l’Agent Release peut empaqueter/publier un modèle, et uniquement après validation QA et approbation humaine. |
| CS2 | Confidentialité des données vis-à-vis du LLM | Les agents échangent uniquement des schémas, des statistiques agrégées et des références internes — aucune ligne brute du dataset n’est transmise au modèle de langage. |
| CS3 | Contrôle humain obligatoire (HITL) | Toute action critique (nettoyage, entraînement, mise en production) suspend l’exécution jusqu’à validation explicite d’un opérateur humain. |
| CS4 | Cloisonnement multi-utilisateurs et masquage des chemins | Les ressources sont isolées par compte authentifié (JWT) et les réponses API filtrent les chemins internes de stockage et identifiants techniques via `PipelineResponsePresenter`. |

Contraintes de sécurité et confidentialité

# Périmètre et Contexte du Système

Ce chapitre situe **mlops-multi-agent-pipeline** dans son environnement : les acteurs humains qui interagissent avec lui et les services externes dont il dépend.

## Contexte Métier

<figure>
<img src="docs/arc42/img/3.1_business-context.png" alt="3.1 business context" />
</figure>

<div class="formalpara">

<div class="title">

Data Scientist / Utilisateur ML

</div>

L’utilisateur s’authentifie sur l’interface web, importe un dataset CSV, décrit son objectif prédictif en langage naturel, suit la progression du pipeline sur les 4 étapes (`Data → Training → QA → Release`), valide ou ajuste chaque proposition d’agent, puis télécharge le package final `pipeline.joblib`.

</div>

<div class="formalpara">

<div class="title">

Fournisseur LLM (Groq API)

</div>

Service externe d’inférence LLM utilisé par les agents LangChain/LangGraph pour identifier le type de problème (régression ou classification), repérer la colonne cible, proposer un plan de nettoyage adapté et choisir les modèles candidats à entraîner.

</div>

<div class="formalpara">

<div class="title">

Stockage Objet (MinIO / S3)

</div>

Stockage persistant compatible S3 hébergeant les datasets CSV importés par les utilisateurs ainsi que l’ensemble des artefacts produits par chaque exécution (`preprocessor.joblib`, modèles candidats, rapports QA et package final `release/v1.0.0/`).

</div>

<div class="formalpara">

<div class="title">

Base de données (PostgreSQL)

</div>

Base relationnelle stockant les comptes utilisateurs, le catalogue des datasets, l’historique des conversations/runs, le journal d’audit des validations humaines (`run_approvals`) ainsi que les checkpoints LangGraph (`PostgresSaver`) nécessaires à la reprise après pause HITL.

</div>

## Contexte Technique

<figure>
<img src="docs/arc42/img/3.2_technical-context.png" alt="3.2 technical context" />
</figure>

La plateforme se compose de deux applications principales reliées à trois services d’infrastructure :

<div class="formalpara">

<div class="title">

Frontend (`front-multi-agents`)

</div>

Application Single Page (SPA) développée en React 19, TypeScript et Tailwind CSS v4. En développement, le serveur Vite (port `5173`) sert la SPA et proxifie les appels `/api/*` vers le backend FastAPI afin d’éviter tout problème CORS.

</div>

<div class="formalpara">

<div class="title">

Backend (`server-multi-agents`)

</div>

API HTTP Python 3.12 construite avec FastAPI et servie par Uvicorn (port `8000`). Elle orchestre le graphe multi-agents LangGraph, exécute localement les calculs `pandas` et `scikit-learn`, synchronise les fichiers vers MinIO via `boto3` et persiste l’état dans PostgreSQL via SQLAlchemy (`psycopg` v3) et `langgraph-checkpoint-postgres`.

</div>

| Interface métier | Canal / Protocole | Format & Authentification |
|----|----|----|
| Interface utilisateur web | HTTP / HTTPS (port 5173) | SPA React + proxy Vite `/api` |
| API REST métier | HTTP / REST (port 8000) | JSON + multipart/form-data (upload CSV), en-tête `Authorization: Bearer <JWT>` |
| Inférence LLM | HTTPS TLS (sortant) | API Groq via `langchain-groq` + clé `GROQ_API_KEY` |
| Persistance relationnelle & checkpoints | TCP 5432 | PostgreSQL 16 via `SQLAlchemy` (`postgresql+psycopg://`) et `PostgresSaver` |
| Stockage fichiers & artefacts | HTTP 9000 (API) / 9001 (Console) | Protocole S3 (`boto3`) sur le bucket `mlops-artifacts` |

Interfaces et canaux techniques

# Stratégie de Solution

Les décisions structurantes suivantes répondent directement aux [objectifs de qualité](#_objectifs_de_qualité) et aux [contraintes techniques](<#Contraintes Techniques>).

<div class="formalpara">

<div class="title">

1\. Orchestration multi-agents pilotée par état partagé (LangGraph)

</div>

Plutôt qu’un agent monolithique difficile à contrôler, le pipeline est découpé en quatre nœuds spécialisés (`data`, `training`, `qa`, `release`) reliés par des transitions conditionnelles dans un `StateGraph(PipelineState)`. L’état partagé transporte uniquement des références de fichiers et des statuts (`STARTING`, `DATA_READY`, `MODELS_EVALUATED`, `QA_PASSED`, `RELEASE_READY`, `FAILED`), garantissant qu’aucune ligne de dataset n’entre dans le contexte du LLM.

</div>

<div class="formalpara">

<div class="title">

2\. Validation humaine native par interruptions et checkpoints (HITL)

</div>

Pour mettre le pipeline en pause de façon fiable sans bloquer de thread serveur :

</div>

- Les agents **Data** et **Training** utilisent `HumanInTheLoopMiddleware` de LangChain sur les outils critiques (`cleaning_partitions`, `train_models`).

- L’agent **Release** utilise la primitive `interrupt()` de LangGraph avant `create_release_package`.

- L’état complet du graphe est persisté dans PostgreSQL via `PostgresSaver` (clé `thread_id = run_id`), avec repli automatique sur `InMemorySaver` en test SQLite. Un redémarrage du serveur ne fait donc pas perdre une conversation en attente d’approbation.

<div class="formalpara">

<div class="title">

3\. Artefact de production unique (`sklearn.pipeline.Pipeline`)

</div>

Au lieu d’exporter des scripts de nettoyage sur mesure et plusieurs fichiers séparés (`encoders.joblib` + `imputation_values.json` + `model.joblib`), l’outil `cleaning_partitions` ajuste un `ColumnTransformer` scikit-learn standard (`SimpleImputer` + `OneHotEncoder`/`OrdinalEncoder`, `remainder="passthrough"`) sauvegardé dans `preprocessor.joblib`. Lors de la phase Release, le préprocesseur déjà ajusté et le modèle gagnant QA sont assemblés sans ré-entraînement en un unique `Pipeline([("preprocess", preprocessor), ("model", model)])` vérifié et exporté sous `release/v1.0.0/pipeline.joblib`.

</div>

<div class="formalpara">

<div class="title">

4\. Architecture backend en couches (`repositories → services → api`)

</div>

Le backend FastAPI sépare strictement :

</div>

- `app/api/` : validation des requêtes/réponses Pydantic et routage HTTP (`auth.py`, `datasets.py`, `runs.py`).

- `app/services/` : logique métier, sécurité JWT/scrypt, stockage MinIO, traduction des états LangGraph en réponses naturelles (`hitl_service.py`) et exécution des runs (`pipeline_service.py`).

- `app/repositories/` et `app/db/` : requêtes SQLAlchemy isolées par `user_id`.

<div class="formalpara">

<div class="title">

5\. Expérience utilisateur orientée conversation

</div>

L’interface React (`front-multi-agents`) représente chaque pipeline comme une conversation dotée d’un rail de progression à 4 étapes, d’explications en langage naturel (`assistant_message`), d’un éditeur visuel de plans (avec bascule JSON avancée) et de boutons de téléchargement direct à la fin de la release.

</div>

# Vue des Blocs de Construction

Cette section décompose le système de manière hiérarchique : vue globale (Niveau 0), architecture interne du backend FastAPI (Niveau 1) et vue détaillée de l’orchestration multi-agents (Niveau 2).

## Niveau 0 : Système global

<figure>
<img src="docs/arc42/img/5.0_level0.png" alt="5.0 level0" />
</figure>

Le système **mlops-multi-agent-pipeline** repose sur deux applications distinctes qui communiquent en REST/JSON :

| Bloc | Responsabilité |
|----|----|
| `front-multi-agents` | Interface web React + TypeScript + Tailwind CSS v4 permettant l’authentification, l’upload CSV, le suivi conversationnel multi-tours des pipelines, la validation HITL, le téléchargement des artefacts et le **Model Playground** public (`/s/{run_id}`). |
| `server-multi-agents` | API REST FastAPI, gestion des utilisateurs et datasets, orchestration LangGraph des 4 agents ML, serving public des modèles (`/serve`), stockage MinIO et persistance PostgreSQL. |

Blocs de Niveau 0

## Niveau 1 : Boîte blanche `server-multi-agents`

<figure>
<img src="docs/arc42/img/5.1_level1-mlops_api.png" alt="5.1 level1 mlops api" />
</figure>

Le backend applique une décomposition en couches strictes afin d’isoler l’exposition HTTP, la logique métier, la persistance relationnelle et l’exécution des agents ML.

| Module | Responsabilité |
|----|----|
| [app/api](#_api_boîte_noire) | Point d’entrée FastAPI (`main.py`), injection de dépendances JWT/DB (`dependencies.py`), schémas Pydantic (`schemas.py`) et routeurs `auth.py`, `datasets.py`, `runs.py`, `serving.py`. |
| [app/services](#_services_boîte_noire) | Services métier : `AuthService`, `DatasetService`, `PipelineService`, `ServingService`, `StorageService`, `PipelineResponsePresenter` (`response_presenter.py`), `hitl_service.py` et client `llm.py`. |
| [app/repositories & app/db](#_repositories_db_boîte_noire) | Modèles ORM SQLAlchemy (`users`, `datasets`, `pipeline_runs`, `run_approvals`), fabrique de sessions (`session.py`) et dépôts de requêtes typées. |
| [app/pipeline](#_pipeline_boîte_noire) | Définition de `PipelineState`, graphe `StateGraph` (`graph.py`), gestion du checkpointer `PostgresSaver` / `InMemorySaver` (`checkpoints.py`) et point d’entrée CLI (`run.py`). |
| [app/agents](#_agents_boîte_noire) | Quatre agents spécialisés (`data`, `training`, `qa`, `release`), leurs outils LangChain (`tools/`), leurs schémas Pydantic et la configuration centrale des métriques (`agents_config.py`). |

Blocs internes de `server-multi-agents::app`

### api (Boîte noire)

Responsabilité  
Exposer l’API REST documentée OpenAPI (`/docs`), initialiser la base et le checkpointer dans le `lifespan` FastAPI, valider les payloads entrants et appliquer le middleware CORS.

Interfaces  

| Route | Description |
|----|----|
| `/health` | Sonde de disponibilité (`{"status": "ok"}`) utilisée par Kubernetes et Docker. |
| `/auth/*` | Inscription (`POST /register`), connexion (`POST /login`) et profil courant (`GET /me`). |
| `/datasets/*` | Upload CSV (`POST /upload`), listage (`GET /`) et suppression (`DELETE /{dataset_id}`). |
| `/pipeline/runs/*` | Création d’un run (`POST`), historique (`GET`), détail (`GET /{run_id}`), reprise HITL (`POST /{run_id}/resume`), réponse conversationnelle (`POST /{run_id}/messages`), suppression (`DELETE /{run_id}`) et téléchargement d’artefacts (`GET /{run_id}/artifacts/{artifact_name}`). |
| `/serve/*` | Endpoints publics sans authentification pour consulter le schéma et les métriques d’un modèle déployé (`GET /{run_id}`) et exécuter des prédictions en direct (`POST /{run_id}/predict`). |

### services (Boîte noire)

Responsabilité  
Orchestrer les cas d’usage métier sans couplage aux détails HTTP :

- `AuthService` (`app/services/auth_service.py`) : hachage salé `hashlib.scrypt` et génération/vérification de jetons JWT (`PyJWT`).

- `DatasetService` (`app/services/dataset_service.py`) : validation des fichiers CSV (extension, taille, contenu non vide), upload vers MinIO (`s3://…​`) et téléchargement temporaire local lors de l’exécution d’un run.

- `StorageService` (`app/services/storage_service.py`) : client S3 `boto3` vers MinIO avec bascule transparente en mode `local` pour les tests hors-ligne.

- `PipelineService` (`app/services/pipeline_service.py`) : cycle de vie d’un pipeline (création en base, invocation LangGraph, gestion des réponses `NEEDS_INPUT`, synchronisation des artefacts vers MinIO, reprise après approbation et accès sécurisé aux fichiers).

- `PipelineResponsePresenter` (`app/services/response_presenter.py`) : projection stricte de l’état interne LangGraph/DB vers les DTO publics REST — masque les chemins disque/S3, les `model_id` internes et les échanges techniques entre agents, tout en générant des résumés lisibles en langage naturel.

- `hitl_service.py` (`app/services/hitl_service.py`) : extraction des interruptions LangGraph, validation métier des plans édités (colonnes valides, exclusion de la cible, attribution automatique d’identifiants internes de modèles) et construction des commandes `Command(resume=…​)`.

- `ServingService` (`app/services/serving_service.py`) : chargement mis en cache (`lru_cache`) de `pipeline.joblib` (avec repli MinIO), exposition du schéma d’entrée (`input_schema`) et inférence publique sur données brutes (unique ou par lot).

### repositories & db (Boîte noire)

Responsabilité  
Encapsuler tout accès SQL via SQLAlchemy 2.x (`UserRepository`, `DatasetRepository`, `PipelineRepository`) en filtrant systématiquement par `user_id` pour garantir l’isolation des comptes.

### pipeline (Boîte noire)

Responsabilité  
Assembler le graphe déterministe `START → data → training → qa → release → END` avec routage conditionnel sur le statut (`DATA_READY`, `EVALUATING_DONE`, `QA_PASSED`) et persistance d’état via `PostgresSaver`.

### agents (Boîte noire)

Responsabilité  
Exécuter chaque étape du cycle ML supervisé via des outils déterministes (`pandas`, `scikit-learn`, `joblib`) pilotés par le LLM Groq.

## Niveau 2 : Orchestration Multi-Agents (`app/pipeline` + `app/agents`)

<figure>
<img src="docs/arc42/img/5.2_level2-pipeline_agents.png" alt="5.2 level2 pipeline agents" />
</figure>

| Agent | Outils principaux | Artefacts & Porte HITL |
|----|----|----|
| **1. Data Agent** (`app/agents/data/`) | `load_dataset`, `split_dataset`, `analyze_dataset`, `cleaning_partitions` | Produit `partitions.json`, `cleaned_*.csv`, `preprocessor.joblib` (`ColumnTransformer`) et `cleaned_partitions.json`. **Pause HITL** avant `cleaning_partitions` (`approve` / `edit` / `reject`). |
| **2. Training Agent** (`app/agents/training/`) | `train_models`, `evaluate_models` | Entraîne les candidats autorisés par tâche (`linear_regression`, `decision_tree_regressor`, `random_forest_regressor`, `logistic_regression`, `random_forest_classifier`) et génère `training_results.json` + `evaluation_results.json`. **Pause HITL** avant `train_models` (`approve` / `edit` / `reject`). |
| **3. QA Agent** (`app/agents/qa/`) | `select_best_model`, `evaluate_selected_model_on_test` | Classe les candidats sur validation (métrique primaire `MAE` ou `F1 macro`, départage par `model_id` croissant), fixe le gagnant, puis évalue une unique fois sur `cleaned_test.csv` et publie `qa_results.json` (`QA_PASSED`). |
| **4. Release Agent** (`app/agents/release/`) | `create_release_package` | **Pause HITL** (`approve` / `reject`) après `QA_PASSED`. Assemble `Pipeline([("preprocess", preprocessor), ("model", model)])` sans ré-entraînement, vérifie la cohérence des prédictions, extrait le schéma des features (`input_schema`) et écrit `release/v1.0.0/pipeline.joblib` + `metadata.json`. |

Détail des 4 agents du pipeline

# Vue d’Exécution (Runtime)

Cette section illustre les deux scénarios dynamiques clés du système : le démarrage d’un pipeline avec boucle de validation humaine (HITL) / clarification multi-tours, et la phase finale de packaging Release suivie du téléchargement et du serving public.

## Scénario 1 : Démarrage d’un pipeline et validation humaine (HITL)

<figure>
<img src="docs/arc42/img/6.1_hitl-pipeline-execution.png" alt="6.1 hitl pipeline execution" />
</figure>

<div>

<div class="title">

Déroulement détaillé

</div>

1.  L’utilisateur téléverse un fichier CSV dans l’interface React (`POST /datasets/upload`) puis soumet son objectif prédictif (`POST /pipeline/runs`).

2.  `PipelineService` résout le dataset (téléchargement local depuis MinIO si `s3://…​`), enregistre la ligne `pipeline_runs` en base PostgreSQL et invoque le graphe LangGraph avec `config={"configurable": {"thread_id": run_id}}`.

3.  Le **Data Agent** exécute automatiquement `load_dataset`, `split_dataset` et `analyze_dataset`, puis appelle `cleaning_partitions` avec son plan proposé.

4.  Le middleware `HumanInTheLoopMiddleware` intercepte l’appel avant exécution, sérialise l’état dans PostgreSQL via `PostgresSaver` et renvoie un payload `interrupt`.

5.  `PipelineResponsePresenter.present()` projette l’état interne vers une réponse HTTP `201` propre (sans chemins internes ni `model_id`) au statut `WAITING_APPROVAL` — ou `NEEDS_INPUT` si l’agent pose une question de clarification sur la cible ou le CSV — contenant un `assistant_message` lisible et la structure `pending_approval`.

6.  Dans l’interface React, l’utilisateur consulte le plan et clique sur **Approuver**, **Modifier le plan** (éditeur visuel ou JSON validé avant reprise) ou **Rejeter avec feedback**, ce qui appelle `POST /pipeline/runs/{run_id}/resume`. En statut `NEEDS_INPUT`, il répond directement dans le fil de discussion (`POST /pipeline/runs/{run_id}/messages`, avec changement optionnel de CSV).

7.  `PipelineService` journalise la décision dans `run_approvals`, reprend le graphe depuis le checkpoint via `Command(resume=…​)` et poursuit automatiquement vers le **Training Agent** (qui marquera une seconde pause HITL avant `train_models`).

</div>

## Scénario 2 : Packaging Release, téléchargement et serving public

<figure>
<img src="docs/arc42/img/6.2_release-packaging-download.png" alt="6.2 release packaging download" />
</figure>

<div>

<div class="title">

Déroulement détaillé

</div>

1.  Une fois le **QA Agent** terminé (`QA_PASSED`), le **Release Agent** met le pipeline en pause via `interrupt()` et présente l’algorithme retenu, son score de validation et ses métriques sur le jeu de test.

2.  Lorsque l’utilisateur approuve la release (`POST /pipeline/runs/{run_id}/resume` avec `{"decision": "approve"}`), `create_release_package` vérifie la cohérence entre l’état du pipeline, `qa_results.json` et `cleaned_partitions.json`.

3.  L’outil charge le `preprocessor.joblib` déjà ajusté et le modèle gagnant `model_*.joblib`, les encapsule dans `sklearn.pipeline.Pipeline([("preprocess", preprocessor), ("model", model)])` sans aucun ré-entraînement, vérifie que les prédictions correspondent exactement au modèle source et extrait le schéma des features d’entrée (`input_schema`).

4.  Le package est écrit dans `output/<run_id>/release/v1.0.0/` (`pipeline.joblib` et `metadata.json`), puis synchronisé dans MinIO (`s3://mlops-artifacts/runs/<run_id>/…​`).

5.  `PipelineResponsePresenter` retourne `status: "RELEASE_READY"` accompagné des liens de téléchargement (`artifacts`) et du lien partageable `/s/{run_id}`.

6.  L’utilisateur peut télécharger `pipeline.joblib` (`GET /pipeline/runs/{run_id}/artifacts/…​`, authentifié JWT) ou ouvrir le **Model Playground** public (`/s/{run_id}`), qui interroge `GET /serve/{run_id}` pour générer le formulaire dynamique et appelle `POST /serve/{run_id}/predict` via `ServingService` pour exécuter des prédictions en direct.

</div>

# Vue de Déploiement et CI/CD

Le déploiement Kubernetes cible Minikube avec les manifests Kustomize de `server-multi-agents/deploy/k8s/`. Il regroupe le frontend React servi par Nginx, l’API FastAPI qui exécute le pipeline LangGraph et l’inférence des modèles, PostgreSQL et MinIO. Groq fournit l’inférence LLM depuis un service externe.

<figure>
<img src="docs/arc42/img/7_deployment.png" alt="Architecture de déploiement Kubernetes et pipeline CI/CD" />
</figure>

## Architecture de Déploiement Kubernetes

Les ressources applicatives sont déclarées dans le namespace `mlops`. Chaque Deployment dispose d’un replica et utilise la stratégie `Recreate`. Le contrôleur Ingress et la résolution des noms locaux doivent être configurés dans l’environnement ; le script de déploiement ne les installe pas.

### Accès utilisateur et routage

- `http://mlops.local/` rejoint le Service `mlops-frontend`, puis Nginx sur le port `8080`, qui sert l’application React compilée par Vite.

- Les appels `http://mlops.local/api/*` suivent le même chemin. Nginx retire le préfixe `/api` et transmet la requête au Service `mlops-api:80`, qui cible FastAPI sur le port `8000`. Par exemple, `/api/health` devient `/health` côté backend.

- `/docs` et `/openapi.json` sont routés directement par l’Ingress vers `mlops-api`. Les routes d’inférence `/serve` appartiennent à cette même API ; aucun Deployment d’inférence séparé n’est déclaré.

- `http://minio.mlops.local/` rejoint la console MinIO sur le port `9001`. L’API utilise le port interne `9000` pour le stockage S3.

L’Ingress autorise des corps de requête de `50m` et des délais de lecture/écriture de `3600s`. Le proxy Nginx du frontend applique également une limite de `50m`, avec des délais de `300s`. Aucun certificat TLS n’est déclaré dans l’Ingress.

### Cartographie des ressources

| Ressource | Fichier | Rôle et configuration |
|----|----|----|
| Namespace `mlops` | `namespace.yaml` | Regroupe les ressources du déploiement. |
| ConfigMap `mlops-api-config` | `configmap.yaml` | Configure MinIO (`STORAGE_BACKEND=minio`, endpoint interne sur `9000`, bucket `mlops-artifacts`), la durée JWT (`720` minutes) et les noms PostgreSQL (`mlops`). |
| Secrets `mlops-api-secrets` et `ghcr-pull-secret` | Créés par le script CD | Clés applicatives, connexion PostgreSQL et identifiants MinIO ; authentification GHCR utilisée par les pods API et frontend. Les valeurs restent hors Git. |
| Deployment et Service `mlops-frontend` | `frontend.yaml` | Image `ghcr.io/<owner>/<repo>-frontend:<sha>`. Nginx sert le build React et relaie `/api/*`. Service `ClusterIP`, port `80` vers `8080`. |
| Deployment `mlops-api` | `deployment.yaml` | Image `ghcr.io/<owner>/<repo>:<sha>`. Uvicorn exécute `app.api.main:app` sur `8000` : authentification, datasets, runs, pipeline et serving. |
| Service `mlops-api` | `service.yaml` | `ClusterIP`, port `80` vers le port `8000` du pod API. |
| Ingress `mlops-api` | `ingress.yaml` | Routes `mlops.local` vers le frontend et Swagger ; `minio.mlops.local` vers la console MinIO. |
| Deployment, Service et PVC `postgres` | `postgres.yaml` | `postgres:16-alpine`, port interne `5432`. Données applicatives et checkpoints LangGraph ; PVC `postgres-data` de `5 Gi`. |
| Deployment, Service et PVC `minio` | `minio.yaml` | `cgr.dev/chainguard/minio:latest`, API S3 sur `9000`, console sur `9001` ; PVC `minio-data` de `10 Gi`. |
| PVC `pipeline-inputs` et `pipeline-output` | `inputs-pvc.yaml`, `output-pvc.yaml` | `10 Gi` chacun, montés dans `/app/inputs` et `/app/output`. Tous les PVC utilisent `ReadWriteOnce`. Le répertoire `/tmp` de l’API utilise un volume éphémère `emptyDir`. |

Ressources Kubernetes déclarées dans Kustomize

### Sécurité, sondes et ressources

- L’API s’exécute avec `UID/GID/fsGroup=10001`, un système de fichiers racine en lecture seule, sans élévation de privilèges et sans capacités Linux. Ses sondes startup, readiness et liveness interrogent `/health` ; le délai initial de liveness est de `30s`. Elle réserve `250m` CPU et `512 Mi` RAM, avec des limites de `1` CPU et `2 Gi`.

- Le frontend s’exécute avec `UID/GID=101`, sans élévation de privilèges et sans capacités Linux. Ses sondes readiness et liveness interrogent `/`. Il réserve `50m` CPU et `64 Mi` RAM, avec des limites de `250m` CPU et `256 Mi`.

- PostgreSQL utilise `pg_isready` pour ses sondes startup, readiness et liveness. MinIO s’exécute avec `UID/GID/fsGroup=65532` et utilise des sondes TCP sur `9000`.

## Intégration et déploiement continus

### Intégration continue (`.github/workflows/CI.yml`)

La CI se déclenche sur les push et pull requests vers `main` ou `develop` qui modifient le backend, le frontend ou les workflows CI/CD. Elle est aussi disponible via `workflow_dispatch` et `workflow_call`.

Deux jobs s’exécutent indépendamment sur `ubuntu-latest` :

- `test` installe Python 3.12 et les dépendances verrouillées avec `uv sync --locked --group dev`, puis lance `uv run pytest` et `uv build`.

- `frontend-build` utilise Node.js 22, installe les dépendances avec `npm ci` et lance `npm run build` pour la vérification TypeScript et la compilation Vite.

Le job `build-container` attend ces deux jobs, puis construit les images backend et frontend avec Docker Buildx, sans publication.

### Déploiement continu (`.github/workflows/CD.yml`)

Le CD se déclenche sur les push pertinents vers `develop` ou manuellement. Ses conditions de branche limitent l’exécution à `develop`.

| Job | Exécuteur | Actions |
|----|----|----|
| `ci` | Workflow réutilisable `CI.yml` | Exécute tous les contrôles backend, frontend et Docker avant publication. |
| `build-and-push` | `ubuntu-latest` | Construit et publie les deux images sur GHCR pour `linux/amd64` et `linux/arm64`, avec les tags SHA complet et `develop`. Transmet `image_ref` et `frontend_image_ref` au job suivant. |
| `deploy-kubernetes` | `[self-hosted, macOS, ARM64]` | Exécute `server-multi-agents/deploy/scripts/deploy-minikube.sh` avec les références des deux images et les secrets, puis archive `reports/deployment-report.json` lorsqu’il existe. |

Étapes du workflow CD

Le script de déploiement :

1.  Vérifie Minikube, le démarre avec le driver Docker si nécessaire et sélectionne le contexte Kubernetes.

2.  Crée ou met à jour le namespace et les secrets GHCR et applicatifs.

3.  Rend les manifests avec `kubectl kustomize`, substitue les deux références d’images SHA dans le résultat, puis applique ce résultat avec `kubectl apply -f -`.

4.  Attend PostgreSQL et MinIO, vérifie l’existence de la base `mlops` et ajuste si nécessaire l’accès réseau PostgreSQL.

5.  Attend les rollouts de l’API (`600s`) et du frontend (`300s`), avec collecte de diagnostics en cas d’échec.

6.  Écrit le rapport JSON contenant les deux images et l’état du rollout ; ajoute l’état des ressources au résumé GitHub Actions.

Les tags SHA permettent d’identifier le commit utilisé par chaque image. Les manifests versionnés utilisent `:develop` comme valeur initiale ; le script remplace ces valeurs avant leur application. Le rapport est produit après les vérifications de dépendances et l’attente des rollouts ; un échec plus tôt dans le script peut empêcher sa création.

## Environnement de développement local

`docker-compose.dev.yml` déclare quatre services : PostgreSQL, MinIO, le backend Uvicorn et le frontend Vite. Les ports hôte par défaut sont `5432`, `9000/9001`, `8000` et `5173`. Le proxy Vite transmet `/api/*` au backend en retirant `/api`, avec `VITE_PROXY_TARGET=http://backend:8000` dans Compose. Le code frontend et backend est monté depuis le poste de développement.

`compose.yaml` fournit uniquement PostgreSQL et MinIO pour une exécution locale des applications hors conteneurs. Ces configurations de développement sont distinctes du déploiement Kubernetes représenté dans le diagramme.

# Concepts Transversaux

Ce chapitre documente les règles et concepts techniques appliqués à travers tous les modules du projet.

## Modèle de Données (Entité-Association)

L’état applicatif et la reprise des exécutions HITL reposent sur PostgreSQL :

<figure>
<img src="docs/arc42/img/8.1_er-diagram.png" alt="8.1 er diagram" />
</figure>

| Table | Description |
|----|----|
| `users` | Comptes utilisateurs (`id`, `username` unique, `password_hash` au format `scrypt`, `created_at`). |
| `datasets` | Métadonnées des fichiers CSV téléversés par chaque utilisateur (`id` UUID, `user_id`, `filename`, `dataset_ref` `s3://…​` ou local, `size_bytes`). |
| `pipeline_runs` | Conversations / exécutions de pipelines (`run_id` UUID, `user_id`, `dataset_id`, `title`, `objective`, `status`, `target`, `task_type`, références QA et Release, `error`, horodatages). |
| `run_approvals` | Journal d’audit immuable de chaque décision humaine (`stage`, `tool`, `decision`, `payload_json`, `created_at`) rattaché en cascade à `pipeline_runs`. |
| `checkpoints` (+ `checkpoint_blobs`, `checkpoint_writes`) | Tables gérées automatiquement par `langgraph-checkpoint-postgres` (`PostgresSaver`) stockant l’état sérialisé du graphe par `thread_id = run_id`. |

Tables relationnelles (`app/db/models.py` et `PostgresSaver`)

## Persistance Hybride (PostgreSQL + MinIO / Disque Local)

- **Base de données** : `app/db/session.py` normalise les URLs `postgresql://` en `postgresql+psycopg://` (pilote `psycopg` v3). En l’absence de `DATABASE_URL` PostgreSQL (tests locaux), SQLAlchemy bascule sur SQLite et `checkpoints.py` sur `InMemorySaver`.

- **Stockage fichiers** : les outils ML écrivent leurs fichiers intermédiaires et finaux dans `output/<run_id>/`. Lorsque `STORAGE_BACKEND=minio`, `StorageService` synchronise automatiquement le répertoire vers `s3://mlops-artifacts/runs/<run_id>/` et retélécharge à la demande les fichiers absents localement lors d’un téléchargement d’artefact.

## Sécurité et Isolation

- **Hachage des mots de passe** : `AuthService` utilise `hashlib.scrypt` avec un sel aléatoire de 16 octets et une comparaison à temps constant (`hmac.compare_digest`).

- **Authentification sans état (Stateless)** : jetons JWT signés en HS256 (`JWT_SECRET_KEY`, expiration par défaut 24 h) vérifiés sur chaque route protégée par `get_current_user`.

- **Confinement des chemins de fichiers** :

  - `run_output_dir(run_id)` rejette tout `run_id` contenant des caractères hors `[A-Za-z0-9_-]`.

  - `require_run_file(reference, run_id)` (`app/agents/training/artifacts.py`) vérifie que tout artefact lu appartient bien au dossier résolu du run courant (prévention du **path traversal**).

  - `DatasetService` limite les chemins locaux au dossier `inputs/` et vérifie la propriété `user_id` avant lecture ou suppression.

- **Confidentialité vis-à-vis du LLM** : aucune ligne brute du CSV n’est jamais transmise à l’API Groq ; seuls le schéma (noms et types de colonnes) et des statistiques agrégées circulent dans les messages des agents.

## Interface Utilisateur et Expérience HITL

- **Conversation = Pipeline** : la barre latérale liste les pipelines de l’utilisateur connecté, chacun affichant son statut en temps réel et son rail de 4 étapes (`Data → Training → QA → Release`).

- **Messages naturels** : `hitl_service.py` traduit chaque pause ou fin d’exécution en un texte clair (`assistant_message`) sans exposer de JSON technique par défaut.

- **Éditeur visuel + JSON** : lors d’une pause Data ou Training, l’utilisateur peut modifier les règles d’imputation (`mean`/`max`/`min`), d’encodage (`one_hot`/`ordinal`) ou les modèles et hyperparamètres via des menus déroulants synchronisés avec les énumérations backend, tout en conservant une vue JSON optionnelle.

- **Thème clair / sombre** : géré via `<meta name="color-scheme">` et la fonction CSS native `light-dark()` sans dépendre de classes JavaScript, avec script anti-FOUC au chargement.

## Stratégie de Tests

La suite `server-multi-agents/tests/` (18 tests `pytest`) s’exécute intégralement hors-ligne en moins d’une seconde :

- `conftest.py` isole automatiquement `STORAGE_BACKEND=local` pour éviter tout appel réseau vers MinIO.

- `test_hitl_pipeline.py` simule le LLM avec `RoutingFakeLLM` et teste le cycle complet : démarrage, pause Data, édition du plan Training, rejet d’édition sur Release (`422`), approbation Release, téléchargement de `pipeline.joblib` et prédiction directe sur des données brutes comportant une valeur manquante et une catégorie texte.

- `test_release_package.py` vérifie l’assemblage `ColumnTransformer + modèle`, le rejet des incohérences QA et le blocage avant `QA_PASSED`.

- `test_api.py` et `test_storage_and_checkpoints.py` valident l’authentification, l’isolation multi-utilisateurs, le client S3 mocké et la sélection `PostgresSaver` / `InMemorySaver`.

# Décisions d’Architecture

Cette section consigne les choix d’architecture structurants, les alternatives étudiées et les compromis retenus.

## ADR-01 : Artefact Release unique `sklearn.pipeline.Pipeline` (`pipeline.joblib`)

<div class="formalpara">

<div class="title">

Problème

</div>

Dans la première implémentation, le nettoyage appliquait des boucles manuelles `pandas` et exportait plusieurs fichiers séparés (`encoders.joblib`, `imputation_values.json`, `model.joblib`). En production, le consommateur devait réimplémenter la même logique de prétraitement avant d’appeler `.predict()`.

</div>

<div>

<div class="title">

Alternatives considérées

</div>

- Conserver des artefacts séparés et livrer un module Python personnalisé d’inférence.

- Utiliser un `ColumnTransformer` standard de `scikit-learn` ajusté pendant l’étape Data (`preprocessor.joblib`) puis l’assembler en Release dans un unique `Pipeline([("preprocess", preprocessor), ("model", model)])`.

</div>

<div class="formalpara">

<div class="title">

Décision

</div>

Adoption du `Pipeline` pur `scikit-learn` (`release/v1.0.0/pipeline.joblib`). Le préprocesseur (`SimpleImputer` + `OneHotEncoder`/`OrdinalEncoder` avec `remainder="passthrough"`) et le modèle sélectionné par QA sont combinés **sans ré-entraînement**. L’inférence se réduit à `joblib.load("pipeline.joblib").predict(raw_df)`.

</div>

## ADR-02 : Initialisation du `PostgresSaver` dans le `lifespan` FastAPI

<div class="formalpara">

<div class="title">

Problème

</div>

Lors d’une initialisation paresseuse du checkpointer LangGraph à l’intérieur d’une requête HTTP, `PostgresSaver.setup()` exécute `CREATE INDEX CONCURRENTLY`, ce qui provoquait un interblocage (**deadlock**) avec la transaction SQLAlchemy déjà ouverte par la requête.

</div>

<div class="formalpara">

<div class="title">

Décision

</div>

`get_checkpointer()` (protégé par un `threading.Lock`) est appelé au démarrage de l’application dans le gestionnaire `@asynccontextmanager lifespan` de `app/api/main.py`, et fermé proprement à l’arrêt via `close_checkpointer()`.

</div>

## ADR-03 : Pause HITL native (`HumanInTheLoopMiddleware` + `interrupt()`)

<div class="formalpara">

<div class="title">

Problème

</div>

Le pipeline doit s’arrêter sur des étapes critiques (nettoyage, entraînement, release) pour recueillir une décision humaine pouvant survenir plusieurs minutes ou heures plus tard, y compris après un redémarrage du pod API.

</div>

<div>

<div class="title">

Alternatives considérées

</div>

- Découper manuellement le graphe en 4 endpoints indépendants sans orchestration d’état.

- Utiliser les primitives natives LangChain/LangGraph (`HumanInTheLoopMiddleware` pour les outils appelés par le LLM, `interrupt()` pour la porte déterministe de Release) adossées à `PostgresSaver`.

</div>

<div class="formalpara">

<div class="title">

Décision

</div>

Utilisation des interruptions natives persistées par `PostgresSaver` (`thread_id = run_id`) exposées via un unique endpoint `POST /pipeline/runs/{run_id}/resume`. Cela garantit une reprise exacte de la conversation agentique, y compris le rejet avec feedback permettant au LLM de proposer un nouveau plan.

</div>

## ADR-04 : Architecture backend en couches (`repositories → services → api`)

<div class="formalpara">

<div class="title">

Problème

</div>

La concentration initiale de la logique SQL, HITL et des routes FastAPI dans `app/api/main.py` compliquait la maintenance et les tests unitaires.

</div>

<div class="formalpara">

<div class="title">

Décision

</div>

Séparation en quatre couches (`db`, `repositories`, `services`, `api`) avec un routeur dédié par domaine (`auth.py`, `datasets.py`, `runs.py`) et un module `hitl_service.py` dédié au formatage en langage naturel.

</div>

## ADR-05 : Image MinIO Chainguard et stockage hybride

<div class="formalpara">

<div class="title">

Problème

</div>

L’image Docker Hub historique `minio/minio:latest` a été retirée/restreinte, provoquant des erreurs `pull access denied`.

</div>

<div class="formalpara">

<div class="title">

Décision

</div>

Migration vers `cgr.dev/chainguard/minio:latest` dans `compose.yaml`, `docker-compose.dev.yml` et `server-multi-agents/deploy/k8s/minio.yaml` (avec `fsGroup: 65532` sur Kubernetes). `StorageService` conserve un mode `local` transparent pour les tests hors-ligne.

</div>

## ADR-06 : Proxy Vite `/api` pour le frontend React

<div class="formalpara">

<div class="title">

Problème

</div>

Hardcoder l’URL du backend (`http://localhost:8000`) dans le bundle frontend crée des écarts entre l’exécution locale, Docker Compose et Kubernetes.

</div>

<div class="formalpara">

<div class="title">

Décision

</div>

Le client API (`front-multi-agents/src/lib/api.ts`) cible `/api` par défaut (surchargeable via `VITE_API_URL`), et `vite.config.ts` proxifie `/api/*` vers `VITE_PROXY_TARGET` (`http://backend:8000` dans Docker Compose Dev, `http://127.0.0.1:8000` en local).

</div>

# Étude Comparative : Pipeline Agentique vs Non Agentique

Cette section présente les résultats expérimentaux comparant notre **pipeline multi-agents LangGraph + Groq** (**approche agentique**) à un **pipeline scikit-learn déterministe classique** (**approche non agentique**) sur exactement les mêmes jeux de données, les mêmes découpages (`60 % / 20 % / 20 %`, `random_state = 42`) et les mêmes métriques officielles (`app/agents/agents_config.py`).

## Protocole Expérimental et Reproductibilité

L’intégralité du benchmark est reproductible depuis le dépôt via trois modules dédiés et commentés :

- `experiments/classic_pipeline.py` : implémentation de référence **non agentique** (imputation numérique par moyenne, encodage `OneHotEncoder`, liste fixe d’algorithmes, sélection sur validation, évaluation unique sur test et empaquetage `classic_pipeline.joblib`). Elle exige que la cible (`target`) et le type de tâche (`task_type`) soient fournis explicitement.

- `experiments/agentic_runner.py` : exécuteur de notre graphe réel LangGraph (`Data → Training → QA → Release`) instrumenté par un callback de télémétrie (`LLMTelemetryCallback`) qui mesure la durée par étape, le nombre d’appels LLM, les tokens consommés et les portes de validation humaine (`HITL`).

- `experiments/run_benchmark.py` : orchestre les **4 scénarios** et un test de **répétabilité (× 3)**, exporte les mesures brutes dans `experiments/results/benchmark_results.json` et `benchmark_summary.csv`, et génère les 3 figures ci-dessous.

| Scénario | Fichier CSV | Dimensions | Caractéristiques testées |
|----|----|----|----|
| **Régression mixte** | `scenario_regression_mixed.csv` | 180 × 6 | Features numériques + catégorielles, NaN numériques, NaN catégoriels et NaN dans la cible `price`. |
| **Classification binaire** | `scenario_classification_binary.csv` | 200 × 6 | Labels texte (`Yes`/`No`), valeurs manquantes, probabilités de classe. |
| **Cas limite (NaN élevés)** | `scenario_high_missing_edge.csv` | 160 × 5 | ~25 % de valeurs manquantes numériques + catégorie rare (`arctic_outpost`). |
| **Scénario ambigu** | `scenario_numeric_only_clean.csv` | 150 × 5 | Objectif contradictoire (**« Classify customer churn »** sur un dataset d’énergie sans colonne `churn`). |

Jeux de données et scénarios évalués

## Résultats Quantitatifs Mesurés

Les mesures ci-dessous ont été collectées en conditions réelles contre l’API Groq (`openai/gpt-oss-120b`, tier `on_demand`, plafond de 8 000 tokens/minute) avec approbation automatique des 3 portes HITL afin d’isoler le temps de calcul pur.

| Scénario | Approche | Statut / Algorithme | Score test | Durée | Appels LLM / Tokens |
|----|----|----|----|----|----|
| **Régression mixte** | Classique | `RELEASE_READY` — Linear Reg. | MAE = 12 235,81 (`R² = 0,979`) | **0,12 s** | 0 / 0 |
| **Régression mixte** | Multi-Agents | `RELEASE_READY` — Linear Reg. | MAE = 12 235,81 (`R² = 0,979`) | 59,15 s | 12 appels / 16 941 tok. |
| **Classification binaire** | Classique | `RELEASE_READY` — Logistic Reg. | Macro F1 = 0,719 (`Acc = 76,3 %`) | **0,08 s** | 0 / 0 |
| **Classification binaire** | Multi-Agents | `RELEASE_READY` — Logistic Reg. | Macro F1 = 0,719 (`Acc = 76,3 %`) | 85,37 s | 12 appels / 16 396 tok. |
| **Cas limite (~25 % NaN)** | Classique | `RELEASE_READY` — Linear Reg. | MAE = 6,23 (`R² = 0,823`) | **0,06 s** | 0 / 0 |
| **Cas limite (~25 % NaN)** | Multi-Agents | `RELEASE_READY` — Linear Reg. | MAE = 6,23 (`R² = 0,823`) | 77,53 s | 12 appels / 16 330 tok. |
| **Scénario ambigu** | Classique | `FAILED` **(config absente)** | — | 0,00 s | 0 / 0 |
| **Scénario ambigu** | Multi-Agents | **`NEEDS_INPUT`** **(clarification)** | Demande cible / CSV à l’humain | 12,89 s | 2 appels / 1 576 tok. |

Comparaison chiffrée — Pipeline Classique vs Pipeline Multi-Agents (mesures réelles)

## Visualisations Comparatives

<figure>
<img src="docs/arc42/img/13_benchmark_latency.png" alt="Comparaison des temps d’exécution Classique vs Multi-Agents" />
</figure>

<figure>
<img src="docs/arc42/img/14_benchmark_quality.png" alt="Comparaison de la qualité prédictive sur jeu de test indépendant" />
</figure>

<figure>
<img src="docs/arc42/img/15_benchmark_capabilities.png" alt="Profil comparatif multi-critères Classique vs Multi-Agents" />
</figure>

## Analyse Critique et Discussion

Les expériences mettent en évidence **cinq enseignements majeurs** :

1.  **Parité de qualité prédictive (`0 %` d’écart sur les runs complétés)** : Sur **Régression mixte** (`R² = 0,979`), **Classification binaire** (`F1 = 0,719`) et **Cas limite** (`R² = 0,823`), le pipeline multi-agents atteint **exactement les mêmes métriques de test** que la baseline classique — tout en découvrant automatiquement la cible, le type de tâche et le plan de nettoyage depuis une phrase en langage naturel. Cela confirme que l’architecture **outils déterministes + orchestration LLM** ne dégrade pas la rigueur statistique.

2.  **Surcoût de latence important (~500× à ~1 000×)** : La baseline classique s’exécute en **0,06 s à 0,12 s** (100 % CPU local), contre **59 s à 85 s** pour le pipeline multi-agents (12 appels LLM et ~16 400 tokens par run complet). L’étape **Release** pure ne prend que `0,03 s` ; **99 % de la latence provient des appels LLM et des temps d’attente imposés par le quota TPM Groq (8 000 tokens/min)**.

3.  **Sensibilité directe aux quotas et dépendances externes (fiabilité en rafale)** : Lors de l’enchaînement immédiat des 3 runs consécutifs du test de répétabilité, l’API Groq a renvoyé `HTTP 429 RateLimitError` (plafond 8 000 TPM dépassé), provoquant l’échec des runs agentiques en rafale tandis que le pipeline classique a réussi **3/3 runs de répétabilité** avec un écart-type strictement nul (`MAE = 12 235,8097` sur les 3 runs en `0,05 s`). C’est le compromis opérationnel clé de l’approche agentique : elle requiert un tier API dimensionné (ou un LLM local type vLLM/Ollama) et une gestion de backoff/retry.

4.  **Supériorité nette sur l’adaptabilité et la gestion d’ambiguïté** : Sur le **scénario ambigu** (objectif **churn** soumis avec un CSV d’énergie sans colonne `churn`), le pipeline classique échoue immédiatement (`FAILED`) faute de configuration codée en dur. L’Agent Data détecte l’incohérence en **2 appels LLM (1 576 tokens, 12,89 s)**, stoppe avant tout entraînement inutile et passe en statut `NEEDS_INPUT` pour demander à l’utilisateur de clarifier la cible ou joindre le bon fichier CSV.

5.  **Gouvernance, explicabilité et Human-in-the-Loop** : Contrairement au script classique qui déploie en boîte noire, le pipeline multi-agents impose **3 points de contrôle humains** (préparation, entraînement, mise en production), permet d’éditer les règles et hyperparamètres depuis l’IHM avant exécution, isole les outils par agent et explique chaque décision en langage naturel via `PipelineResponsePresenter`.

## Matrice de Décision : Quand choisir quelle approche ?

| Critère / Contexte | Privilégier le Pipeline Classique | Privilégier le Pipeline Multi-Agents |
|----|----|----|
| **Schéma fixe, ré-entraînement périodique (cron / batch haute fréquence)** | **Oui** — coût nul, latence \< 1 s, déterminisme 100 %, résilient hors-ligne. | Non — surcoût tokens et latence inutiles sur un schéma déjà figé. |
| **Nouveaux datasets hétérogènes soumis par des utilisateurs métier** | Non — exige de recoder la configuration et le prétraitement à chaque CSV. | **Oui** — détection automatique de la cible, adaptation du nettoyage et dialogue `NEEDS_INPUT`. |
| **Conformité, auditabilité et validation humaine obligatoire** | Limité — nécessite d’ajouter un workflow d’approbation externe. | **Oui** — 3 portes HITL natives persistées dans PostgreSQL + traçabilité des décisions. |
| **Architecture hybride recommandée en entreprise** | Utiliser le **pipeline multi-agents** pour l’exploration, la conception assistée et la validation initiale (avec génération de `pipeline.joblib`), puis servir et ré-entraîner ce artefact de façon **déterministe (classique)** en production haute fréquence. | Combinaison optimale entre flexibilité humaine et fiabilité industrielle. |

Recommandations d’usage en production

# Synthèse de l’API REST

L’API est exposée par FastAPI sur le port `8000` (documentation interactive OpenAPI disponible sur `/docs`). Toutes les routes hors `/health`, `/auth/register`, `/auth/login` et les routes publiques `/serve/*` requièrent un jeton JWT (`Authorization: Bearer <token>`). Les réponses de pipeline sont filtrées par `PipelineResponsePresenter` afin de ne jamais exposer de chemins internes ou d’identifiants techniques superflus.

| Méthode | Chemin | Rôle |
|----|----|----|
| `GET` | `/health` | Vérification de disponibilité du service (utilisée par les sondes Kubernetes). |
| `POST` | `/auth/register` | Création d’un compte utilisateur et émission d’un jeton JWT. |
| `POST` | `/auth/login` | Authentification et émission d’un jeton JWT. |
| `GET` | `/auth/me` | Profil de l’utilisateur authentifié (`username`, `created_at`). |
| `POST` | `/datasets/upload` | Téléversement d’un fichier CSV vers MinIO (limite 50 Mo). |
| `GET` | `/datasets` | Liste des jeux de données privés de l’utilisateur courant. |
| `DELETE` | `/datasets/{dataset_id}` | Suppression d’un jeu de données (base + MinIO). |
| `POST` | `/pipeline/runs` | Démarrage d’un pipeline multi-agents à partir d’un dataset et d’un objectif métier. |
| `GET` | `/pipeline/runs` | Historique des conversations et pipelines de l’utilisateur. |
| `GET` | `/pipeline/runs/{run_id}` | État détaillé d’une exécution (messages, approbation en attente, historique, artefacts). |
| `POST` | `/pipeline/runs/{run_id}/resume` | Soumission d’une décision HITL (`approve`, `edit` avec plan modifié, ou `reject` avec feedback). |
| `POST` | `/pipeline/runs/{run_id}/messages` | Réponse conversationnelle en statut `NEEDS_INPUT` (avec changement optionnel de CSV). |
| `GET` | `/pipeline/runs/{run_id}/artifacts/{name}` | Téléchargement authentifié des artefacts (`pipeline.joblib`, `metadata.json`, `qa_results.json`). |
| `DELETE` | `/pipeline/runs/{run_id}` | Suppression d’un run et de ses approbations. |
| `GET` | `/serve/{run_id}` | Métadonnées publiques et schéma d’entrée du modèle déployé (sans authentification). |
| `POST` | `/serve/{run_id}/predict` | Inférence en direct (enregistrement unique ou lot) sur le modèle `RELEASE_READY`. |

Endpoints principaux de la plateforme
