# Functional Requirements

> Interim implementation (2026-12-08): the Training Agent now selects the
> best eligible model using its configured primary validation metric and saves
> that model with selection metadata. The save tool verifies the choice in
> Python. The QA Agent and final test evaluation remain unimplemented; the
> untouched test reference is retained for that later stage. The V1 sections
> below still describe the intended QA-owned selection and Release workflow.

## 1. Overview

Requirements are grouped by agent scope. Initial requirements are recorded for the Data, Training, QA, and Release Agent scopes. Open decisions are listed per scope.

| Scope | Definition status |
|---|---|
| Data Agent | Split ownership and complete preparation specified; detailed policies remain open. |
| Training Agent | LLM candidate suggestions, Python validation, fixed V1 algorithms and metrics specified; detailed configuration remains open. |
| QA Agent | Validation-based selection and final test evaluation specified; detailed policies remain open. |
| Release Agent | Model packaging, versioning, verification, and result reporting specified; open decisions remain. |

## 2. Requirements Catalogue

| ID | Scope | Title | Priority | Acceptance criteria |
|---|---|---|---|---|
| FR-001 | Data Agent | Analyze the dataset | Required | AC-001 |
| FR-002 | Data Agent | Recommend an imputation strategy | Required | AC-002 |
| FR-003 | Data Agent | Fill missing values using tools | Required | AC-003, AC-004 |
| FR-004 | Data Agent | Export the prepared dataset as CSV | Required | AC-005 |
| FR-005 | Data Agent | Recommend columns and encoding methods | Required | AC-006 |
| FR-006 | Data Agent | Apply encoding using tools | Required | AC-007 |
| FR-007 | Training Agent | Train supervised candidate models | Required | AC-008 |
| FR-008 | Training Agent | Evaluate candidates and report metrics | Required | AC-009 |
| FR-009 | QA Agent | Compare candidates and return the best model | Required | AC-010 |
| FR-016 | QA Agent | Evaluate the selected model on test | Required | AC-017 |
| FR-010 | Release Agent | Save the selected trained model | Required | AC-011 |
| FR-011 | Release Agent | Preserve fitted preprocessing | Required | AC-012 |
| FR-012 | Release Agent | Create a versioned model package | Required | AC-013 |
| FR-013 | Release Agent | Verify loading and prediction | Required | AC-014 |
| FR-014 | Release Agent | Return release references and status | Required | AC-015 |
| FR-015 | Data Agent | Split data before learned preparation | Required | AC-016 |
| FR-017 | Data Agent | Infer the supervised task from the user prompt | Required | AC-018 |
| FR-018 | Training Agent | Suggest a supervised training plan | Required | AC-019 |
| FR-019 | Training Agent | Validate the suggested training plan | Required | AC-020 |

## 3. Requirements by Scope

### 3.1 Scope: Data Agent

**Purpose:** Interpret the user prompt to identify the supervised task and target, create train/validation/test partitions before learned preparation, obtain preprocessing recommendations from train analysis, and export fully prepared partitions.

**Scope boundary:** The Data Agent owns splitting and all imputation and encoding. Training receives ready-to-use train and validation data; QA receives ready-to-use test data. Downstream agents do not split again or refit preprocessing.

#### FR-001 — Analyze the dataset

| Field | Requirement detail |
|---|---|
| Scope | Data Agent. |
| Description | The system must analyze the input dataset before filling missing values. |
| Trigger | A raw dataset reference and a natural-language prediction objective are provided to the Data Agent. |
| Preconditions | The dataset is available and readable. Supported input formats remain to be defined. |
| Inputs | Raw dataset and the user prompt describing the intended prediction. |
| Expected behavior | Read the dataset structure and available column names/types without changing data. Use FR-017 to determine the task and resolve the target before splitting. After FR-015, calculate preprocessing statistics and category summaries from train only. |
| Outputs | Dataset schema for task interpretation and, after splitting, a train-only preparation analysis summary. |
| Error behavior | Report an analysis failure if the input cannot be processed. The error contract remains to be defined. |
| Priority | Required. |
| Acceptance criteria | AC-001. |

