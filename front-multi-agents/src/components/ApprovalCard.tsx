import { useState } from "react";
import { Check, Pencil, ShieldCheck, XCircle } from "lucide-react";
import {
  ALGORITHM_LABELS,
  formatMetricLabel,
  formatMetricValue,
} from "../lib/format";
import type {
  ApprovalRequestPayload,
  PendingApproval,
  ReleaseProposedPlan,
} from "../types/api";
import { PlanEditor } from "./PlanEditor";

interface ApprovalCardProps {
  pending: PendingApproval;
  busy: boolean;
  onDecision: (payload: ApprovalRequestPayload) => void;
}

export function ApprovalCard({ pending, busy, onDecision }: ApprovalCardProps) {
  const [panel, setPanel] = useState<"none" | "edit" | "reject">("none");
  const [feedback, setFeedback] = useState("");

  const canEdit = pending.allowed_decisions.includes("edit");
  const canReject = pending.allowed_decisions.includes("reject");

  const stageTitle =
    pending.stage === "data"
      ? "Data Preparation Review"
      : pending.stage === "training"
        ? "Model Training Plan Review"
        : pending.stage === "release"
          ? "Release Gate Approval"
          : `${pending.stage} Review`;

  const imputationRules = Array.isArray(pending.proposed_plan.imputation)
    ? (pending.proposed_plan.imputation as Array<{ column: string; method: string }>)
    : [];
  const encodingRules = Array.isArray(pending.proposed_plan.encoding)
    ? (pending.proposed_plan.encoding as Array<{ column: string; method: string }>)
    : [];
  const selectedModels = Array.isArray(pending.proposed_plan.selectedModels)
    ? (pending.proposed_plan.selectedModels as Array<{
        model_id: string;
        algorithm: string;
        hyperparameters?: Record<string, unknown>;
      }>)
    : [];
  const releasePlan = pending.proposed_plan as ReleaseProposedPlan;

  const missingEntries = Object.entries(pending.analysis_summary?.missing_counts ?? {});

  return (
    <section className="rounded-2xl border border-warning/40 bg-surface p-5 shadow-xs">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-transparent text-ink-secondary">
            <ShieldCheck className="h-4 w-4" aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-sm font-semibold text-ink">{stageTitle}</h2>
            <p className="text-xs text-muted">
              Review the details below before the pipeline proceeds.
            </p>
          </div>
        </div>
        <span className="rounded-full bg-warning-soft px-2.5 py-1 text-[11px] font-medium text-warning">
          Approval required
        </span>
      </div>

      {/* Stage-specific structured summary */}
      {pending.stage === "data" && (
        <div className="mt-4 space-y-4">
          {pending.analysis_summary && (
            <div className="rounded-xl border border-line bg-canvas p-3.5">
              <div className="flex flex-wrap items-center gap-4 text-xs">
                {typeof pending.analysis_summary.row_count === "number" && (
                  <div>
                    <span className="text-muted">Total rows: </span>
                    <span className="font-mono font-semibold text-ink">
                      {pending.analysis_summary.row_count.toLocaleString()}
                    </span>
                  </div>
                )}
                {pending.target && (
                  <div>
                    <span className="text-muted">Target: </span>
                    <span className="font-mono font-semibold text-ink">{pending.target}</span>
                  </div>
                )}
                {pending.task_type && (
                  <div>
                    <span className="text-muted">Task: </span>
                    <span className="font-medium capitalize text-ink">{pending.task_type}</span>
                  </div>
                )}
              </div>

              {missingEntries.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {missingEntries.map(([col, count]) => (
                    <span
                      key={col}
                      className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 font-mono text-[11px] ${
                        count > 0
                          ? "border-warning/40 bg-warning-soft text-warning"
                          : "border-line bg-surface text-muted"
                      }`}
                    >
                      <span>{col}</span>
                      <span className="opacity-75">({count} missing)</span>
                    </span>
                  ))}
                </div>
              )}
            </div>
          )}

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl border border-line bg-canvas p-3.5">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-muted">
                Numeric imputation
              </div>
              {imputationRules.length === 0 ? (
                <p className="mt-2 text-xs text-muted">None needed</p>
              ) : (
                <ul className="mt-2 space-y-1.5">
                  {imputationRules.map((rule, idx) => (
                    <li
                      key={idx}
                      className="flex items-center justify-between rounded-md bg-surface px-2.5 py-1.5 text-xs"
                    >
                      <span className="font-mono text-ink">{rule.column}</span>
                      <span className="rounded bg-subtle px-2 py-0.5 text-[11px] font-medium text-ink-secondary">
                        fill with {rule.method}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="rounded-xl border border-line bg-canvas p-3.5">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-muted">
                Categorical encoding
              </div>
              {encodingRules.length === 0 ? (
                <p className="mt-2 text-xs text-muted">None needed</p>
              ) : (
                <ul className="mt-2 space-y-1.5">
                  {encodingRules.map((rule, idx) => (
                    <li
                      key={idx}
                      className="flex items-center justify-between rounded-md bg-surface px-2.5 py-1.5 text-xs"
                    >
                      <span className="font-mono text-ink">{rule.column}</span>
                      <span className="rounded bg-subtle px-2 py-0.5 text-[11px] font-medium text-ink-secondary">
                        {rule.method === "one_hot" ? "One-Hot" : "Ordinal"}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      )}

      {pending.stage === "training" && selectedModels.length > 0 && (
        <div className="mt-4 overflow-x-auto rounded-xl border border-line bg-canvas">
          <table className="w-full text-left text-xs">
            <caption className="sr-only">Proposed candidate models for training</caption>
            <thead className="border-b border-line bg-subtle/60 text-[11px] uppercase tracking-wider text-muted">
              <tr>
                <th scope="col" className="px-3.5 py-2.5 font-semibold">
                  Model ID
                </th>
                <th scope="col" className="px-3.5 py-2.5 font-semibold">
                  Algorithm
                </th>
                <th scope="col" className="px-3.5 py-2.5 font-semibold">
                  Hyperparameters
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {selectedModels.map((model) => {
                const params = Object.entries(model.hyperparameters ?? {});
                return (
                  <tr key={model.model_id} className="bg-surface">
                    <td className="px-3.5 py-2.5 font-mono font-medium text-ink">
                      {model.model_id}
                    </td>
                    <td className="px-3.5 py-2.5 text-ink-secondary">
                      {ALGORITHM_LABELS[model.algorithm] ?? model.algorithm}
                    </td>
                    <td className="px-3.5 py-2.5 font-mono text-muted">
                      {params.length === 0
                        ? "defaults"
                        : params.map(([k, v]) => `${k}=${JSON.stringify(v)}`).join(", ")}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {pending.stage === "release" && (
        <div className="mt-4 space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl border border-line bg-canvas p-3.5">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-muted">
                Selected Winner
              </div>
              <div className="mt-1 font-mono text-sm font-semibold text-ink">
                {releasePlan.selected_model_id ?? "Unknown"}
              </div>
              {releasePlan.selection_metric && (
                <div className="mt-1 text-xs text-muted">
                  Validation {formatMetricLabel(releasePlan.selection_metric)}:{" "}
                  <span className="font-mono font-medium text-ink">
                    {formatMetricValue(releasePlan.selection_score)}
                  </span>
                </div>
              )}
            </div>

            {releasePlan.test_metrics && Object.keys(releasePlan.test_metrics).length > 0 && (
              <div className="rounded-xl border border-line bg-canvas p-3.5">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-muted">
                  Held-out Test Metrics
                </div>
                <dl className="mt-2 space-y-1">
                  {Object.entries(releasePlan.test_metrics).map(([metric, val]) => (
                    <div key={metric} className="flex items-center justify-between text-xs">
                      <dt className="text-ink-secondary">{formatMetricLabel(metric)}</dt>
                      <dd className="font-mono font-semibold text-ink">
                        {formatMetricValue(val)}
                      </dd>
                    </div>
                  ))}
                </dl>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Primary Action Bar */}
      {panel === "none" && (
        <div className="mt-5 flex flex-wrap items-center gap-2.5 border-t border-line pt-4">
          <button
            type="button"
            disabled={busy}
            onClick={() => onDecision({ decision: "approve" })}
            className="inline-flex items-center gap-2 rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-ink transition hover:bg-accent-hover disabled:opacity-60"
          >
            <Check className="h-4 w-4" aria-hidden="true" />
            <span>
              {busy
                ? "Running next stage..."
                : pending.stage === "release"
                  ? "Approve & package release"
                  : "Approve & continue"}
            </span>
          </button>

          {canEdit && (
            <button
              type="button"
              disabled={busy}
              onClick={() => setPanel("edit")}
              className="inline-flex items-center gap-2 rounded-lg border border-line bg-surface px-3.5 py-2 text-sm font-medium text-ink transition hover:bg-subtle disabled:opacity-60"
            >
              <Pencil className="h-4 w-4" aria-hidden="true" />
              <span>Edit plan</span>
            </button>
          )}

          {canReject && (
            <button
              type="button"
              disabled={busy}
              onClick={() => setPanel("reject")}
              className="inline-flex items-center gap-2 rounded-lg border border-danger/30 bg-surface px-3.5 py-2 text-sm font-medium text-danger transition hover:bg-danger-soft disabled:opacity-60"
            >
              <XCircle className="h-4 w-4" aria-hidden="true" />
              <span>{pending.stage === "release" ? "Reject release" : "Request revision"}</span>
            </button>
          )}
        </div>
      )}

      {/* Visual + JSON Plan Editor */}
      {panel === "edit" && (
        <PlanEditor
          stage={pending.stage}
          taskType={pending.task_type}
          target={pending.target}
          initialPlan={pending.proposed_plan}
          analysisSummary={pending.analysis_summary}
          busy={busy}
          onCancel={() => setPanel("none")}
          onSubmit={(plan) => onDecision({ decision: "edit", plan })}
        />
      )}

      {/* Feedback / Reject Box */}
      {panel === "reject" && (
        <div className="mt-4 rounded-xl border border-danger/30 bg-canvas p-4">
          <label htmlFor="reject-feedback" className="block text-xs font-semibold text-ink">
            {pending.stage === "release"
              ? "Why are you rejecting this release?"
              : "Tell the agent how to revise the plan"}
          </label>
          <textarea
            id="reject-feedback"
            rows={3}
            value={feedback}
            onChange={(e) => setFeedback(e.target.value)}
            placeholder={
              pending.stage === "data"
                ? "Example: Use max imputation for surface and ordinal encoding for city."
                : pending.stage === "training"
                  ? "Example: Add a Random Forest model with max_depth=6."
                  : "Example: Test error is still too high for production."
            }
            className="mt-2 w-full rounded-lg border border-line bg-surface p-2.5 text-sm text-ink focus:border-accent"
          />
          <div className="mt-3 flex justify-end gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => setPanel("none")}
              className="rounded-lg border border-line bg-surface px-3.5 py-2 text-xs font-medium text-ink transition hover:bg-subtle"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                onDecision({
                  decision: "reject",
                  feedback: feedback.trim() || undefined,
                })
              }
              className="rounded-lg bg-danger px-4 py-2 text-xs font-medium text-white transition hover:opacity-90 disabled:opacity-60"
            >
              {busy
                ? "Submitting..."
                : pending.stage === "release"
                  ? "Confirm rejection"
                  : "Send feedback"}
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
