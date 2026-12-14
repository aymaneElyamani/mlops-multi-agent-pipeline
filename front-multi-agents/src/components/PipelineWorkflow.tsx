import {
  ArrowRight,
  Cpu,
  Database,
  FileCheck2,
  Filter,
  Package,
  ShieldCheck,
} from "lucide-react";
import type { PipelineRunResponse } from "../types/api";

interface PipelineWorkflowProps {
  run?: PipelineRunResponse | null;
  busy?: boolean;
  datasetReady?: boolean;
}

type CardStatus = "pending" | "running" | "waiting" | "done" | "failed";

interface WorkflowStage {
  id: string;
  name: string;
  subtitle: string;
  icon: typeof Database;
  status: CardStatus;
  progress: number;
}

function buildWorkflowStages(
  run: PipelineRunResponse | null | undefined,
  busy: boolean,
  datasetReady: boolean
): WorkflowStage[] {
  const base: Array<Omit<WorkflowStage, "status" | "progress">> = [
    {
      id: "minio",
      name: "MinIO",
      subtitle: "Data Ingestion",
      icon: Database,
    },
    {
      id: "data",
      name: "Agent Data",
      subtitle: "Data Preparation",
      icon: Filter,
    },
    {
      id: "training",
      name: "Agent Training",
      subtitle: "Model Training",
      icon: Cpu,
    },
    {
      id: "qa",
      name: "Agent QA",
      subtitle: "Model Validation",
      icon: FileCheck2,
    },
    {
      id: "gate",
      name: "Quality Gate",
      subtitle: "Human Approval",
      icon: ShieldCheck,
    },
    {
      id: "release",
      name: "Agent Release",
      subtitle: "Package & Export",
      icon: Package,
    },
  ];

  // Preview mode on the "New ML Pipeline" screen before launch.
  if (!run) {
    return base.map((item) => {
      if (item.id === "minio" && datasetReady) {
        return { ...item, status: "done", progress: 100 };
      }
      if (item.id === "data" && busy) {
        return { ...item, status: "running", progress: 45 };
      }
      return { ...item, status: "pending", progress: 0 };
    });
  }

  // Live pipeline state calculation.
  if (run.status === "RELEASE_READY") {
    return base.map((item) => ({ ...item, status: "done", progress: 100 }));
  }

  const pendingStage = run.pending_approval?.stage;
  const approvedStages = new Set(
    run.approvals
      .filter((a) => a.decision === "approve" || a.decision === "edit")
      .map((a) => a.stage)
  );
  const failed = run.status === "FAILED" || run.release_status === "REJECTED";

  // Map each of the 6 workflow cards to its live status and percentage.
  const stateMap: Record<string, { status: CardStatus; progress: number }> = {
    minio: { status: "done", progress: 100 },
    data: { status: "pending", progress: 0 },
    training: { status: "pending", progress: 0 },
    qa: { status: "pending", progress: 0 },
    gate: { status: "pending", progress: 0 },
    release: { status: "pending", progress: 0 },
  };

  if (pendingStage === "data") {
    stateMap.data = busy ? { status: "running", progress: 75 } : { status: "waiting", progress: 60 };
    stateMap.gate = busy ? { status: "running", progress: 50 } : { status: "waiting", progress: 33 };
  } else if (pendingStage === "training") {
    stateMap.data = { status: "done", progress: 100 };
    stateMap.training = busy ? { status: "running", progress: 70 } : { status: "waiting", progress: 50 };
    stateMap.gate = busy ? { status: "running", progress: 75 } : { status: "waiting", progress: 66 };
  } else if (pendingStage === "release") {
    stateMap.data = { status: "done", progress: 100 };
    stateMap.training = { status: "done", progress: 100 };
    stateMap.qa = { status: "done", progress: 100 };
    stateMap.gate = busy ? { status: "done", progress: 100 } : { status: "waiting", progress: 90 };
    stateMap.release = busy ? { status: "running", progress: 65 } : { status: "pending", progress: 0 };
  } else if (failed) {
    if (approvedStages.has("data")) stateMap.data = { status: "done", progress: 100 };
    else stateMap.data = { status: "failed", progress: 40 };

    if (approvedStages.has("training")) {
      stateMap.training = { status: "done", progress: 100 };
      if (run.qa_results_ref || run.release_status === "REJECTED") {
        stateMap.qa = { status: "done", progress: 100 };
        stateMap.gate = { status: "failed", progress: 100 };
        stateMap.release = { status: "failed", progress: 0 };
      } else {
        stateMap.qa = { status: "failed", progress: 50 };
      }
    } else if (approvedStages.has("data")) {
      stateMap.training = { status: "failed", progress: 40 };
    }
  } else if (busy) {
    stateMap.data = { status: "running", progress: 50 };
  }

  return base.map((item) => ({
    ...item,
    ...stateMap[item.id],
  }));
}