#### FR-002 — Recommend an imputation strategy

| Field | Requirement detail |
|---|---|
| Scope | Data Agent. |
| Description | The system must use an LLM to recommend an imputation strategy for each numeric column that requires missing-value treatment. |
| Preconditions | The Data Agent has created partitions and a train-only analysis summary is available. |
| Inputs | Train-only analysis summary and supported strategies. |
| Expected behavior | Recommend either `mean` or `max` for each affected numeric column. Python code must validate that the column exists and the strategy is supported before execution. |
| Outputs | A recommendation identifying each affected column and its selected strategy. |
| Business rules | The LLM selects the strategy; Python tools calculate the replacement value. No imputation action is needed for a column without missing values. |
| Error behavior | An invalid recommendation must not be executed. Retry limits and final failure behavior remain to be defined. |
| Priority | Required. |
| Dependencies | FR-001. |
| Acceptance criteria | AC-002. |

#### FR-003 — Fill missing values using tools

| Field | Requirement detail |
|---|---|
| Scope | Data Agent. |
| Description | The system must use Python tools to apply a validated imputation recommendation. |
| Preconditions | A valid recommendation exists and the required statistics can be calculated. |
| Inputs | Train, validation, and test partitions and a validated recommendation based on train analysis. |
| Expected behavior | Calculate the selected mean or maximum from observed train values only, then fill missing numeric values in all three partitions with the same fitted value. |
| Outputs | Prepared partitions and fitted imputation values or transformations retained for Release. |
| Business rules | The Data Agent performs all imputation. Preserve existing non-missing values, row order, and row count within each partition. Never recalculate replacement statistics from validation or test. |
| Error behavior | A transformation that cannot be calculated or applied must be reported as unsuccessful. Policies for non-numeric and entirely missing columns remain to be defined. |
| Priority | Required. |
| Dependencies | FR-002 and FR-015. |
| Acceptance criteria | AC-003, AC-004. |

#### FR-004 — Export the prepared dataset as CSV

| Field | Requirement detail |
|---|---|
| Scope | Data Agent. |
| Description | The system saves fully prepared train, validation, and test partitions as CSV files under the project-relative `output/<run_id>/` folder. |
| Preconditions | Required preparation steps have completed successfully. |
| Inputs | Prepared train, validation, and test partitions, target identification, feature schema, and fitted preprocessing references. |
| Expected behavior | Export all three partitions. Provide train and validation file references with target and feature schema to Training; provide the prepared test reference to QA. Preserve fitted transformations for Release. |
| Outputs | Ready-to-use partition CSV files, their locations and roles, feature/target metadata, and fitted preprocessing references. |
| Business rules | A run uses one validated `run_id` for every artifact. The split reserves `output/<run_id>/` and rejects an existing directory so another execution cannot overwrite that run. CSV options beyond the current implementation remain to be defined. |
| Error behavior | A failed write must be reported as unsuccessful; the agent must not claim a successful export if the file was not written. |
| Priority | Required. |
| Dependencies | FR-001, FR-015, FR-003 when imputation is required, and FR-006 when encoding is required. Export follows all required preparation. |
| Acceptance criteria | AC-005. |

#### FR-005 — Recommend columns and encoding methods

| Field | Requirement detail |
|---|---|
| Scope | Data Agent. |
| Description | The system must use an LLM to suggest which feature columns need encoding and which encoding method to apply to each selected column. |
| Preconditions | The Data Agent has split the data and produced train-only column and category summaries. |
| Inputs | Train-only analysis summary, feature/target identification, and the list of supported encoding methods. |
| Expected behavior | Produce a per-column encoding recommendation. Each recommendation must identify the column and encoding method. Python code must validate the column, method, and required parameters before execution. |
| Outputs | An encoding plan listing selected feature columns and their methods. |
| Business rules | The supported encoding methods remain to be agreed. Suggestions may not introduce unsupported methods. Target handling must be specified separately from feature encoding. |
| Error behavior | Unknown columns, unsupported methods, and invalid parameters must not be executed. Correction and failure policies remain to be defined. |
| Priority | Required. |
| Dependencies | FR-001 and FR-015. |
| Acceptance criteria | AC-006. |

