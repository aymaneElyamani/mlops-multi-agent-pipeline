import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from "react";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowUp,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  FileSpreadsheet,
  Loader2,
  Paperclip,
  Plus,
  RefreshCw,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import {
  formatTimestamp,
  getStatusMeta,
} from "../lib/format";
import type {
  ApprovalRequestPayload,
  ChatMessage,
  Dataset,
  PipelineRunResponse,
} from "../types/api";
import { ApprovalCard } from "./ApprovalCard";
import { ArtifactsCard } from "./ArtifactsCard";
import { MessageText } from "./MessageText";
import { PipelineWorkflow } from "./PipelineWorkflow";

interface ConversationViewProps {
  run: PipelineRunResponse;
  datasets: Dataset[];
  busy: boolean;
  uploadingDataset: boolean;
  onBack: () => void;
  onRefresh: () => void;
  onDecision: (payload: ApprovalRequestPayload) => void;
  onSendMessage: (payload: { message: string; dataset_id?: string }) => Promise<void>;
  onUploadDataset: (file: File) => Promise<Dataset | null>;
  onOpenLiveApp: (runId: string) => void;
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
  if (decision === "approve") return `Approved ${stageName}`;
  if (decision === "edit") return `Edited ${stageName} plan`;
  if (decision === "reject") return `Requested revision on ${stageName}`;
  return `${decision} (${stageName})`;
}

