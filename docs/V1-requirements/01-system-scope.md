# System Scope

## 1. Context and Problem Statement

Machine Learning projects require a sequence of data preparation, model training, validation, and deployment steps. Performing these steps manually takes time and makes coordination, reproducibility, and result tracking difficult.

This project aims to automate and coordinate these steps through specialized agents while maintaining explicit quality rules and traceable decisions.

The system addresses the following problems:

| Problem | Intended response |
|---|---|
| Data preparation is repetitive and time-consuming. | Analyze data quality and propose a preparation plan adapted to the dataset. |
| Selecting models and training parameters requires multiple experiments. | Train and compare approved candidate models using a defined evaluation metric. |
| A good overall score can hide overfitting or weak performance on individual classes. | Check model results against explicit quality criteria before proceeding. |
| Model handoff can use the wrong model or omit required preprocessing. | Package the selected model with its fitted transformations and verify loading and prediction. |
| Experiment results are difficult to reproduce or explain without a complete execution history. | Record dataset versions, decisions, parameters, metrics, and reports for each run. |

## 2. Objectives

- Reduce repetitive manual work across the Machine Learning lifecycle.
- Coordinate specialized agents responsible for data preparation, training, quality assurance, and release.
- Adapt selected decisions to the dataset within explicit rules and authorized operations.
- Apply quality checks before advancing to subsequent stages.
- Preserve the information needed to trace decisions and reproduce experiments.

Measurable success criteria: To be defined.

## 3. Users and Actors

| Actor | Need | Interaction with the system |
|---|---|---|
| To be defined | To be defined | To be defined |

## 4. System Boundaries

### 4.1 Internal Responsibilities

At the overall project level, the system coordinates data preparation, model training, quality assurance, and release, and records the outputs and decisions of each execution.

The currently specified scopes cover the Data, Training, QA, and Release Agents. V1 ends with a saved, versioned, and verified model package.

### 4.2 External Services and Systems 

| External system | Role 
|---|---|---|---|
| LLM(Qroq, Mistral ..) | Decision which tool to use 

### 4.3 Entry and Exit Points (NO interation Humman in V1)

| Interface | Input or output | Description |
|---|---|---|
| To be defined | To be defined | To be defined |

## 5. Features Included in V1

### 5.1 Scope: Data Agent

The following capabilities have been specified:

- Receive a raw dataset and a user prompt describing the prediction objective.
- Use an LLM to infer classification or regression and resolve the target from the prompt and dataset schema, with code validation.
- Separate the data into train, validation, and test after task resolution and before learned preparation.
- Analyze train to identify missing values and guide preprocessing decisions.
- Use an LLM to recommend mean or maximum imputation for affected numeric columns.
- Use an LLM to suggest which feature columns need encoding and which supported method to apply.
- Fit imputation and encoding on train only, then apply those same fitted transformations to all partitions.
- Export ready-to-use train, validation, and test CSVs in `/output` and retain fitted transformations for Release.

Further Data Agent capabilities remain to be defined.

### 5.2 Scope: Training Agent

- Use an LLM to suggest multiple candidates from a fixed task-compatible V1 algorithm list.
- Validate candidate algorithms and parameters in Python, then train the valid plan on prepared train.
- Receive ready-to-use train and validation data without repeating split or preprocessing.
- Train on train and calculate task-appropriate metrics on the same validation partition for all candidates.
- Pass all candidate model references, calculated metrics, and evaluation statuses to the QA Agent.
- Leave ranking and best-model selection to the QA Agent.

| Task | Allowed V1 algorithms | Validation metrics |
|---|---|---|
| Classification | Logistic Regression; Decision Tree Classifier; Random Forest Classifier | Accuracy, precision, recall, F1. |
| Regression | Linear Regression; Decision Tree Regressor; Random Forest Regressor | MAE, RMSE, R². |

Parameter ranges, candidate-count limits, budgets, classification metric conventions, and QA's primary selection metric remain to be defined.

### 5.3 Scope: QA Agent

- Review candidate metrics and check that evaluation results are comparable.
- Rank eligible models using a defined primary metric and optimization direction.
- Select the best candidate from validation metrics, then evaluate that fixed model once on the prepared test partition.
- Return the selected model, ranked validation comparison, and separately labeled final test results.
- Report failure when no eligible candidate is available.

QA owns final test evaluation. Additional quality gates, thresholds, and the exact test metrics remain to be defined.

### 5.4 Scope: Release Agent

- Save the trained model selected by QA.
- Preserve its fitted imputation, encoders, and expected feature schema.
- Create a versioned package containing model, preprocessing, and metadata.
- Reload the saved artifacts and perform a prediction check.
- Return package references and readiness status, or failure details.