#### FR-006 — Apply encoding using tools

| Field | Requirement detail |
|---|---|
| Scope | Data Agent. |
| Description | The system must use Python tools to apply the validated encoding plan before exporting the prepared dataset. |
| Preconditions | A valid encoding plan is available and any required missing-value treatment has completed. |
| Inputs | Train, validation, and test partitions and a validated encoding plan based on train. |
| Expected behavior | Fit supported encoders on train, apply those exact fitted encoders to train, validation, and test, and retain mappings for Release. |
| Outputs | An encoded dataset and the fitted encoding information needed for consistent reuse. Its storage format remains to be defined. |
| Business rules | Preserve row count and row order. When preparing data for training, learn encoding mappings only from train and apply the same mappings to validation and test. The training and later inference data must use the same feature schema. Unseen-category behavior and output column naming remain to be defined. |
| Error behavior | Report unsupported or failed transformations as unsuccessful. Do not report a successful preparation if required encoding fails. |
| Priority | Required. |
| Dependencies | FR-005, FR-015, and FR-003 when imputation is required. |
| Acceptance criteria | AC-007. |

#### FR-017 — Infer the supervised task from the user prompt

| Field | Requirement detail |
|---|---|
| Scope | Data Agent. |
| Description | The system must use an LLM to infer classification or regression from a natural-language user objective rather than requiring the user to supply task_type. |
| Preconditions | A non-empty user prompt and readable dataset schema are available. |
| Inputs | User prompt, dataset column names, declared column types, and the allowed supervised task types. |
| Expected behavior | Interpret the requested prediction, return a structured task_type of classification or regression with a short reason, and map the requested prediction target to an existing dataset column when unambiguous. Python tools validate the result before splitting. |
| Outputs | Validated task_type, resolved target column, and an interpretation reason for downstream agents. |
| Business rules | A request to predict a continuous price is regression; predicting a class such as spam/not spam is classification. Do not choose solely from the storage type of the target: numeric values can be class labels. Task interpretation uses the prompt and schema only, not validation/test distributions. Unsupported or ambiguous objectives and targets must not be silently guessed. |
| Error behavior | Return an explicit unresolved or invalid task/target error and stop before splitting if the objective cannot be resolved reliably. The user can submit a revised prompt; this does not introduce an intermediate human approval step. |
| Priority | Required. |
| Dependencies | Initial schema reading in FR-001. |
| Acceptance criteria | AC-018. |

#### FR-015 — Split data before learned preparation

| Field | Requirement detail |
|---|---|
| Scope | Data Agent. |
| Description | The Data Agent must separate the raw dataset into train, validation, and test before fitting or applying imputation and encoding. |
| Preconditions | Raw structure is valid, FR-017 has produced a validated task and target, and split settings are available. |
| Inputs | Raw dataset, LLM-inferred and code-validated task_type and target, split ratios, and reproducibility settings. |
| Expected behavior | Create separate partitions, preserve their membership throughout preparation, and record split settings and identifiers. Use train alone for learned preparation and LLM preparation decisions. |
| Outputs | Raw partitions followed by their prepared equivalents and split metadata. |
| Business rules | Partition row memberships must be disjoint. Train fits preprocessing; validation supports candidate comparison; test supports the final selected-model evaluation. Ratios, split seed, and stratification, group, or time rules remain to be defined. |
| Error behavior | Stop preparation if a valid split cannot be created. Do not continue by learning transformations on the full dataset. |
| Priority | Required. |
| Dependencies | Initial raw schema reading in FR-001 and task interpretation in FR-017. |
| Acceptance criteria | AC-016. |

