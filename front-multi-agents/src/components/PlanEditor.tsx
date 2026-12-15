import { useState } from "react";
import { Code2, Plus, SlidersHorizontal, Trash2 } from "lucide-react";
import { ALGORITHMS_BY_TASK } from "../lib/format";
import type {
  AnalysisSummary,
  DataPreparationPlan,
  EncodingRule,
  ImputationRule,
  SelectedModelConfig,
  TrainingPlan,
} from "../types/api";

interface PlanEditorProps {
  stage: string;
  taskType: string | null;
  target: string | null;
  initialPlan: Record<string, unknown>;
  analysisSummary: AnalysisSummary | null;
  busy: boolean;
  onSubmit: (plan: Record<string, unknown>) => void;
  onCancel: () => void;
}

function normalizeDataPlan(raw: Record<string, unknown>): DataPreparationPlan {
  const imputation = Array.isArray(raw.imputation)
    ? raw.imputation.map((r: Record<string, unknown>) => ({
        column: String(r.column ?? ""),
        method: (["mean", "max", "min"].includes(String(r.method))
          ? String(r.method)
          : "mean") as ImputationRule["method"],
      }))
    : [];

  const encoding = Array.isArray(raw.encoding)
    ? raw.encoding.map((r: Record<string, unknown>) => ({
        column: String(r.column ?? ""),
        method: (["one_hot", "ordinal"].includes(String(r.method))
          ? String(r.method)
          : "one_hot") as EncodingRule["method"],
        parameters:
          r.parameters && typeof r.parameters === "object"
            ? (r.parameters as Record<string, unknown>)
            : {},
      }))
    : [];

  return { imputation, encoding };
}

function normalizeTrainingPlan(raw: Record<string, unknown>, taskType: string | null): TrainingPlan {
  const fallbackAlgo =
    taskType === "classification" ? "logistic_regression" : "linear_regression";
  const list = Array.isArray(raw.selectedModels) ? raw.selectedModels : [];
  const selectedModels: SelectedModelConfig[] = list.map(
    (m: Record<string, unknown>) => ({
      algorithm: String(m.algorithm ?? fallbackAlgo),
      hyperparameters:
        m.hyperparameters && typeof m.hyperparameters === "object"
          ? (m.hyperparameters as Record<string, unknown>)
          : {},
    })
  );
  return { selectedModels };
}

function formatParamsInput(params: Record<string, unknown>): string {
  const entries = Object.entries(params);
  if (entries.length === 0) return "";
  return entries.map(([k, v]) => `${k}=${JSON.stringify(v)}`).join(", ");
}