export function ConversationView({
  run,
  datasets,
  busy,
  uploadingDataset,
  onBack,
  onRefresh,
  onDecision,
  onSendMessage,
  onUploadDataset,
  onOpenLiveApp,
  onRequestDelete,
  onError,
}: ConversationViewProps) {
  const [draft, setDraft] = useState("");
  const [attachedDataset, setAttachedDataset] = useState<Dataset | null>(null);
  const [showDatasetPicker, setShowDatasetPicker] = useState(false);
  const [showWorkflow, setShowWorkflow] = useState(false);
  const [optimisticReply, setOptimisticReply] = useState<string | null>(null);

  const scrollEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const statusMeta = getStatusMeta(run.status);
  const canReply = run.status !== "RELEASE_READY";

  // Build display messages (falls back gracefully if an older run has no messages array).
  const baseMessages: ChatMessage[] =
    run.messages && run.messages.length > 0
      ? run.messages
      : [
          ...(run.objective ? [{ role: "user" as const, content: run.objective }] : []),
          ...(run.assistant_message
            ? [{ role: "assistant" as const, content: run.assistant_message }]
            : []),
        ];

  const threadMessages: ChatMessage[] = optimisticReply
    ? [...baseMessages, { role: "user", content: optimisticReply }]
    : baseMessages;

  // Auto-scroll smoothly when new messages or status updates arrive.
  useEffect(() => {
    scrollEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [threadMessages.length, run.status, busy]);

  // Clear optimistic bubble once server response arrives.
  useEffect(() => {
    if (!busy) {
      setOptimisticReply(null);
    }
  }, [busy]);

  // Auto-resize composer textarea cleanly like ChatGPT/Claude.
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [draft]);

  async function handleFileUpload(file: File | undefined) {
    if (!file) return;
    const uploaded = await onUploadDataset(file);
    if (uploaded) {
      setAttachedDataset(uploaded);
      setShowDatasetPicker(false);
    }
  }

  async function submitReply() {
    const text = draft.trim();
    if (!text || busy) return;
    const datasetId = attachedDataset?.id;
    setDraft("");
    setAttachedDataset(null);
    setShowDatasetPicker(false);
    setOptimisticReply(
      attachedDataset ? `${text} (Dataset: ${attachedDataset.filename})` : text
    );
    await onSendMessage({ message: text, dataset_id: datasetId });
  }

  function handleFormSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submitReply();
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void submitReply();
    }
  }

  const composerPlaceholder =
    run.status === "WAITING_APPROVAL"
      ? "Ask for changes to this plan, or use Approve above..."
      : run.status === "NEEDS_INPUT"
        ? "Reply to ModelPilot Assistant (e.g. specify the target column or attach another CSV)..."
        : "Send a follow-up message or attach a different CSV...";

  return (
    <div className="flex h-full flex-col">
      {/* Slim conversation top bar */}
      <div className="shrink-0 border-b border-line bg-surface/90 px-4 py-3 backdrop-blur sm:px-6 lg:px-8">
        <div className="flex w-full flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={onBack}
              aria-label="Back to Pipelines"
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-line bg-canvas text-muted transition hover:bg-subtle hover:text-ink"
            >
              <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            </button>

            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="truncate font-display text-sm font-bold text-ink sm:text-base">
                  {run.title || "ML Pipeline"}
                </h1>
                <span
                  className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${STATUS_PILL_CLASSES[statusMeta.tone]}`}
                >
                  {statusMeta.label}
                </span>
              </div>
              <div className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-0.5 text-[11px] text-muted">
                {run.dataset_name && (
                  <span className="inline-flex items-center gap-1">
                    <FileSpreadsheet className="h-3 w-3 text-success" aria-hidden="true" />
                    <span className="font-mono">{run.dataset_name}</span>
                  </span>
                )}
                {run.target && (
                  <span>
                    Target: <code className="font-mono text-ink-secondary">{run.target}</code>
                  </span>
                )}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => setShowWorkflow((prev) => !prev)}
              aria-expanded={showWorkflow}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-line bg-canvas px-2.5 text-xs font-medium text-ink-secondary transition hover:bg-subtle hover:text-ink"
            >
              <span>Workflow</span>
              {showWorkflow ? (
                <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
              )}
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={onRefresh}
              aria-label="Refresh conversation"
              className="flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-canvas text-muted transition hover:bg-subtle hover:text-ink disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${busy ? "animate-spin" : ""}`} aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={onRequestDelete}
              aria-label="Delete pipeline"
              className="flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-canvas text-muted transition hover:border-danger/30 hover:bg-danger-soft hover:text-danger"
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        </div>

        {/* Collapsible 6-stage Pipeline Workflow */}
        {showWorkflow && (
          <div className="mt-3 w-full">
            <PipelineWorkflow run={run} busy={busy} />
          </div>
        )}
      </div>

      {/* Scrollable ChatGPT / Claude-style conversation stream (full width) */}
      <div className="flex-1 overflow-y-auto px-4 py-6 sm:px-6 lg:px-8">
        <div className="w-full space-y-6">
          {/* Approval history pill strip when decisions have been made */}
          {run.approvals.length > 0 && (
            <div className="flex flex-wrap items-center justify-center gap-2">
              {run.approvals.map((item, idx) => (
                <span
                  key={`${item.stage}-${item.created_at}-${idx}`}
                  className="inline-flex items-center gap-1.5 rounded-full border border-line bg-surface px-3 py-1 text-[11px] font-medium text-ink-secondary"
                >
                  <CheckCircle2
                    className={`h-3 w-3 ${
                      item.decision === "reject" ? "text-danger" : "text-success"
                    }`}
                    aria-hidden="true"
                  />
                  <span>{decisionSummaryLabel(item.stage, item.decision)}</span>
                  <span className="text-muted">· {formatTimestamp(item.created_at)}</span>
                </span>
              ))}
            </div>
          )}

          {/* Multi-turn user & assistant messages */}
          {threadMessages.map((msg, idx) =>
            msg.role === "user" ? (
              <div key={idx} className="flex justify-end">
                <div className="max-w-[85%] rounded-2xl rounded-br-md bg-accent px-4 py-3 text-sm leading-relaxed text-accent-ink shadow-xs sm:max-w-[78%]">
                  <p className="whitespace-pre-wrap">{msg.content}</p>
                  {idx === 0 && run.dataset_name && (
                    <div className="mt-2 inline-flex items-center gap-1.5 rounded-lg bg-white/15 px-2.5 py-1 text-[11px] font-medium text-white">
                      <FileSpreadsheet className="h-3 w-3" aria-hidden="true" />
                      <span className="font-mono">{run.dataset_name}</span>
                    </div>
                  )}
                </div>
              </div>
            ) : (
              <article key={idx} className="flex items-start gap-3.5">
                <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-line bg-transparent text-ink-secondary">
                  <Sparkles className="h-4 w-4" aria-hidden="true" />
                </div>
                <div className="min-w-0 flex-1 pt-0.5">
                  <div className="mb-1.5 flex items-center gap-2 text-xs">
                    <span className="font-semibold text-ink">ModelPilot Assistant</span>
                    {idx === threadMessages.length - 1 && run.updated_at && (
                      <span className="text-[11px] text-muted">
                        {formatTimestamp(run.updated_at)}
                      </span>
                    )}
                  </div>
                  <MessageText text={msg.content} />
                </div>
              </article>
            )
          )}

          {/* Inline thinking indicator */}
          {busy && (
            <div role="status" className="flex items-start gap-3.5">
              <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-line bg-transparent text-ink-secondary">
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              </div>
              <div className="rounded-2xl border border-line bg-surface px-4 py-3 text-xs font-medium text-ink-secondary">
                ModelPilot agents are analyzing and preparing the next step...
              </div>
            </div>
          )}

          {/* Inline Human-in-the-Loop Approval Card */}
          {!busy && run.status === "WAITING_APPROVAL" && run.pending_approval && (
            <div className="pl-0 sm:pl-11">
              <ApprovalCard
                key={`${run.pending_approval.stage}-${run.approvals.length}`}
                pending={run.pending_approval}
                busy={busy}
                onDecision={onDecision}
              />
            </div>
          )}

          {/* Inline Release Package Download Card */}
          {!busy && run.status === "RELEASE_READY" && run.artifacts.length > 0 && (
            <div className="pl-0 sm:pl-11">
              <ArtifactsCard
                runId={run.run_id}
                artifacts={run.artifacts}
                target={run.target}
                onOpenLiveApp={onOpenLiveApp}
                onError={onError}
              />
            </div>
          )}

          {/* Hard Error Card (only for real FAILED / REJECTED runs, not NEEDS_INPUT) */}
          {!busy &&
            (run.status === "FAILED" || run.release_status === "REJECTED") &&
            run.error &&
            run.error !== run.assistant_message && (
              <div className="pl-0 sm:pl-11">
                <section
                  role="alert"
                  className="flex items-start gap-3 rounded-2xl border border-danger/30 bg-danger-soft p-4"
                >
                  <AlertTriangle
                    className="mt-0.5 h-5 w-5 shrink-0 text-danger"
                    aria-hidden="true"
                  />
                  <div className="min-w-0">
                    <h2 className="text-sm font-semibold text-danger">Pipeline stopped</h2>
                    <p className="mt-1 text-xs leading-relaxed text-ink-secondary">{run.error}</p>
                  </div>
                </section>
              </div>
            )}

          <div ref={scrollEndRef} />
        </div>
      </div>

      {/* Sticky ChatGPT / Claude-style Reply Composer (full width) */}
      <div className="shrink-0 border-t border-line bg-canvas/95 px-4 py-3 backdrop-blur sm:px-6 lg:px-8">
        <div className="w-full">
          {canReply ? (
            <form
              onSubmit={handleFormSubmit}
              className="rounded-2xl border border-line-strong/80 bg-surface p-2 shadow-sm transition focus-within:border-accent"
            >
              {/* Attached replacement CSV pill */}
              {attachedDataset && (
                <div className="mb-2 flex items-center justify-between gap-2 rounded-xl border border-success/30 bg-success-soft px-3 py-1.5 text-xs">
                  <span className="inline-flex items-center gap-2 font-medium text-success">
                    <FileSpreadsheet className="h-3.5 w-3.5" aria-hidden="true" />
                    <span className="truncate font-mono">
                      Switching dataset to {attachedDataset.filename}
                    </span>
                  </span>
                  <button
                    type="button"
                    onClick={() => setAttachedDataset(null)}
                    aria-label="Remove attached dataset"
                    className="rounded p-0.5 text-success hover:bg-black/10"
                  >
                    <X className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </div>
              )}

              {/* Quick dataset switcher dropdown when clicking the paperclip */}
              {showDatasetPicker && (
                <div className="mb-2 rounded-xl border border-line bg-canvas p-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-semibold uppercase tracking-wider text-muted">
                      Switch or upload CSV dataset
                    </span>
                    <button
                      type="button"
                      onClick={() => setShowDatasetPicker(false)}
                      aria-label="Close dataset picker"
                      className="rounded p-0.5 text-muted hover:text-ink"
                    >
                      <X className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>

                  <div className="mt-2 flex flex-wrap gap-1.5">
                    <button
                      type="button"
                      disabled={uploadingDataset}
                      onClick={() => fileInputRef.current?.click()}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-dashed border-accent/60 bg-accent-soft px-2.5 py-1.5 text-xs font-medium text-accent transition hover:bg-accent hover:text-white"
                    >
                      <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>{uploadingDataset ? "Uploading..." : "Upload new CSV"}</span>
                    </button>

                    {datasets.map((ds) => (
                      <button
                        key={ds.id}
                        type="button"
                        onClick={() => {
                          setAttachedDataset(ds);
                          setShowDatasetPicker(false);
                        }}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-2.5 py-1.5 text-xs text-ink transition hover:border-accent"
                      >
                        <FileSpreadsheet className="h-3.5 w-3.5 text-success" aria-hidden="true" />
                        <span className="max-w-[180px] truncate font-mono">{ds.filename}</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <input
                ref={fileInputRef}
                type="file"
                accept=".csv,text/csv"
                className="sr-only"
                onChange={(e) => {
                  void handleFileUpload(e.target.files?.[0]);
                  e.target.value = "";
                }}
              />

              <div className="flex items-end gap-2">
                <button
                  type="button"
                  disabled={busy || uploadingDataset}
                  onClick={() => setShowDatasetPicker((prev) => !prev)}
                  aria-label="Attach or switch CSV dataset"
                  title="Attach or switch CSV dataset"
                  className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl transition ${
                    showDatasetPicker || attachedDataset
                      ? "bg-accent-soft text-accent"
                      : "text-muted hover:bg-subtle hover:text-ink"
                  }`}
                >
                  <Paperclip className="h-4 w-4" aria-hidden="true" />
                </button>

                <label htmlFor="chat-reply-input" className="sr-only">
                  Message ModelPilot Assistant
                </label>
                <textarea
                  ref={textareaRef}
                  id="chat-reply-input"
                  rows={1}
                  disabled={busy}
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder={composerPlaceholder}
                  className="max-h-40 flex-1 resize-none bg-transparent py-2 text-sm text-ink placeholder:text-muted focus:outline-none disabled:opacity-60"
                />

                <button
                  type="submit"
                  disabled={busy || !draft.trim()}
                  aria-label="Send message"
                  className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-accent text-accent-ink transition hover:bg-accent-hover disabled:bg-subtle disabled:text-muted"
                >
                  {busy ? (
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  ) : (
                    <ArrowUp className="h-4 w-4" aria-hidden="true" />
                  )}
                </button>
              </div>
            </form>
          ) : (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-line bg-surface px-4 py-3 text-xs">
              <span className="text-ink-secondary">
                This pipeline is released and verified. Ready to train another model?
              </span>
              <button
                type="button"
                onClick={onBack}
                className="inline-flex items-center gap-1.5 rounded-lg bg-accent px-3.5 py-1.5 font-semibold text-accent-ink transition hover:bg-accent-hover"
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                <span>New ML Pipeline</span>
              </button>
            </div>
          )}

          {canReply && (
            <p className="mt-1.5 text-center text-[11px] text-muted">
              Press <kbd className="font-mono">Enter</kbd> to send ·{" "}
              <kbd className="font-mono">Shift + Enter</kbd> for a new line · Click the paperclip to
              switch CSV
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