### 3.2 Scope: Training Agent

**Purpose:** Receive ready-to-use train and validation datasets, train supervised candidates on train, calculate their validation metrics, and pass models and results to QA.

**Scope boundary:** Training does not split data, fit preprocessing, or use test data. It trains supervised classification or regression candidates and reports validation metrics. QA owns selection and final test evaluation.

#### V1 Algorithm and Metric Constraints

| Task | Allowed V1 algorithms | Validation metrics |
|---|---|---|
| Classification | Logistic Regression; Decision Tree Classifier; Random Forest Classifier | Accuracy, precision, recall, F1. |
| Regression | Linear Regression; Decision Tree Regressor; Random Forest Regressor | MAE, RMSE, R². |

The LLM proposes multiple candidates from the allowlist for the validated task; the system does not automatically run every listed algorithm. Python validates the plan and executes training and metric calculation. The candidate count, allowed parameter names/ranges, budgets, and classification averaging/positive-label rules remain to be configured. QA's primary selection metric remains a separate decision.

#### FR-018 — Suggest a supervised training plan

| Field | Requirement detail |
|---|---|
| Scope | Training Agent. |
| Description | The system must use an LLM to suggest multiple task-compatible candidates from the V1 algorithm allowlist. |
| Preconditions | Data Agent has provided a validated task, target, prepared features, and ready train/validation references. |
| Inputs | Validated task_type, target, feature schema, train-only summary, allowed algorithms, and configured parameter constraints. |
| Expected behavior | Propose a structured list of candidate algorithms, their requested parameters or configured defaults, and a short selection reason. For classification, choose only Logistic Regression, Decision Tree Classifier, or Random Forest Classifier. For regression, choose only Linear Regression, Decision Tree Regressor, or Random Forest Regressor. |
| Outputs | Suggested training plan for code validation under FR-019. |
| Business rules | Reuse the task resolved by Data Agent. Do not infer a new task or use test data. Initial algorithm suggestions use train information rather than validation scores. The LLM suggests candidates; it does not train models, calculate scores, or choose a winner. |
| Error behavior | Missing or malformed suggestions must not be executed. Correction/retry limits remain to be defined. |
| Priority | Required. |
| Dependencies | FR-004 and FR-017. |
| Acceptance criteria | AC-019. |

#### FR-019 — Validate the suggested training plan

| Field | Requirement detail |
|---|---|
| Scope | Training Agent. |
| Description | The system must validate every suggested candidate and its parameters before training. |
| Preconditions | A suggested plan and an algorithm/parameter configuration are available. |
| Inputs | Suggested candidates, validated task_type, V1 allowlist, and parameter schemas/ranges. |
| Expected behavior | Check required plan fields, allowed algorithm identity, compatibility with the task, and permitted parameter names, types, and configured ranges. Pass only a valid plan to training. |
| Outputs | Validated training plan or explicit validation errors. |
| Business rules | Reject cross-task algorithms, unsupported algorithms, and invalid parameters. The validated plan must contain multiple candidates for comparison. Exact candidate limits and parameter ranges remain to be defined. |
| Error behavior | Do not execute an invalid plan. Correction budgets and final failure status names remain to be defined. No human approval step is required. |
| Priority | Required. |
| Dependencies | FR-018. |
| Acceptance criteria | AC-020. |

#### FR-007 — Train supervised candidate models

