// Formatting and label helpers for pipeline statuses, metrics, and files.

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function formatRelativeTime(iso: string | null | undefined): string {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  const diffSec = Math.round((Date.now() - date.getTime()) / 1000);
  if (diffSec < 45) return "just now";
  const diffMin = Math.round(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.round(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  const diffDay = Math.round(diffHr / 24);
  if (diffDay < 7) return `${diffDay}d ago`;
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export function formatTimestamp(iso: string | null | undefined): string {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleTimeString(undefined, {
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatShortDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  const now = new Date();
  const isToday =
    date.getFullYear() === now.getFullYear() &&
    date.getMonth() === now.getMonth() &&
    date.getDate() === now.getDate();
  const time = date.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
  if (isToday) return `Today, ${time}`;
  const day = date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
  return `${day}, ${time}`;
}

export function formatPipelineCode(runId: string): string {
  return `PL-${runId.slice(0, 4).toUpperCase()}`;
}

export function formatMetricValue(value: unknown): string {
  if (value === null || value === undefined) return "N/A";
  if (typeof value === "number") {
    if (!Number.isFinite(value)) return "N/A";
    if (Math.abs(value) >= 1000) {
      return value.toLocaleString(undefined, { maximumFractionDigits: 2 });
    }
    return value.toFixed(4).replace(/\.?0+$/, "");
  }
  return String(value);
}

export function formatMetricLabel(key: string): string {
  return key
    .replace(/_/g, " ")
    .replace(/\br2\b/i, "R²")
    .replace(/\bmae\b/i, "MAE")
    .replace(/\brmse\b/i, "RMSE")
    .replace(/\bf1\b/i, "F1")
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export function datasetDisplayName(datasetRef: string | null | undefined): string {
  if (!datasetRef) return "Unknown dataset";
  const parts = datasetRef.split("/");
  const last = parts[parts.length - 1] || datasetRef;
  // Strip UUID prefix added during upload (e.g., "<uuid>_houses.csv" -> "houses.csv").
  return last.replace(/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}_/i, "");
}

export const STATUS_META: Record<
  string,
  { label: string; tone: "neutral" | "accent" | "warning" | "success" | "danger" }
> = {
  STARTING: { label: "Running", tone: "accent" },
  NEEDS_INPUT: { label: "Needs Reply", tone: "warning" },
  WAITING_APPROVAL: { label: "Awaiting Review", tone: "warning" },
  DATA_READY: { label: "Data Ready", tone: "accent" },
  MODELS_TRAINED: { label: "Trained", tone: "accent" },
  MODELS_EVALUATED: { label: "Evaluated", tone: "accent" },
  QA_MODEL_SELECTED: { label: "Model Selected", tone: "accent" },
  QA_PASSED: { label: "QA Passed", tone: "accent" },
  RELEASE_READY: { label: "Release Ready", tone: "success" },
  FAILED: { label: "Failed", tone: "danger" },
  REJECTED: { label: "Rejected", tone: "danger" },
};

export function getStatusMeta(status: string) {
  return STATUS_META[status] ?? { label: status.replace(/_/g, " "), tone: "neutral" as const };
}

export const ALGORITHMS_BY_TASK: Record<string, Array<{ value: string; label: string }>> = {
  regression: [
    { value: "linear_regression", label: "Linear Regression" },
    { value: "decision_tree_regressor", label: "Decision Tree Regressor" },
    { value: "random_forest_regressor", label: "Random Forest Regressor" },
  ],
  classification: [
    { value: "logistic_regression", label: "Logistic Regression" },
    { value: "random_forest_classifier", label: "Random Forest Classifier" },
  ],
};

export const ALGORITHM_LABELS: Record<string, string> = {
  linear_regression: "Linear Regression",
  decision_tree_regressor: "Decision Tree Regressor",
  random_forest_regressor: "Random Forest Regressor",
  logistic_regression: "Logistic Regression",
  random_forest_classifier: "Random Forest Classifier",
};
