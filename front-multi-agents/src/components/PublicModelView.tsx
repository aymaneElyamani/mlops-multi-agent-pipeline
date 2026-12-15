import { useEffect, useMemo, useState, type FormEvent } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  Check,
  Code2,
  Copy,
  Link2,
  Loader2,
  Play,
  RotateCcw,
  Sparkles,
  Sun,
  Moon,
  PackageCheck,
} from "lucide-react";
import { api, ApiError } from "../lib/api";
import {
  ALGORITHM_LABELS,
  formatMetricLabel,
  formatMetricValue,
  formatShortDateTime,
} from "../lib/format";
import type { ResolvedTheme } from "../lib/theme";
import type {
  InputFeatureSchema,
  PredictionResponse,
  ServedModelInfo,
} from "../types/api";

interface PublicModelViewProps {
  runId: string;
  theme: ResolvedTheme;
  onToggleTheme: () => void;
  onOpenWorkspace: () => void;
}

function buildInitialValues(schema: InputFeatureSchema[]): Record<string, string> {
  const values: Record<string, string> = {};
  for (const field of schema) {
    values[field.name] =
      field.example !== null && field.example !== undefined ? String(field.example) : "";
  }
  return values;
}

function buildPayloadObject(
  schema: InputFeatureSchema[],
  values: Record<string, string>
): Record<string, unknown> {
  const payload: Record<string, unknown> = {};
  for (const field of schema) {
    const raw = (values[field.name] ?? "").trim();
    if (raw === "") {
      payload[field.name] = null;
    } else if (field.type === "numeric") {
      const parsed = Number(raw);
      payload[field.name] = Number.isNaN(parsed) ? raw : parsed;
    } else {
      payload[field.name] = raw;
    }
  }
  return payload;
}

