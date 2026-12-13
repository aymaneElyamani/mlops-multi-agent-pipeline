import { Check, CircleAlert, Clock, Loader2 } from "lucide-react";
import type { PipelineRunResponse } from "../types/api";

interface StageRailProps {
  run: PipelineRunResponse;
  busy?: boolean;
}

type StepState = "done" | "waiting" | "active" | "failed" | "pending";

interface StageDefinition {
  id: "data" | "training" | "qa" | "release";
  index: string;
  label: string;
  state: StepState;
}

function resolveStageStates(run: PipelineRunResponse, busy: boolean): StageDefinition[] {
  const stageOrder: Array<{ id: StageDefinition["id"]; index: string; label: string }> = [
    { id: "data", index: "01", label: "Data" },
    { id: "training", index: "02", label: "Training" },
    { id: "qa", index: "03", label: "QA" },
    { id: "release", index: "04", label: "Release" },
  ];

  const pendingStage = run.pending_approval?.stage;
  const approvedStages = new Set(
    run.approvals
      .filter((a) => a.decision === "approve" || a.decision === "edit")
      .map((a) => a.stage)
  );

  let currentIdx = 0;
  if (run.status === "RELEASE_READY") {
    return stageOrder.map((s) => ({ ...s, state: "done" }));
  }

  if (pendingStage === "data") currentIdx = 0;
  else if (pendingStage === "training") currentIdx = 1;
  else if (pendingStage === "release") currentIdx = 3;
  else if (run.status === "QA_PASSED" || run.release_status === "REJECTED") currentIdx = 3;
  else if (run.status === "QA_MODEL_SELECTED" || run.qa_results_ref) currentIdx = 2;
  else if (run.status === "MODELS_TRAINED" || run.status === "MODELS_EVALUATED") currentIdx = 1;
  else if (run.status === "DATA_READY") currentIdx = 1;
  else if (approvedStages.has("training")) currentIdx = 2;
  else if (approvedStages.has("data")) currentIdx = 1;

  return stageOrder.map((stage, idx) => {
    if (idx < currentIdx) {
      return { ...stage, state: "done" };
    }
    if (idx === currentIdx) {
      if (run.status === "FAILED" || run.release_status === "REJECTED") {
        return { ...stage, state: "failed" };
      }
      if (busy) {
        return { ...stage, state: "active" };
      }
      if (run.status === "WAITING_APPROVAL" && pendingStage === stage.id) {
        return { ...stage, state: "waiting" };
      }
      return { ...stage, state: "active" };
    }
    return { ...stage, state: "pending" };
  });
}

export function StageRail({ run, busy = false }: StageRailProps) {
  const stages = resolveStageStates(run, busy);

  return (
    <ol
      aria-label="Pipeline stages"
      className="grid grid-cols-2 gap-2 sm:grid-cols-4 sm:gap-3"
    >
      {stages.map((stage) => {
        const cardStyle =
          stage.state === "done"
            ? "border-success/30 bg-success-soft/50 text-ink"
            : stage.state === "waiting"
              ? "border-warning/50 bg-warning-soft text-ink"
              : stage.state === "active"
                ? "border-accent/50 bg-accent-soft text-ink"
                : stage.state === "failed"
                  ? "border-danger/40 bg-danger-soft text-ink"
                  : "border-line bg-canvas text-muted";

        const badge =
          stage.state === "done" ? (
            <span className="flex h-5 w-5 items-center justify-center rounded-full bg-success text-white">
              <Check className="h-3 w-3" aria-hidden="true" />
            </span>
          ) : stage.state === "waiting" ? (
            <span className="flex h-5 w-5 items-center justify-center rounded-full bg-warning text-white">
              <Clock className="h-3 w-3" aria-hidden="true" />
            </span>
          ) : stage.state === "active" ? (
            <span className="flex h-5 w-5 items-center justify-center rounded-full bg-accent text-accent-ink">
              <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" />
            </span>
          ) : stage.state === "failed" ? (
            <span className="flex h-5 w-5 items-center justify-center rounded-full bg-danger text-white">
              <CircleAlert className="h-3 w-3" aria-hidden="true" />
            </span>
          ) : (
            <span className="flex h-5 w-5 items-center justify-center rounded-full border border-line-strong font-mono text-[10px] text-muted">
              {stage.index}
            </span>
          );

        const stateLabel =
          stage.state === "done"
            ? "Completed"
            : stage.state === "waiting"
              ? "Awaiting review"
              : stage.state === "active"
                ? "In progress"
                : stage.state === "failed"
                  ? "Stopped"
                  : "Pending";

        return (
          <li
            key={stage.id}
            aria-current={stage.state === "waiting" || stage.state === "active" ? "step" : undefined}
            className={`flex items-center gap-2.5 rounded-xl border px-3 py-2.5 transition ${cardStyle}`}
          >
            {badge}
            <div className="min-w-0">
              <div className="truncate text-xs font-semibold leading-tight">{stage.label}</div>
              <div className="mt-0.5 truncate text-[11px] opacity-80">{stateLabel}</div>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