These operations use deterministic Python tools and do not require LLM decisions. Artifact formats, destination, version naming, and verification details remain to be defined.

Detailed requirements are organized under the same agent scopes in [Functional Requirements](02-functional-requirements.md).

## 6. Features Excluded from V1

- Unsupervised learning.
- Reinforcement learning.
- Prediction API implementation.
- Docker image creation and Kubernetes deployment.

Other exclusions remain to be defined.

## 7. Responsibility Assignment

The Data, Training, QA, and Release responsibilities below are included in the current specification; detailed open decisions remain listed per scope.

| Component or actor | Responsibilities | Boundaries |
|---|---|---|
| Data Agent | Infer the task from the user prompt and schema, validate the target, split raw data, prepare all partitions, and export ready CSVs and fitted transformation references. | Owns the split and all learned preparation; validation and test do not influence preprocessing. Detailed split and encoding policies remain open. |
| Training Agent | Suggest a V1 candidate plan through the LLM, validate it in Python, train on prepared train, calculate task-specific validation metrics, and pass results to QA. | Fixed V1 algorithms and metric sets. No repeated split/preparation, winner selection, or test access. Parameter bounds, budgets, and classification metric conventions remain open. |
| QA Agent | Compare validation scores, fix the winning model, evaluate only that model once on prepared test, and return distinct validation and test results. | No selection or tuning from test results; no training or preprocessing fit. Metrics, tie-breaking, and thresholds remain open. |
| Release Agent | Save the QA-selected model and its fitted preprocessing, create a versioned package, verify loading and prediction, and return references and readiness status. | Deterministic artifact preparation. Prediction APIs, Docker image creation, and Kubernetes deployment are outside V1 scope. |
| Pipeline orchestration | Coordinate stages and preserve execution references and status. | Detailed transitions and failure handling remain to be defined. |
| LLM | Infer the task/target, recommend preprocessing, and suggest task-compatible training candidates from allowed algorithms. | Code validates task, preparation actions, algorithms, and parameters. Training and score calculations run in Python. |
| Application code | Analyze data, validate and apply preprocessing, export CSV, train models, calculate metrics, and rank candidates. | Learn preprocessing only from train, reuse it on evaluation data, and apply the agreed metric selection rules. |
| Human user | no interation in this Version | Any approval or intervention requirements remain to be defined. |

## 8. Assumptions and Constraints

- The user describes the prediction objective; task_type is inferred by the LLM and validated by code before splitting. Ambiguous tasks or targets produce an explicit error rather than a guessed configuration.
- Initial task inference uses only the prompt and schema metadata; train-only analysis rules apply to preprocessing decisions and fitted transformations.
- Data Agent owns a single train/validation/test split created before learned transformations; Training and QA reuse its prepared partitions.
- Imputation statistics and encoding mappings must be learned only from train and reused on evaluation data.
- Training computes validation scores. QA selects using validation scores, then evaluates only the fixed selected model once on test.
- Release preserves separate validation selection scores and final test scores; its prediction check verifies saved artifacts rather than repeating test evaluation.

Split ownership belongs to Data Agent and final test evaluation belongs to QA. Split ratios, seed, and grouping/time policies remain to be defined.

## 9. Open Questions

| Question | Decision needed | Status |
|---|---|---|
| Who is the primary user? | A Data Scientist seeking to save time, a less experienced user, or another audience. | Open |
| Which stages are included in V1? | Data preparation, supervised training, QA selection, and verified model packaging are included. Deployment is excluded. | Defined |
| What does the user provide to start a run? | Dataset reference and a natural-language prediction prompt. The LLM infers task type; a target is resolved from the prompt and schema. Input transport remains to be defined. | Partially defined |
| What result should the user receive? | Prepared CSV in `/output` and a verified versioned package containing the QA-selected model, fitted preprocessing, metadata, and named scores. Formats, paths, and access remain to be defined. | Partially defined |
| How should non-numeric or entirely missing columns be handled? | Supported strategies or failure behavior. | Open |
| Who owns splitting and preprocessing handoff? | Data Agent splits and fully prepares all partitions before handing off ready datasets. Feature schema details and transformation storage remain to be defined. | Partially defined |
| Which encoding methods and supervised algorithms are supported? | V1 supervised algorithm lists are defined in Section 5.2. Encoding methods remain to be defined. | Partially defined |
| Which metrics determine the best model? | Reported validation metric sets are defined. QA primary metric, tie-breaking, and classification metric conventions remain open. | Partially defined |
| How should model releases be stored and verified? | Define serialization, package layout, version naming, output destination, check input, and prediction comparison tolerance. | Open |