| Field | Requirement detail |
|---|---|
| Scope | Training Agent. |
| Description | The system must train multiple supported supervised algorithms appropriate to the specified classification or regression task. |
| Preconditions | Ready train/validation data, Data Agent task and target, matching feature schema, and a code-validated candidate plan are available. |
| Inputs | Prepared train features and labels, target, task type, feature schema, split metadata, and candidate configuration. |
| Expected behavior | Use Python tools to train every candidate in the validated plan on prepared train only, using the permitted V1 algorithms and recorded parameter values. |
| Outputs | Trained candidate objects or references with algorithm identity, actual parameters, and execution status for evaluation and QA handoff. |
| Business rules | Preserve Data Agent partitions unchanged. Do not split again, refit transformations, infer another task, or access test. Supported algorithms are fixed by the V1 table. Parameter ranges, candidate count, and resource budgets remain to be defined. |
| Error behavior | Record candidate failures. The policy for continuing after individual failures remains to be defined. If no model trains successfully, report failure without returning a best model. |
| Priority | Required. |
| Dependencies | FR-004, FR-015, and FR-019. |
| Acceptance criteria | AC-008. |

#### FR-008 — Evaluate candidates and report metrics

| Field | Requirement detail |
|---|---|
| Scope | Training Agent. |
| Description | The system must calculate task-appropriate evaluation metrics for each successfully trained candidate and pass the results to the QA Agent. |
| Preconditions | Trained candidates and the prepared validation partition from Data Agent are available. |
| Inputs | Trained models, prepared validation features and labels, validation split identifier, and agreed metric definitions. |
| Expected behavior | For each successful candidate, predict on the same prepared validation data. Python calculates accuracy, precision, recall, and F1 for classification; MAE, RMSE, and R² for regression. Report identifiers, algorithm, actual parameters, model references, named metric values, validation split identifier, metric conventions, and status. |
| Outputs | Candidate models and validation metrics for QA. Training does not select a winner or calculate final test scores. |
| Business rules | Calculate only task-appropriate metrics, using the same metric conventions across comparable candidates. Precision/recall/F1 averaging and positive-label conventions must be configured and recorded. Undefined metrics must be marked explicitly. Do not access test, refit preparation, or select a winner. QA later maximizes classification scores/R² or minimizes MAE/RMSE according to its agreed primary metric. |
| Error behavior | Record failed or undefined evaluations explicitly without inventing scores. If no candidate has usable results, report failure to the pipeline. |
| Priority | Required. |
| Dependencies | FR-007. |
| Acceptance criteria | AC-009. |

### 3.3 Scope: QA Agent

**Purpose:** Compare candidate validation metrics, select the best eligible model, then evaluate that fixed model once on the prepared test partition and return distinct validation and test results.

**Scope boundary:** QA owns selection using validation scores and final evaluation of the selected model on test. It does not retrain candidates, refit transformations, or use test scores to select or tune models. Additional quality gates remain to be defined.

#### FR-009 — Compare candidates and return the best model

| Field | Requirement detail |
|---|---|
| Scope | QA Agent. |
| Description | The system must compare candidate evaluation results and return the best eligible trained model with its selection score. |
| Preconditions | The Training Agent has produced candidates and evaluation results, and a primary selection metric has been defined for the task. |
| Inputs | Candidate model references, metric results, evaluation protocol information, task type, primary metric, and its optimization direction. |
| Expected behavior | Check that results are valid and comparable, exclude failed or ineligible candidates, rank eligible candidates by the agreed primary metric, and return the best candidate. Ranking must be calculated by code according to the defined metric direction. |
| Outputs | Selected model identifier and reference, task type, named validation selection score, optimization direction, and ranked validation comparison. This selection is fixed before FR-016. |
| Business rules | Maximize higher-is-better metrics and minimize lower-is-better metrics. Compare only results from the same agreed validation protocol. Do not use held-out test results to select the winner. The score must match the selected candidate's reported result and must include the metric name; it is not a universal percentage rating. Tie-breaking, quality thresholds, and model serialization remain to be defined. |
| Error behavior | Do not return a best model or invent a score when no eligible candidate exists. Missing metrics and incompatible evaluation results must be reported rather than silently ranked. |
| Priority | Required. |
| Dependencies | FR-008. |
| Acceptance criteria | AC-010. |

#### FR-016 — Evaluate the selected model on test

