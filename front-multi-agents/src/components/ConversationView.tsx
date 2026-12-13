import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  FileSpreadsheet,
  Loader2,
  RefreshCw,
  Trash2,
  User as UserIcon,
} from "lucide-react";
import {
  datasetDisplayName,
  formatTimestamp,
  getStatusMeta,
} from "../lib/format";
import type { ApprovalRequestPayload, PipelineRunResponse } from "../types/api";
import { ApprovalCard } from "./ApprovalCard";
import { ArtifactsCard } from "./ArtifactsCard";
import { MessageText } from "./MessageText";
import { StageRail } from "./StageRail";

interface ConversationViewProps {
  run: PipelineRunResponse;
  busy: boolean;
  onRefresh: () => void;
  onDecision: (payload: ApprovalRequestPayload) => void;
  onRequestDelete: () => void;
  onError: (message: string) => void;
}

const STATUS_PILL_CLASSES: Record<string, string> = {
  neutral: "bg-subtle text-muted",
  accent: "bg-accent-soft text-accent",
  warning: "bg-warning-soft text-warning",
  success: "bg-success-soft text-success",
  danger: "bg-danger-soft text-danger",
};

function decisionSummaryLabel(stage: string, decision: string): string {
  const stageName = stage.charAt(0).toUpperCase() + stage.slice(1);
  if (decision === "approve") return `Approved ${stageName} stage`;
  if (decision === "edit") return `Edited and approved ${stageName} plan`;
  if (decision === "reject") return `Requested changes on ${stageName} stage`;
  return `${decision} (${stageName})`;
}

