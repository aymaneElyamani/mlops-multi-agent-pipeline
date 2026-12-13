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
- Le workflow [Backend CI](../.github/workflows/backend-ci.yml) exécute les tests et construit l’image. Il publie une image taguée par SHA et `develop` depuis `develop`; sur `main`, il publie une image taguée par SHA et `latest`.
- Le workflow réutilisable [Backend CD](../.github/workflows/backend-cd.yml) déploie cette image sur Minikube. Il est appelé par le job CD de `backend-ci.yml` après la publication réussie de l’image.
- Le déploiement Minikube s’exécute depuis `develop`, si la variable de dépôt `K8S_DEPLOY_ENABLED` vaut exactement `true`, sur un runner Windows auto-hébergé ayant le contexte Minikube. Il ne s’exécute pas sur les pull requests.

Les manifests sont dans [deploy/k8s](../server-multi-agents/deploy/k8s/).

### Vérifications déjà faites

- `uv run pytest -q` : 6 tests réussis.
- `kubectl kustomize deploy\k8s` : génération des manifests réussie.
- Minikube a répondu avec un nœud `Ready` et une StorageClass `standard` par défaut.
- Le runner Windows auto-hébergé a été vu `Idle` dans GitHub.
- Le run GitHub Actions [49112521837](https://github.com/aymaneElyamani/mlops-multi-agent-pipeline/actions/runs/49112521837) sur `develop` a réussi pour `test` et `Build and publish container`, mais `Deploy to Kubernetes` a été `skipped`. Le workflow a été ajusté pour publier depuis `develop`; le job est appelé depuis un fichier CD réutilisable distinct. Dans ce run, la branche était déjà `develop`; le contrôle restant est la variable `K8S_DEPLOY_ENABLED`, qui doit valoir exactement `true`.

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

Le workflow déploie Minikube depuis `develop`. La publication de l’image de production `latest` reste réservée à `main`. Les historiques `main` et `develop` ayant été identifiés comme sans ancêtre commun, ne pas tenter une fusion automatique sans coordination avec le responsable du dépôt.

Pour utiliser le workflow de déploiement :

1. Démarrer Docker Desktop et Minikube.
2. Vérifier `kubectl --context=minikube get nodes` et attendre le statut `Ready`.
3. Démarrer le runner Windows auto-hébergé sur le PC qui a accès au contexte Minikube et vérifier qu’il apparaît `Idle` ou `Online`.
4. Dans les secrets Actions du dépôt, configurer `GHCR_USERNAME`, `GHCR_READ_TOKEN` (permission `read:packages`) et `K8S_GROQ_API_KEY`.
5. Pour ce Minikube local, le runner utilise le kubeconfig de son compte Windows : ne pas créer `KUBECONFIG_B64`.
6. Dans **Settings → Secrets and variables → Actions → Variables**, créer la variable de dépôt `K8S_DEPLOY_ENABLED` avec la valeur exacte `true`. Ce n’est pas un secret. Elle est obligatoire; sans elle, le job CD est ignoré même si les secrets sont configurés.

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
- Vérifier le résultat du workflow CI et du build d’image dans GitHub Actions.
- Vérifier la publication GHCR et le déploiement Minikube depuis `develop`; décider avec l’équipe séparément comment intégrer les historiques de `develop` et `main`.
- Faire un premier déploiement Minikube et vérifier les PVC, les probes `/health` et la création d’un package Release.
- Alimenter le PVC `pipeline-inputs` avec les datasets nécessaires.
- Définir ultérieurement l’exposition externe de l’API si nécessaire (Ingress, DNS et TLS).