| Field | Requirement detail |
|---|---|
| Scope | QA Agent. |
| Description | QA must evaluate the model selected by validation comparison once on the ready-to-use test partition. |
| Preconditions | FR-009 has fixed the selected candidate and Data Agent has exported a prepared test partition with matching feature schema. |
| Inputs | Selected model, prepared test features and labels, test split identifier, and agreed task-appropriate metrics. |
| Expected behavior | Calculate final test predictions and metrics for the selected candidate only. Return the selected model, validation selection score, ranked validation comparison, and separately labeled final test results to Release. |
| Outputs | QA result containing the fixed candidate reference, validation selection results, final test metrics, and evaluation status. |
| Business rules | Do not evaluate all candidates on test to choose a winner. Do not retrain, refit preprocessing, tune, or change selection using test results. Keep validation scores distinct from final test scores. The Release prediction check is not another test-set evaluation. |
| Error behavior | Report test evaluation failure without inventing metrics or selecting another candidate based on test. A failed final evaluation must not be reported as a completed successful QA handoff. |
| Priority | Required. |
| Dependencies | FR-009 and FR-004. |
| Acceptance criteria | AC-017. |

### 3.4 Scope: Release Agent

**Purpose:** Prepare the QA-selected model for reuse by saving a versioned package containing the trained model, fitted preprocessing, and metadata; verify that it can be loaded and used for prediction.

**Scope boundary:** V1 covers artifact packaging and verification through deterministic Python tools. A prediction API, Docker image creation, and Kubernetes deployment are excluded from this release scope. No LLM decision is required for these operations.

#### FR-010 — Save the selected trained model

| Field | Requirement detail |
|---|---|
| Scope | Release Agent. |
| Description | The system must save the trained model selected by the QA Agent. |
| Preconditions | QA has selected a candidate and successfully completed its final test evaluation. |
| Inputs | Completed QA result with separate validation and test metrics and the selected trained model. |
| Expected behavior | Save the selected fitted model using an agreed serialization format without retraining it or selecting another candidate. |
| Outputs | A saved model artifact and its location. |
| Business rules | The saved model must correspond to the QA-selected candidate. Format, destination, and overwrite policy remain to be defined. |
| Error behavior | Report failure if the selected model is unavailable or cannot be saved. Do not substitute another candidate silently. |
| Priority | Required. |
| Dependencies | FR-009 and FR-016. |
| Acceptance criteria | AC-011. |

#### FR-011 — Preserve fitted preprocessing

| Field | Requirement detail |
|---|---|
| Scope | Release Agent. |
| Description | The system must save the preprocessing required to apply the selected model to new input data. |
| Preconditions | The fitted preprocessing associated with the selected model is available from data preparation. |
| Inputs | Fitted imputation values or transformations, encoders, and feature schema. |
| Expected behavior | Preserve the exact transformations and mappings used during training, including raw input columns, expected types, and transformed feature order. If target encoding is used, preserve its decoding information as well. |
| Outputs | Reusable preprocessing artifacts associated with the saved model. |
| Business rules | Do not refit preprocessing during release or prediction. A single serialized pipeline or separate artifacts may be used; the format remains to be defined. |
| Error behavior | Report failure when required preprocessing is missing or incompatible with the selected model. |
| Priority | Required. |
| Dependencies | FR-003 when imputation is used, FR-006 when encoding is used, and FR-009. |
| Acceptance criteria | AC-012. |

#### FR-012 — Create a versioned model package

| Field | Requirement detail |
|---|---|
| Scope | Release Agent. |
| Description | The system must group the saved model, fitted preprocessing, and metadata into an identifiable versioned package. |
| Preconditions | Model and required preprocessing artifacts have been saved successfully. |
| Inputs | Model and preprocessing artifacts, QA results, feature schema, and execution references. |
| Expected behavior | Create package metadata identifying its version, candidate, run, task type, expected schema, artifact locations, validation selection metrics, and final test metrics. Label each metric set with its evaluation role and split identifier. |
| Outputs | A versioned model package and its metadata. |
| Business rules | The package must keep the model and its matching preprocessing together. Include dependency version information needed to identify the loading environment. Version naming and directory layout remain to be defined. |
| Error behavior | Missing required artifacts or metadata must prevent a successful release status. |
| Priority | Required. |
| Dependencies | FR-010 and FR-011. |
| Acceptance criteria | AC-013. |