export function ConversationView({
  run,
  busy,
  onRefresh,
  onDecision,
  onRequestDelete,
  onError,
}: ConversationViewProps) {
  const statusMeta = getStatusMeta(run.status);

  return (
    <div className="flex min-h-full flex-col">
      {/* Sticky pipeline conversation header + 4-stage rail */}
      <header className="sticky top-0 z-10 border-b border-line bg-surface/95 px-4 py-4 backdrop-blur sm:px-6">
        <div className="mx-auto max-w-4xl space-y-3.5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="truncate font-display text-lg font-bold text-ink">
                  {run.title || run.objective || "Pipeline conversation"}
                </h1>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${STATUS_PILL_CLASSES[statusMeta.tone]}`}
                >
                  {statusMeta.label}
                </span>
              </div>

              <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
                <span className="inline-flex items-center gap-1">
                  <FileSpreadsheet className="h-3.5 w-3.5" aria-hidden="true" />
                  <span className="font-mono">{datasetDisplayName(run.dataset_ref)}</span>
                </span>
                {run.task_type && (
                  <span className="capitalize">Task: {run.task_type}</span>
                )}
                {run.target && (
                  <span>
                    Target: <code className="font-mono text-ink-secondary">{run.target}</code>
                  </span>
                )}
                <span className="font-mono text-[11px]">ID: {run.run_id.slice(0, 8)}</span>
              </div>
            </div>

            <div className="flex items-center gap-1.5">
              <button
                type="button"
                disabled={busy}
                onClick={onRefresh}
                aria-label="Refresh pipeline status"
                className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-line bg-canvas px-2.5 text-xs font-medium text-ink-secondary transition hover:bg-subtle hover:text-ink disabled:opacity-50"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${busy ? "animate-spin" : ""}`} aria-hidden="true" />
                <span className="hidden sm:inline">Refresh</span>
              </button>
              <button
                type="button"
                onClick={onRequestDelete}
                aria-label="Delete this pipeline conversation"
                className="flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-canvas text-muted transition hover:border-danger/30 hover:bg-danger-soft hover:text-danger"
              >
                <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>

          <StageRail run={run} busy={busy} />
        </div>
      </header>

      {/* Conversation thread */}
      <div className="mx-auto w-full max-w-4xl flex-1 space-y-5 px-4 py-6 sm:px-6 sm:py-8">
        {/* 1. User request bubble */}
        <article className="flex items-start gap-3">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-subtle text-ink-secondary">
            <UserIcon className="h-4 w-4" aria-hidden="true" />
          </div>
          <div className="flex-1 rounded-2xl border border-line bg-surface p-4 shadow-xs">
            <div className="flex items-center justify-between gap-2 text-xs text-muted">
              <span className="font-semibold text-ink">You</span>
              <span>{formatTimestamp(run.created_at)}</span>
            </div>
            <p className="mt-1.5 text-sm leading-relaxed text-ink">
              {run.objective || "Run supervised ML pipeline"}
            </p>
            {run.dataset_ref && (
              <div className="mt-2.5 inline-flex items-center gap-1.5 rounded-lg border border-line bg-canvas px-2.5 py-1 text-xs text-ink-secondary">
                <FileSpreadsheet className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
                <span className="font-mono">{datasetDisplayName(run.dataset_ref)}</span>
              </div>
            )}
          </div>
        </article>

        {/* 2. Human decision history timeline */}
        {run.approvals.length > 0 && (
          <div className="pl-11">
            <ol aria-label="Approval history" className="space-y-2 border-l-2 border-line pl-4">
              {run.approvals.map((item) => (
                <li
                  key={item.id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line bg-surface px-3.5 py-2 text-xs"
                >
                  <span className="inline-flex items-center gap-2 font-medium text-ink">
                    <CheckCircle2
                      className={`h-3.5 w-3.5 ${
                        item.decision === "reject" ? "text-danger" : "text-success"
                      }`}
                      aria-hidden="true"
                    />
                    <span>{decisionSummaryLabel(item.stage, item.decision)}</span>
                  </span>
                  <span className="text-[11px] text-muted">
                    {formatTimestamp(item.created_at)}
                  </span>
                </li>
              ))}
            </ol>
          </div>
        )}

        {/* 3. Natural-language assistant message */}
        {run.assistant_message && (
          <article className="flex items-start gap-3">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-accent text-accent-ink">
              <Bot className="h-4 w-4" aria-hidden="true" />
            </div>
            <div className="flex-1 rounded-2xl border border-line bg-surface p-5 shadow-xs">
              <div className="mb-2 flex items-center justify-between gap-2 text-xs text-muted">
                <span className="font-semibold text-ink">MLOps Assistant</span>
                <span>{formatTimestamp(run.updated_at)}</span>
              </div>
              <MessageText text={run.assistant_message} />
            </div>
          </article>
        )}

        {/* Running indicator when submitting a decision */}
        {busy && (
          <div
            role="status"
            className="flex items-center gap-3 rounded-2xl border border-accent/30 bg-accent-soft px-4 py-3.5 text-sm text-ink"
          >
            <Loader2 className="h-4 w-4 animate-spin text-accent" aria-hidden="true" />
            <span>Agents are running the next pipeline stage. This may take a few seconds...</span>
          </div>
        )}

        {/* 4. Active HITL Approval Card */}
        {run.status === "WAITING_APPROVAL" && run.pending_approval && (
          <div className="pl-0 sm:pl-11">
            <ApprovalCard
              key={`${run.pending_approval.stage}-${run.approvals.length}`}
              pending={run.pending_approval}
              busy={busy}
              onDecision={onDecision}
            />
          </div>
        )}

        {/* 5. Release Ready Download Card */}
        {run.status === "RELEASE_READY" && run.artifacts.length > 0 && (
          <div className="pl-0 sm:pl-11">
            <ArtifactsCard
              artifacts={run.artifacts}
              target={run.target}
              onError={onError}
            />
          </div>
        )}

        {/* 6. Failure / Stopped Notice */}
        {(run.status === "FAILED" || run.release_status === "REJECTED") && run.error && (
          <div className="pl-0 sm:pl-11">
            <section
              role="alert"
              className="flex items-start gap-3 rounded-2xl border border-danger/40 bg-danger-soft p-4"
            >
              <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-danger" aria-hidden="true" />
              <div className="min-w-0">
                <h2 className="text-sm font-semibold text-danger">Pipeline stopped</h2>
                <p className="mt-1 text-xs leading-relaxed text-ink-secondary">{run.error}</p>
              </div>
            </section>
          </div>
        )}
      </div>
    </div>
  );
}