export function PublicModelView({
  runId,
  theme,
  onToggleTheme,
  onOpenWorkspace,
}: PublicModelViewProps) {
  const [model, setModel] = useState<ServedModelInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [formValues, setFormValues] = useState<Record<string, string>>({});
  const [predicting, setPredicting] = useState(false);
  const [predictError, setPredictError] = useState<string | null>(null);
  const [result, setResult] = useState<PredictionResponse | null>(null);

  const [codeTab, setCodeTab] = useState<"curl" | "python" | "js">("curl");
  const [copiedLink, setCopiedLink] = useState(false);
  const [copiedCode, setCopiedCode] = useState(false);

  useEffect(() => {
    setLoading(true);
    setLoadError(null);
    api
      .getServedModel(runId)
      .then((info) => {
        setModel(info);
        setFormValues(buildInitialValues(info.input_schema));
        document.title = `${info.title} | ModelPilot Model`;
      })
      .catch((err) => {
        setLoadError(
          err instanceof ApiError
            ? err.message
            : "This deployed model link could not be loaded."
        );
      })
      .finally(() => setLoading(false));
  }, [runId]);

  const currentPayload = useMemo(() => {
    if (!model) return {};
    return buildPayloadObject(model.input_schema, formValues);
  }, [model, formValues]);

  const origin = typeof window !== "undefined" ? window.location.origin : "http://localhost:5173";
  const shareUrl = `${origin}/s/${runId}`;
  const livePredictUrl = `${origin}/api/serve/${runId}/predict`;

  const codeSnippet = useMemo(() => {
    const body = JSON.stringify({ inputs: currentPayload }, null, 2);
    if (codeTab === "curl") {
      return `curl -X POST "${livePredictUrl}" \\\n  -H "Content-Type: application/json" \\\n  -d '${JSON.stringify({ inputs: currentPayload })}'`;
    }
    if (codeTab === "python") {
      return `import requests\n\nresponse = requests.post(\n    "${livePredictUrl}",\n    json=${body.replace(/\bnull\b/g, "None")}\n)\nprint(response.json())`;
    }
    return `const res = await fetch("${livePredictUrl}", {\n  method: "POST",\n  headers: { "Content-Type": "application/json" },\n  body: JSON.stringify(${body})\n});\nconst data = await res.json();\nconsole.log(data);`;
  }, [codeTab, currentPayload, livePredictUrl]);

  async function handleCopyLink() {
    try {
      await navigator.clipboard.writeText(shareUrl);
      setCopiedLink(true);
      window.setTimeout(() => setCopiedLink(false), 1800);
    } catch {}
  }

  async function handleCopyCode() {
    try {
      await navigator.clipboard.writeText(codeSnippet);
      setCopiedCode(true);
      window.setTimeout(() => setCopiedCode(false), 1800);
    } catch {}
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!model) return;
    setPredicting(true);
    setPredictError(null);
    try {
      const response = await api.predictServedModel(model.run_id, currentPayload);
      setResult(response);
    } catch (err) {
      setPredictError(err instanceof ApiError ? err.message : "Prediction failed.");
    } finally {
      setPredicting(false);
    }
  }

  return (
    <div className="flex min-h-full flex-col bg-canvas text-ink">
      {/* Standalone top bar */}
      <header className="sticky top-0 z-20 border-b border-line bg-surface px-4 py-3 sm:px-6 lg:px-8">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={onOpenWorkspace}
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent font-display text-sm font-bold text-white"
              aria-label="Open ModelPilot Workspace"
            >
              M
            </button>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="truncate font-display text-sm font-bold text-ink sm:text-base">
                  {model ? model.title : "Model Playground"}
                </span>
                {model && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-success-soft px-2 py-0.5 text-[11px] font-semibold text-success">
                    <PackageCheck className="h-3 w-3" aria-hidden="true" />
                    v{model.version}
                  </span>
                )}
              </div>
              <div className="text-[11px] text-muted">
                ModelPilot · Live Model Endpoint
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => void handleCopyLink()}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-line bg-surface px-3 text-xs font-medium text-ink transition hover:bg-subtle"
            >
              {copiedLink ? (
                <>
                  <Check className="h-3.5 w-3.5 text-success" aria-hidden="true" />
                  <span className="text-success">Link copied</span>
                </>
              ) : (
                <>
                  <Link2 className="h-3.5 w-3.5 text-muted" aria-hidden="true" />
                  <span>Copy link</span>
                </>
              )}
            </button>

            <button
              type="button"
              onClick={onOpenWorkspace}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-line bg-surface px-3 text-xs font-medium text-ink-secondary transition hover:bg-subtle hover:text-ink"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="hidden sm:inline">Workspace</span>
            </button>

            <button
              type="button"
              onClick={onToggleTheme}
              aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
              className="flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-surface text-muted transition hover:bg-subtle hover:text-ink"
            >
              {theme === "dark" ? (
                <Sun className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Moon className="h-4 w-4" aria-hidden="true" />
              )}
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
        {loading ? (
          <div className="flex items-center justify-center gap-2 py-24 text-sm text-muted">
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            <span>Loading deployed model...</span>
          </div>
        ) : loadError || !model ? (
          <section
            role="alert"
            className="mx-auto max-w-lg rounded-2xl border border-danger/30 bg-surface p-6 text-center"
          >
            <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-xl border border-danger/30 text-danger">
              <AlertTriangle className="h-5 w-5" aria-hidden="true" />
            </div>
            <h1 className="mt-4 font-display text-lg font-bold text-ink">
              Model unavailable
            </h1>
            <p className="mt-1.5 text-sm text-muted">
              {loadError || "This model has not been released or no longer exists."}
            </p>
            <button
              type="button"
              onClick={onOpenWorkspace}
              className="mt-5 inline-flex items-center gap-2 rounded-xl bg-accent px-4 py-2 text-xs font-semibold text-accent-ink transition hover:bg-accent-hover"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Go to ModelPilot Workspace</span>
            </button>
          </section>
        ) : (
          <div className="grid gap-6 lg:grid-cols-[1.15fr_0.85fr]">
            {/* Left column: Dynamic input form */}
            <section className="rounded-2xl border border-line bg-surface p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)] sm:p-6">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-4">
                <div>
                  <h1 className="font-display text-lg font-bold text-ink">
                    Predict{" "}
                    <span className="font-mono text-accent">{model.target || "target"}</span>
                  </h1>
                  <p className="mt-0.5 text-xs text-muted">
                    Enter raw feature values below. Missing numeric values are imputed
                    automatically by the pipeline.
                  </p>
                </div>

                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => {
                      setFormValues(buildInitialValues(model.input_schema));
                      setPredictError(null);
                    }}
                    className="inline-flex items-center gap-1 rounded-lg border border-line bg-canvas px-2.5 py-1.5 text-xs font-medium text-ink transition hover:bg-subtle"
                  >
                    <Sparkles className="h-3.5 w-3.5 text-muted" aria-hidden="true" />
                    <span>Fill example</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      const blank: Record<string, string> = {};
                      for (const f of model.input_schema) blank[f.name] = "";
                      setFormValues(blank);
                      setResult(null);
                      setPredictError(null);
                    }}
                    className="inline-flex items-center gap-1 rounded-lg border border-line bg-canvas px-2.5 py-1.5 text-xs font-medium text-muted transition hover:bg-subtle hover:text-ink"
                  >
                    <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Clear</span>
                  </button>
                </div>
              </div>

              <form onSubmit={handleSubmit} className="mt-5 space-y-5">
                <div className="grid gap-4 sm:grid-cols-2">
                  {model.input_schema.map((field) => (
                    <div key={field.name}>
                      <div className="flex items-baseline justify-between gap-2">
                        <label
                          htmlFor={`feat-${field.name}`}
                          className="font-mono text-xs font-semibold text-ink"
                        >
                          {field.name}
                        </label>
                        <span className="text-[11px] text-muted">
                          {field.type === "numeric" &&
                          field.min !== null &&
                          field.max !== null
                            ? `${field.min} – ${field.max}`
                            : field.type}
                        </span>
                      </div>

                      {field.type === "categorical" && field.options.length > 0 ? (
                        <select
                          id={`feat-${field.name}`}
                          value={formValues[field.name] ?? ""}
                          onChange={(e) =>
                            setFormValues((prev) => ({
                              ...prev,
                              [field.name]: e.target.value,
                            }))
                          }
                          className="mt-1.5 w-full rounded-xl border border-line bg-canvas px-3 py-2 text-sm text-ink transition focus:border-accent"
                        >
                          <option value="">Select {field.name}...</option>
                          {field.options.map((opt) => (
                            <option key={opt} value={opt}>
                              {opt}
                            </option>
                          ))}
                        </select>
                      ) : (
                        <input
                          id={`feat-${field.name}`}
                          type={field.type === "numeric" ? "number" : "text"}
                          step={field.type === "numeric" ? "any" : undefined}
                          value={formValues[field.name] ?? ""}
                          placeholder={
                            field.example !== null && field.example !== undefined
                              ? `e.g. ${field.example}`
                              : ""
                          }
                          onChange={(e) =>
                            setFormValues((prev) => ({
                              ...prev,
                              [field.name]: e.target.value,
                            }))
                          }
                          className="mt-1.5 w-full rounded-xl border border-line bg-canvas px-3 py-2 text-sm text-ink transition focus:border-accent"
                        />
                      )}
                    </div>
                  ))}
                </div>

                {predictError && (
                  <div
                    role="alert"
                    className="rounded-xl border border-danger/30 bg-danger-soft px-4 py-2.5 text-xs font-medium text-danger"
                  >
                    {predictError}
                  </div>
                )}

                <div className="flex items-center justify-end border-t border-line pt-4">
                  <button
                    type="submit"
                    disabled={predicting}
                    className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-accent px-5 py-2.5 text-sm font-semibold text-accent-ink shadow-xs transition hover:bg-accent-hover disabled:opacity-60 sm:w-auto"
                  >
                    {predicting ? (
                      <>
                        <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                        <span>Running prediction...</span>
                      </>
                    ) : (
                      <>
                        <Play className="h-3.5 w-3.5 fill-current" aria-hidden="true" />
                        <span>Run Prediction</span>
                      </>
                    )}
                  </button>
                </div>
              </form>
            </section>

            {/* Right column: Prediction Result + Model Card + API Consumer */}
            <div className="space-y-6">
              {/* Prediction output */}
              <section className="rounded-2xl border border-line bg-surface p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-muted">
                  Prediction Output
                </div>

                {result ? (
                  <div className="mt-3">
                    <div className="text-xs text-muted">
                      Predicted{" "}
                      <span className="font-mono font-medium text-ink">
                        {result.target || "value"}
                      </span>
                    </div>
                    <div className="mt-1 font-display text-3xl font-bold tracking-tight text-accent">
                      {typeof result.prediction === "number"
                        ? formatMetricValue(result.prediction)
                        : String(result.prediction ?? "N/A")}
                    </div>

                    {result.probabilities && result.probabilities[0] && (
                      <div className="mt-4 space-y-2 border-t border-line pt-4">
                        <div className="text-[11px] font-semibold uppercase tracking-wider text-muted">
                          Class probabilities
                        </div>
                        {Object.entries(result.probabilities[0])
                          .sort((a, b) => b[1] - a[1])
                          .map(([cls, prob]) => (
                            <div key={cls} className="space-y-1">
                              <div className="flex items-center justify-between text-xs">
                                <span className="font-mono text-ink">{cls}</span>
                                <span className="font-mono font-semibold text-ink">
                                  {(prob * 100).toFixed(1)}%
                                </span>
                              </div>
                              <div className="h-1.5 w-full overflow-hidden rounded-full bg-subtle">
                                <div
                                  className="h-full rounded-full bg-accent transition-all"
                                  style={{ width: `${Math.round(prob * 100)}%` }}
                                />
                              </div>
                            </div>
                          ))}
                      </div>
                    )}
                  </div>
                ) : (
                  <p className="mt-3 text-sm text-muted">
                    Fill the input features on the left and click{" "}
                    <strong className="font-medium text-ink">Run Prediction</strong> to test the
                    model live.
                  </p>
                )}
              </section>

              {/* Model info & QA metrics */}
              <section className="rounded-2xl border border-line bg-surface p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
                <h2 className="font-display text-sm font-semibold text-ink">Model Details</h2>
                <dl className="mt-3 space-y-2 text-xs">
                  <div className="flex justify-between gap-2">
                    <dt className="text-muted">Algorithm</dt>
                    <dd className="font-medium text-ink">
                      {model.algorithm
                        ? (ALGORITHM_LABELS[model.algorithm] ?? model.algorithm)
                        : "scikit-learn Pipeline"}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-2">
                    <dt className="text-muted">Task Type</dt>
                    <dd className="capitalize text-ink">{model.task_type || "supervised"}</dd>
                  </div>
                  {model.released_at && (
                    <div className="flex justify-between gap-2">
                      <dt className="text-muted">Released</dt>
                      <dd className="text-muted">{formatShortDateTime(model.released_at)}</dd>
                    </div>
                  )}
                </dl>

                {Object.keys(model.test_metrics).length > 0 && (
                  <div className="mt-4 border-t border-line pt-3.5">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-muted">
                      QA Test Metrics
                    </div>
                    <dl className="mt-2 space-y-1.5 text-xs">
                      {Object.entries(model.test_metrics).map(([metric, val]) => (
                        <div key={metric} className="flex justify-between gap-2">
                          <dt className="text-ink-secondary">{formatMetricLabel(metric)}</dt>
                          <dd className="font-mono font-semibold text-ink">
                            {formatMetricValue(val)}
                          </dd>
                        </div>
                      ))}
                    </dl>
                  </div>
                )}
              </section>

              {/* API Consumer Snippets */}
              <section className="overflow-hidden rounded-2xl border border-line bg-surface shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3">
                  <div className="flex items-center gap-2">
                    <Code2 className="h-4 w-4 text-muted" aria-hidden="true" />
                    <span className="font-display text-xs font-semibold text-ink">
                      Consume via API
                    </span>
                  </div>

                  <div className="flex items-center gap-1">
                    {(["curl", "python", "js"] as const).map((tab) => (
                      <button
                        key={tab}
                        type="button"
                        onClick={() => setCodeTab(tab)}
                        className={`rounded-md px-2 py-1 text-[11px] font-medium transition ${
                          codeTab === tab
                            ? "bg-subtle text-ink"
                            : "text-muted hover:text-ink"
                        }`}
                      >
                        {tab === "curl" ? "cURL" : tab === "python" ? "Python" : "JS"}
                      </button>
                    ))}
                    <button
                      type="button"
                      onClick={() => void handleCopyCode()}
                      aria-label="Copy code snippet"
                      className="ml-1 inline-flex items-center gap-1 rounded-md border border-line px-2 py-1 text-[11px] font-medium text-muted transition hover:bg-subtle hover:text-ink"
                    >
                      {copiedCode ? (
                        <Check className="h-3 w-3 text-success" aria-hidden="true" />
                      ) : (
                        <Copy className="h-3 w-3" aria-hidden="true" />
                      )}
                      <span>{copiedCode ? "Copied" : "Copy"}</span>
                    </button>
                  </div>
                </div>
                <pre className="overflow-x-auto bg-canvas p-4 font-mono text-[11px] leading-relaxed text-ink-secondary">
                  <code>{codeSnippet}</code>
                </pre>
              </section>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