#### FR-013 — Verify loading and prediction

| Field | Requirement detail |
|---|---|
| Scope | Release Agent. |
| Description | The system must verify the saved package before declaring it ready for use. |
| Preconditions | A versioned package and a valid prediction-check input are available. |
| Inputs | Saved package, compatible raw input, and the corresponding pre-save prediction used as a reference. |
| Expected behavior | Reload the saved model and preprocessing, prepare the check input, and run prediction. Check output shape and type, and compare the result with the pre-save prediction using an agreed tolerance where relevant. |
| Outputs | Verification result and any failure details. |
| Business rules | This is an artifact loading and prediction check; it does not replace final model quality evaluation or change the QA selection. Check input sourcing and numeric tolerance remain to be defined. |
| Error behavior | Loading errors, missing transformations, incompatible input schemas, or incorrect predictions must prevent the package from being reported as ready. |
| Priority | Required. |
| Dependencies | FR-012. |
| Acceptance criteria | AC-014. |

#### FR-014 — Return release references and status

| Field | Requirement detail |
|---|---|
| Scope | Release Agent. |
| Description | The system must return the package references and release status after packaging and verification. |
| Preconditions | A release attempt has completed or failed. |
| Inputs | Package references, version, verification result, and any errors. |
| Expected behavior | Return a successful result only when the package has been saved and its verification passed. Include package version, model location, preprocessing location, metadata location, and verification status. On failure, return an unsuccessful status and the reason. |
| Outputs | Release result with artifact paths or references and readiness status. |
| Business rules | Packaging success does not mean an API or deployment exists. Exact status names and response format remain to be defined. |
| Error behavior | Do not claim a successful release if saving or verification failed. |
| Priority | Required. |
| Dependencies | FR-013. |
| Acceptance criteria | AC-015. |

## 4. Open Questions by Scope

### Data Agent

- Which input formats are supported, and how are the dataset reference and user prompt submitted?
- What structured error should report an ambiguous objective or target?
- How should missing values in text or categorical columns be handled?
- How should a column with no observed values be handled?
- Which values count as missing, including blank strings or custom markers?
- Must target columns be excluded from imputation?
- Which ratios, random seed, and stratification, group, or time rules should the Data Agent use for splitting?
- Is `/output` an absolute directory or a folder relative to the project?
- What filename, CSV options, and overwrite policy should be used?
- How many times may the LLM correct an invalid recommendation before the run fails?

- Which encoding methods should be supported, and how should ordinal categories be identified?
- How should unseen categories, encoded column names, and fitted encoder storage be handled?

### Training Agent

- What candidate-count limits and parameter names/ranges should constrain LLM suggestions?
- Which precision/recall/F1 averaging, positive-label, and undefined-metric policies should be used?
- What correction/retry budget applies to an invalid suggested plan?
- What training budget, parameter settings, and candidate-failure policy should apply?
- How should candidate models, fitted preprocessing, and metric results be stored and passed to QA?

### QA Agent

- Which primary metric and optimization direction determine the best model for each task?
- What tie-breaking rules and additional quality thresholds should apply?
- How should the selected model and comparison report be returned?
- Which final test metrics should QA report, and what should happen when final test evaluation fails?

### Release Agent

- Which serialization format and output directory should be used?
- How should versions, file names, and overwrite rules be defined?
- Should the model and preprocessing be saved together or as separate artifacts?
- Which input should be used for the prediction check, and what numeric tolerance is acceptable?
- What exact release result schema and status names should be returned?