function parseParamsInput(text: string): { ok: true; value: Record<string, unknown> } | { ok: false; error: string } {
  const trimmed = text.trim();
  if (!trimmed) return { ok: true, value: {} };

  if (trimmed.startsWith("{")) {
    try {
      const parsed = JSON.parse(trimmed);
      if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
        return { ok: true, value: parsed as Record<string, unknown> };
      }
      return { ok: false, error: "Hyperparameters must be a JSON object." };
    } catch {
      return { ok: false, error: "Invalid JSON in hyperparameters." };
    }
  }

  const result: Record<string, unknown> = {};
  for (const part of trimmed.split(",")) {
    const clean = part.trim();
    if (!clean) continue;
    const eqIndex = clean.indexOf("=");
    if (eqIndex <= 0) {
      return { ok: false, error: `Use key=value pairs (problem near "${clean}").` };
    }
    const key = clean.slice(0, eqIndex).trim();
    const rawVal = clean.slice(eqIndex + 1).trim();
    if (rawVal === "true") result[key] = true;
    else if (rawVal === "false") result[key] = false;
    else if (rawVal === "null") result[key] = null;
    else if (rawVal !== "" && !Number.isNaN(Number(rawVal))) result[key] = Number(rawVal);
    else {
      try {
        result[key] = JSON.parse(rawVal);
      } catch {
        result[key] = rawVal.replace(/^["']|["']$/g, "");
      }
    }
  }
  return { ok: true, value: result };
}

export function PlanEditor({
  stage,
  taskType,
  target,
  initialPlan,
  analysisSummary,
  busy,
  onSubmit,
  onCancel,
}: PlanEditorProps) {
  const supportsVisual = stage === "data" || stage === "training";
  const [mode, setMode] = useState<"visual" | "json">(supportsVisual ? "visual" : "json");
  const [dataPlan, setDataPlan] = useState<DataPreparationPlan>(() =>
    normalizeDataPlan(initialPlan)
  );
  const [trainingPlan, setTrainingPlan] = useState<TrainingPlan>(() =>
    normalizeTrainingPlan(initialPlan, taskType)
  );
  const [paramDrafts, setParamDrafts] = useState<string[]>(() =>
    normalizeTrainingPlan(initialPlan, taskType).selectedModels.map((m) =>
      formatParamsInput(m.hyperparameters)
    )
  );
  const [jsonText, setJsonText] = useState<string>(() => JSON.stringify(initialPlan, null, 2));
  const [error, setError] = useState<string | null>(null);

  const suggestedColumns = Object.keys(analysisSummary?.missing_counts ?? {}).filter(
    (col) => col !== target
  );
  const algorithmOptions =
    ALGORITHMS_BY_TASK[taskType ?? "regression"] ?? ALGORITHMS_BY_TASK.regression;

  function switchMode(nextMode: "visual" | "json") {
    setError(null);
    if (nextMode === "json") {
      const current = stage === "data" ? dataPlan : trainingPlan;
      setJsonText(JSON.stringify(current, null, 2));
      setMode("json");
      return;
    }

    try {
      const parsed = JSON.parse(jsonText);
      if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
        setError("JSON must be an object before switching back to the visual editor.");
        return;
      }
      if (stage === "data") {
        setDataPlan(normalizeDataPlan(parsed));
      } else if (stage === "training") {
        const nextTraining = normalizeTrainingPlan(parsed, taskType);
        setTrainingPlan(nextTraining);
        setParamDrafts(nextTraining.selectedModels.map((m) => formatParamsInput(m.hyperparameters)));
      }
      setMode("visual");
    } catch {
      setError("Fix the JSON syntax before switching back to the visual editor.");
    }
  }

  function handleSave() {
    setError(null);

    if (mode === "json") {
      try {
        const parsed = JSON.parse(jsonText);
        if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
          setError("Plan must be a valid JSON object.");
          return;
        }
        onSubmit(parsed as Record<string, unknown>);
      } catch (err) {
        setError(err instanceof Error ? `Invalid JSON: ${err.message}` : "Invalid JSON.");
      }
      return;
    }

    if (stage === "data") {
      const cleanedImputation = dataPlan.imputation
        .map((r) => ({ column: r.column.trim(), method: r.method }))
        .filter((r) => r.column.length > 0);
      const cleanedEncoding = dataPlan.encoding
        .map((r) => ({
          column: r.column.trim(),
          method: r.method,
          parameters: r.parameters ?? {},
        }))
        .filter((r) => r.column.length > 0);

      const seen = new Set<string>();
      for (const rule of [...cleanedImputation, ...cleanedEncoding]) {
        if (target && rule.column === target) {
          setError(
            `Cannot apply a rule to the target column "${target}". Missing target rows are dropped automatically.`
          );
          return;
        }
        if (seen.has(rule.column)) {
          setError(`Column "${rule.column}" is listed more than once.`);
          return;
        }
        seen.add(rule.column);
      }

      onSubmit({
        imputation: cleanedImputation,
        encoding: cleanedEncoding,
      });
      return;
    }

    if (stage === "training") {
      if (trainingPlan.selectedModels.length === 0) {
        setError("Add at least one candidate model.");
        return;
      }

      const builtModels: SelectedModelConfig[] = [];

      for (let i = 0; i < trainingPlan.selectedModels.length; i += 1) {
        const model = trainingPlan.selectedModels[i];

        const parsedParams = parseParamsInput(paramDrafts[i] ?? "");
        if (!parsedParams.ok) {
          setError(`Candidate #${i + 1}: ${parsedParams.error}`);
          return;
        }

        builtModels.push({
          algorithm: model.algorithm,
          hyperparameters: parsedParams.value,
        });
      }

      onSubmit({ selectedModels: builtModels });
    }
  }

  return (
    <div className="mt-4 rounded-xl border border-line bg-canvas p-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
        <div>
          <h3 className="text-sm font-semibold text-ink">
            {stage === "data" ? "Edit cleaning plan" : "Edit training plan"}
          </h3>
          <p className="text-xs text-muted">
            Adjust the agent&apos;s plan before approving execution.
          </p>
        </div>

        {supportsVisual && (
          <div className="inline-flex rounded-lg bg-subtle p-0.5" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={mode === "visual"}
              onClick={() => switchMode("visual")}
              className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition ${
                mode === "visual" ? "bg-surface text-ink shadow-xs" : "text-muted hover:text-ink"
              }`}
            >
              <SlidersHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
              Visual
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === "json"}
              onClick={() => switchMode("json")}
              className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition ${
                mode === "json" ? "bg-surface text-ink shadow-xs" : "text-muted hover:text-ink"
              }`}
            >
              <Code2 className="h-3.5 w-3.5" aria-hidden="true" />
              JSON
            </button>
          </div>
        )}
      </div>

      {mode === "json" ? (
        <div className="mt-3">
          <label htmlFor="plan-json-editor" className="sr-only">
            Plan JSON
          </label>
          <textarea
            id="plan-json-editor"
            rows={10}
            value={jsonText}
            onChange={(e) => setJsonText(e.target.value)}
            spellCheck={false}
            className="w-full rounded-lg border border-line bg-surface p-3 font-mono text-xs leading-relaxed text-ink focus:border-accent"
          />
        </div>
      ) : stage === "data" ? (
        <div className="mt-4 space-y-5">
          {target && (
            <p className="text-[11px] text-muted">
              Target column <code className="font-mono text-ink">{target}</code> is excluded
              automatically (rows with missing target are dropped).
            </p>
          )}

          {/* Imputation rules */}
          <div>
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-muted">
                Numeric imputation
              </span>
              <button
                type="button"
                onClick={() => {
                  const used = new Set([
                    ...dataPlan.imputation.map((r) => r.column),
                    ...dataPlan.encoding.map((r) => r.column),
                  ]);
                  const nextCol = suggestedColumns.find((c) => !used.has(c)) ?? suggestedColumns[0] ?? "";
                  setDataPlan((prev) => ({
                    ...prev,
                    imputation: [...prev.imputation, { column: nextCol, method: "mean" }],
                  }));
                }}
                className="inline-flex items-center gap-1 rounded-md border border-line bg-surface px-2.5 py-1 text-xs font-medium text-ink transition hover:bg-subtle"
              >
                <Plus className="h-3 w-3" aria-hidden="true" />
                Add rule
              </button>
            </div>

            {dataPlan.imputation.length === 0 ? (
              <p className="mt-2 text-xs text-muted">No imputation rules configured.</p>
            ) : (
              <div className="mt-2 space-y-2">
                {dataPlan.imputation.map((rule, idx) => (
                  <div
                    key={idx}
                    className="grid grid-cols-[1fr_130px_auto] items-center gap-2 rounded-lg border border-line bg-surface p-2"
                  >
                    {suggestedColumns.length > 0 ? (
                      <select
                        aria-label={`Imputation column ${idx + 1}`}
                        value={rule.column}
                        onChange={(e) =>
                          setDataPlan((prev) => ({
                            ...prev,
                            imputation: prev.imputation.map((r, i) =>
                              i === idx ? { ...r, column: e.target.value } : r
                            ),
                          }))
                        }
                        className="rounded-md border border-line bg-canvas px-2.5 py-1.5 font-mono text-xs text-ink"
                      >
                        <option value="">Select feature...</option>
                        {suggestedColumns.map((col) => (
                          <option key={col} value={col}>
                            {col}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <input
                        type="text"
                        aria-label={`Imputation column ${idx + 1}`}
                        value={rule.column}
                        placeholder="Column name"
                        onChange={(e) =>
                          setDataPlan((prev) => ({
                            ...prev,
                            imputation: prev.imputation.map((r, i) =>
                              i === idx ? { ...r, column: e.target.value } : r
                            ),
                          }))
                        }
                        className="rounded-md border border-line bg-canvas px-2.5 py-1.5 font-mono text-xs text-ink"
                      />
                    )}
                    <select
                      aria-label={`Imputation strategy ${idx + 1}`}
                      value={rule.method}
                      onChange={(e) =>
                        setDataPlan((prev) => ({
                          ...prev,
                          imputation: prev.imputation.map((r, i) =>
                            i === idx
                              ? { ...r, method: e.target.value as ImputationRule["method"] }
                              : r
                          ),
                        }))
                      }
                      className="rounded-md border border-line bg-canvas px-2.5 py-1.5 text-xs text-ink"
                    >
                      <option value="mean">Mean</option>
                      <option value="max">Max</option>
                      <option value="min">Min</option>
                    </select>
                    <button
                      type="button"
                      aria-label={`Remove imputation rule ${idx + 1}`}
                      onClick={() =>
                        setDataPlan((prev) => ({
                          ...prev,
                          imputation: prev.imputation.filter((_, i) => i !== idx),
                        }))
                      }
                      className="flex h-8 w-8 items-center justify-center rounded-md text-muted transition hover:bg-danger-soft hover:text-danger"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Encoding rules */}
          <div>
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-muted">
                Categorical encoding
              </span>
              <button
                type="button"
                onClick={() => {
                  const used = new Set([
                    ...dataPlan.imputation.map((r) => r.column),
                    ...dataPlan.encoding.map((r) => r.column),
                  ]);
                  const nextCol = suggestedColumns.find((c) => !used.has(c)) ?? suggestedColumns[0] ?? "";
                  setDataPlan((prev) => ({
                    ...prev,
                    encoding: [
                      ...prev.encoding,
                      { column: nextCol, method: "one_hot", parameters: {} },
                    ],
                  }));
                }}
                className="inline-flex items-center gap-1 rounded-md border border-line bg-surface px-2.5 py-1 text-xs font-medium text-ink transition hover:bg-subtle"
              >
                <Plus className="h-3 w-3" aria-hidden="true" />
                Add rule
              </button>
            </div>

            {dataPlan.encoding.length === 0 ? (
              <p className="mt-2 text-xs text-muted">No encoding rules configured.</p>
            ) : (
              <div className="mt-2 space-y-2">
                {dataPlan.encoding.map((rule, idx) => (
                  <div
                    key={idx}
                    className="grid grid-cols-[1fr_130px_auto] items-center gap-2 rounded-lg border border-line bg-surface p-2"
                  >
                    {suggestedColumns.length > 0 ? (
                      <select
                        aria-label={`Encoding column ${idx + 1}`}
                        value={rule.column}
                        onChange={(e) =>
                          setDataPlan((prev) => ({
                            ...prev,
                            encoding: prev.encoding.map((r, i) =>
                              i === idx ? { ...r, column: e.target.value } : r
                            ),
                          }))
                        }
                        className="rounded-md border border-line bg-canvas px-2.5 py-1.5 font-mono text-xs text-ink"
                      >
                        <option value="">Select feature...</option>
                        {suggestedColumns.map((col) => (
                          <option key={col} value={col}>
                            {col}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <input
                        type="text"
                        aria-label={`Encoding column ${idx + 1}`}
                        value={rule.column}
                        placeholder="Column name"
                        onChange={(e) =>
                          setDataPlan((prev) => ({
                            ...prev,
                            encoding: prev.encoding.map((r, i) =>
                              i === idx ? { ...r, column: e.target.value } : r
                            ),
                          }))
                        }
                        className="rounded-md border border-line bg-canvas px-2.5 py-1.5 font-mono text-xs text-ink"
                      />
                    )}
                    <select
                      aria-label={`Encoding method ${idx + 1}`}
                      value={rule.method}
                      onChange={(e) =>
                        setDataPlan((prev) => ({
                          ...prev,
                          encoding: prev.encoding.map((r, i) =>
                            i === idx
                              ? { ...r, method: e.target.value as EncodingRule["method"] }
                              : r
                          ),
                        }))
                      }
                      className="rounded-md border border-line bg-canvas px-2.5 py-1.5 text-xs text-ink"
                    >
                      <option value="one_hot">One-Hot</option>
                      <option value="ordinal">Ordinal</option>
                    </select>
                    <button
                      type="button"
                      aria-label={`Remove encoding rule ${idx + 1}`}
                      onClick={() =>
                        setDataPlan((prev) => ({
                          ...prev,
                          encoding: prev.encoding.filter((_, i) => i !== idx),
                        }))
                      }
                      className="flex h-8 w-8 items-center justify-center rounded-md text-muted transition hover:bg-danger-soft hover:text-danger"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="mt-4 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-muted">
              Candidate models ({taskType ?? "regression"})
            </span>
            <button
              type="button"
              onClick={() => {
                const defaultAlgo = algorithmOptions[0].value;
                setTrainingPlan((prev) => ({
                  selectedModels: [
                    ...prev.selectedModels,
                    {
                      algorithm: defaultAlgo,
                      hyperparameters: {},
                    },
                  ],
                }));
                setParamDrafts((prev) => [...prev, ""]);
              }}
              className="inline-flex items-center gap-1 rounded-md border border-line bg-surface px-2.5 py-1 text-xs font-medium text-ink transition hover:bg-subtle"
            >
              <Plus className="h-3 w-3" aria-hidden="true" />
              Add model
            </button>
          </div>

          <div className="space-y-2.5">
            {trainingPlan.selectedModels.map((model, idx) => (
              <div
                key={idx}
                className="rounded-lg border border-line bg-surface p-3 space-y-2.5"
              >
                <div className="grid gap-2 sm:grid-cols-[1fr_auto]">
                  <div>
                    <label
                      htmlFor={`model-algo-${idx}`}
                      className="block text-[11px] font-medium text-muted"
                    >
                      Algorithm
                    </label>
                    <select
                      id={`model-algo-${idx}`}
                      value={model.algorithm}
                      onChange={(e) =>
                        setTrainingPlan((prev) => ({
                          selectedModels: prev.selectedModels.map((m, i) =>
                            i === idx ? { ...m, algorithm: e.target.value } : m
                          ),
                        }))
                      }
                      className="mt-1 w-full rounded-md border border-line bg-canvas px-2.5 py-1.5 text-xs text-ink"
                    >
                      {algorithmOptions.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="flex items-end">
                    <button
                      type="button"
                      aria-label={`Remove candidate model ${idx + 1}`}
                      onClick={() => {
                        setTrainingPlan((prev) => ({
                          selectedModels: prev.selectedModels.filter((_, i) => i !== idx),
                        }));
                        setParamDrafts((prev) => prev.filter((_, i) => i !== idx));
                      }}
                      className="flex h-8 w-8 items-center justify-center rounded-md text-muted transition hover:bg-danger-soft hover:text-danger"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </div>

                <div>
                  <label
                    htmlFor={`model-params-${idx}`}
                    className="block text-[11px] font-medium text-muted"
                  >
                    Hyperparameters (optional, e.g.{" "}
                    <code className="font-mono">max_depth=5, random_state=42</code>)
                  </label>
                  <input
                    id={`model-params-${idx}`}
                    type="text"
                    value={paramDrafts[idx] ?? ""}
                    placeholder="Leave empty for defaults"
                    onChange={(e) =>
                      setParamDrafts((prev) =>
                        prev.map((val, i) => (i === idx ? e.target.value : val))
                      )
                    }
                    className="mt-1 w-full rounded-md border border-line bg-canvas px-2.5 py-1.5 font-mono text-xs text-ink"
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="mt-3 rounded-lg border border-danger/30 bg-danger-soft px-3 py-2 text-xs font-medium text-danger"
        >
          {error}
        </div>
      )}

      <div className="mt-4 flex flex-wrap justify-end gap-2">
        <button
          type="button"
          onClick={onCancel}
          disabled={busy}
          className="rounded-lg border border-line bg-surface px-3.5 py-2 text-xs font-medium text-ink transition hover:bg-subtle disabled:opacity-60"
        >
          Cancel
        </button>
        <button
          type="button"
          onClick={handleSave}
          disabled={busy}
          className="rounded-lg bg-accent px-4 py-2 text-xs font-medium text-accent-ink transition hover:bg-accent-hover disabled:opacity-60"
        >
          {busy ? "Applying changes..." : "Apply changes & continue"}
        </button>
      </div>
    </div>
  );
}