const STATUS_BADGE: Record<
  CardStatus,
  { label: string; pill: string; dot: string; bar: string }
> = {
  pending: {
    label: "Pending",
    pill: "bg-subtle text-muted",
    dot: "bg-muted",
    bar: "bg-line-strong",
  },
  running: {
    label: "Running",
    pill: "bg-accent-soft text-accent",
    dot: "bg-accent animate-pulse",
    bar: "bg-accent",
  },
  waiting: {
    label: "Approval",
    pill: "bg-warning-soft text-warning",
    dot: "bg-warning",
    bar: "bg-warning",
  },
  done: {
    label: "Completed",
    pill: "bg-success-soft text-success",
    dot: "bg-success",
    bar: "bg-success",
  },
  failed: {
    label: "Stopped",
    pill: "bg-danger-soft text-danger",
    dot: "bg-danger",
    bar: "bg-danger",
  },
};

export function PipelineWorkflow({
  run = null,
  busy = false,
  datasetReady = false,
}: PipelineWorkflowProps) {
  const stages = buildWorkflowStages(run, busy, datasetReady);
  const completedCount = stages.filter((s) => s.status === "done").length;

  const summaryText = !run
    ? datasetReady
      ? "Dataset ready · 6 stages configured"
      : "6 stages · ready to launch"
    : run.status === "RELEASE_READY"
      ? "6 of 6 stages completed"
      : run.status === "WAITING_APPROVAL"
        ? `Paused at ${run.pending_approval?.stage ?? "review"} gate · ${completedCount}/6 complete`
        : run.status === "FAILED"
          ? "Pipeline stopped"
          : `${completedCount}/6 stages completed`;

  return (
    <section
      aria-label="Pipeline Workflow"
      className="rounded-2xl border border-line bg-surface p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)]"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-display text-sm font-semibold text-ink">Pipeline Workflow</h2>
        <span className="text-xs text-muted">{summaryText}</span>
      </div>

      {/* Responsive grid on mobile/tablet, horizontal flow with arrows on xl desktop */}
      <ol className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:flex xl:items-stretch xl:gap-2">
        {stages.map((stage, index) => {
          const Icon = stage.icon;
          const visual = STATUS_BADGE[stage.status];
          const isHighlight = stage.status === "waiting" || stage.status === "running";

          return (
            <li key={stage.id} className="flex min-w-0 flex-1 items-center gap-2">
              <div
                className={`flex h-full w-full flex-col justify-between rounded-xl border p-3.5 transition ${
                  isHighlight
                    ? "border-accent/40 bg-surface shadow-xs"
                    : "border-line bg-surface"
                }`}
              >
                <div className="flex items-start gap-2.5">
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-line bg-transparent text-ink-secondary">
                    <Icon className="h-4 w-4" aria-hidden="true" />
                  </div>
                  <div className="min-w-0">
                    <div className="truncate text-xs font-semibold text-ink">{stage.name}</div>
                    <div className="truncate text-[11px] text-muted">{stage.subtitle}</div>
                  </div>
                </div>

                <div className="mt-3">
                  <span
                    className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-medium ${visual.pill}`}
                  >
                    <span className={`h-1.5 w-1.5 rounded-full ${visual.dot}`} aria-hidden="true" />
                    {visual.label}
                  </span>
                </div>

                <div className="mt-3.5">
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="text-muted">Progress</span>
                    <span className="font-mono font-semibold text-ink">{stage.progress}%</span>
                  </div>
                  <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-subtle">
                    <div
                      className={`h-full rounded-full transition-all duration-300 ${visual.bar}`}
                      style={{ width: `${stage.progress}%` }}
                    />
                  </div>
                </div>
              </div>

              {index < stages.length - 1 && (
                <ArrowRight
                  className="hidden h-4 w-4 shrink-0 text-line-strong xl:block"
                  aria-hidden="true"
                />
              )}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
