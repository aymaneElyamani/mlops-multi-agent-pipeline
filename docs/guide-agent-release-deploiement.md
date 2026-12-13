# Guide de l’Agent Release et du déploiement

Ce document présente ce qui est déjà implémenté, les tâches qui restent, et comment exécuter le backend pour un collaborateur.

## 1. État de l’implémentation

### Agent Release et API

- Le pipeline exécute Data → Training → QA → Release. Le Release Agent ne démarre que si le QA retourne `QA_PASSED`.
- L’Agent Release prépare le package du modèle sélectionné, copie les encodeurs et les valeurs d’imputation, recharge le modèle et vérifie que sa prédiction correspond au modèle source.
- Le package est enregistré sous `output/<run_id>/release/v1.0.0/`, avec un fichier `metadata.json`.
- L’API expose `POST /pipeline/runs` pour lancer le pipeline de façon synchrone et `GET /health` pour son contrôle de santé.
- Les datasets acceptés sont des fichiers CSV sous `server-multi-agents/inputs/`. L’API refuse les chemins absolus, les chemins hors de `inputs/`, les fichiers manquants et les formats autres que CSV.

Sources : [graphe du pipeline](../server-multi-agents/app/pipeline/graph.py), [Agent Release](../server-multi-agents/app/agents/release/agent.py), [outil de packaging](../server-multi-agents/app/agents/release/tools/package_model_tool.py), [API FastAPI](../server-multi-agents/app/api/main.py).

### Docker, Kubernetes et CI/CD

- Le [Dockerfile](../server-multi-agents/Dockerfile) construit une image Python 3.12 et exécute l’application avec un utilisateur non-root.
- Les datasets et les résultats ne sont pas inclus dans l’image. Kubernetes monte deux PVC `ReadWriteOnce` de 10 GiB : `pipeline-inputs` sur `/app/inputs` et `pipeline-output` sur `/app/output`.
- Le service Kubernetes est `ClusterIP`; il n’est pas accessible publiquement par défaut.
- Le workflow [CI](../.github/workflows/backend-ci.yml) exécute les tests Python et valide le build Docker sans publier l’image.
- Le workflow [CD](../.github/workflows/backend-cd.yml) est indépendant et apparaît séparément dans GitHub Actions. Sur `develop`, il rejoue les tests, publie l’image GHCR avec des tags SHA et `develop`, puis la déploie sur Minikube.
- Le CD utilise le runner Windows auto-hébergé ayant le contexte Minikube. Il se déclenche sur les changements pertinents de `develop` ou manuellement avec `workflow_dispatch`; il n’est pas déclenché par les pull requests. Aucun `K8S_DEPLOY_ENABLED` n’est requis.

Les manifests sont dans [deploy/k8s](../server-multi-agents/deploy/k8s/).

### Vérifications déjà faites

