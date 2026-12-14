export interface User {
  id: number;
  username: string;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Dataset {
  id: string;
  filename: string;
  dataset_ref: string;
  size_bytes: number;
  created_at: string;
}

export interface ImputationRule {
  column: string;
  method: "mean" | "max" | "min";
}

export interface EncodingRule {
  column: string;
  method: "one_hot" | "ordinal";
  parameters: Record<string, unknown>;
}

export interface DataPreparationPlan {
  imputation: ImputationRule[];
  encoding: EncodingRule[];
}

export interface SelectedModelConfig {
  model_id: string;
  algorithm: string;
  hyperparameters: Record<string, unknown>;
}

export interface TrainingPlan {
  selectedModels: SelectedModelConfig[];
}

export interface ReleaseProposedPlan {
  selected_model_id?: string;
  selection_metric?: string;
  selection_score?: number;
  test_metrics?: Record<string, number | null>;
}

export interface AnalysisSummary {
  row_count?: number;
  missing_counts?: Record<string, number>;
  numeric_statistics?: Record<
    string,
    { mean?: number | null; min?: number | null; max?: number | null }
  >;
  [key: string]: unknown;
}

export interface PendingApproval {
  stage: "data" | "training" | "release" | string;
  tool: string;
  target: string | null;
  task_type: "regression" | "classification" | string | null;
  proposed_plan: Record<string, unknown>;
  analysis_summary: AnalysisSummary | null;
  allowed_decisions: Array<"approve" | "edit" | "reject">;
}

export interface ApprovalHistoryItem {
  id: number;
  stage: string;
  tool: string;
  decision: string;
  created_at: string;
}

export interface ArtifactDownload {
  name: string;
  label: string;
  download_url: string;
}

export interface PipelineRunSummary {
  run_id: string;
  title: string;
  dataset_ref: string;
  objective: string;
  status: string;
  target: string | null;
  task_type: string | null;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface PipelineRunResponse {
  run_id: string;
  title: string | null;
  dataset_ref: string | null;
  objective: string | null;
  status: string;
  assistant_message: string | null;
  messages?: ChatMessage[];
  target: string | null;
  task_type: string | null;
  pending_approval: PendingApproval | null;
  approvals: ApprovalHistoryItem[];
  artifacts: ArtifactDownload[];
  qa_results_ref: string | null;
  release_status: string | null;
  release_package_ref: string | null;
  release_metadata_ref: string | null;
  error: string | null;
  created_at: string | null;
  updated_at: string | null;
}

export interface ApprovalRequestPayload {
  decision: "approve" | "edit" | "reject";
  plan?: Record<string, unknown>;
  feedback?: string;
}