- `uv run pytest -q` : 6 tests réussis.
- `kubectl kustomize deploy\k8s` : génération des manifests réussie.
- Minikube a répondu avec un nœud `Ready` et une StorageClass `standard` par défaut.
- Le runner Windows auto-hébergé a été vu `Idle` dans GitHub.
- Le run GitHub Actions [49113789676](https://github.com/aymaneElyamani/mlops-multi-agent-pipeline/actions/runs/49113789676) a réussi les tests et la publication GHCR, mais son ancien job CD a été ignoré. Les workflows autonomes CI et CD ont depuis été séparés; il faut pousser leurs nouveaux fichiers pour valider cette configuration.

Le déploiement réel sur Kubernetes n’a pas encore été confirmé. L’état d’un run GitHub Actions et le résultat du build Docker local doivent être vérifiés avant de considérer la chaîne de livraison validée.

## 2. Démarrer le pipeline en local

### Prérequis

- Windows, Python 3.12 ou plus récent et `uv`.
- Une clé Groq active pour les étapes qui utilisent le LLM.
- Le code contenant l’API et l’Agent Release est sur la branche `develop`.

### Récupérer le code

Pour un nouveau clone :

```powershell
git clone --branch develop https://github.com/aymaneElyamani/mlops-multi-agent-pipeline.git
Set-Location mlops-multi-agent-pipeline\server-multi-agents
```

Pour un clone existant :

```powershell
git switch develop
git pull
Set-Location server-multi-agents
```

### Installer les dépendances

Depuis `server-multi-agents` :

```powershell
uv sync --locked --group dev
```

### Configurer la clé LLM

Créer un fichier local `server-multi-agents/.env` avec :

```dotenv
GROQ_API_KEY=ta_cle_groq
```

Remplacer la valeur d’exemple par la clé réelle. Ne pas committer `.env`, ne pas écrire la clé dans `exemple.env` et ne pas la partager dans un message. Si une vraie clé a déjà été exposée, la révoquer chez Groq et en créer une nouvelle.

### Lancer l’API

Depuis `server-multi-agents` :

```powershell
uv run uvicorn app.api.main:app --reload
```

Laisser ce terminal ouvert. L’API et la documentation Swagger seront disponibles à :

- <http://127.0.0.1:8000/docs>
- <http://127.0.0.1:8000/health>

La racine `http://127.0.0.1:8000/` n’est pas une route API définie. Utiliser `/docs` ou `/health`.

### Préparer un dataset et lancer une exécution

Placer un fichier CSV dans `server-multi-agents/inputs/`. Dans Swagger, ouvrir `POST /pipeline/runs`, choisir **Try it out**, puis envoyer un corps JSON tel que :

```json
{
  "dataset_ref": "inputs/houses.csv",
  "objective": "Predict the house price"
}
```

Le nom du fichier doit correspondre à un CSV présent dans `inputs/`. La réponse `201` contient le `run_id`, le statut et les références aux résultats. Si le QA réussit et que la release est créée, le statut final est `RELEASE_READY`. Sinon, consulter `error` et `status`.

Les fichiers du run et le package Release se trouvent sous `server-multi-agents/output/<run_id>/`.

### Tester

Dans un autre terminal, depuis `server-multi-agents` :

```powershell
uv run pytest -q
```

## 3. Déploiement Minikube

### Préconditions

Le workflow CD déploie Minikube depuis `develop`. Le workflow CI est indépendant; le CD rejoue les tests avant publication et déploiement. Les historiques `main` et `develop` ayant été identifiés comme sans ancêtre commun, ne pas tenter une fusion automatique sans coordination avec le responsable du dépôt.

Pour utiliser le workflow de déploiement :

1. Démarrer Docker Desktop et Minikube.
2. Vérifier `kubectl --context=minikube get nodes` et attendre le statut `Ready`.
3. Démarrer le runner Windows auto-hébergé sur le PC qui a accès au contexte Minikube et vérifier qu’il apparaît `Idle` ou `Online`.
4. Dans les secrets Actions du dépôt, configurer `GHCR_USERNAME`, `GHCR_READ_TOKEN` (permission `read:packages`) et `K8S_GROQ_API_KEY`.
5. Pour ce Minikube local, le runner utilise le kubeconfig de son compte Windows : ne pas créer `KUBECONFIG_B64`.
6. Vérifier que le workflow CD est déclenché par un push pertinent sur `develop`, ou le lancer manuellement depuis **Actions → CD → Run workflow**, en choisissant `develop`.

Le PC, Docker Desktop, Minikube et le runner doivent rester en marche pendant le déploiement. Garder le runner réservé à ce dépôt et ne pas exécuter de workflow non fiable dessus.

### Vérifier le déploiement et accéder à l’API

Après un déploiement réussi :

```powershell
kubectl --context=minikube -n mlops get pods,services,pvc
```

Le PVC d’entrée est vide au départ. Copier un CSV dedans après avoir récupéré le nom du pod :

```powershell
$pod = kubectl --context=minikube -n mlops get pods -l app=mlops-api -o jsonpath='{.items[0].metadata.name}'
kubectl --context=minikube cp .\server-multi-agents\inputs\houses.csv "mlops/${pod}:/app/inputs/houses.csv"
```

Dans un terminal dédié, ouvrir un port-forward :

```powershell
kubectl --context=minikube -n mlops port-forward svc/mlops-api 8000:80
```

Tant que le port-forward fonctionne, consulter <http://127.0.0.1:8000/docs> et envoyer `dataset_ref` égal à `inputs/houses.csv`.

Le Service est interne (`ClusterIP`). Pour publier l’API à l’extérieur du cluster, il faudra décider et configurer une solution Ingress, DNS et TLS.

## 4. Points à terminer

- Révoquer toute ancienne clé Groq exposée, en créer une nouvelle et actualiser `K8S_GROQ_API_KEY`.
- Vérifier séparément les entrées CI et CD dans GitHub Actions. Le CD doit passer ses tests, publier l’image GHCR, puis attendre le rollout Kubernetes.
- Décider avec l’équipe séparément comment intégrer les historiques de `develop` et `main`.
- Faire un premier déploiement Minikube et vérifier les PVC, les probes `/health` et la création d’un package Release.
- Alimenter le PVC `pipeline-inputs` avec les datasets nécessaires.
- Définir ultérieurement l’exposition externe de l’API si nécessaire (Ingress, DNS et TLS).