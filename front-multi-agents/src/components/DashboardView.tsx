import {
  Box,
  Clock,
  Database,
  GitBranch,
  Play,
} from "lucide-react";
import type { Dataset, PipelineRunSummary } from "../types/api";
import { RecentPipelinesTable } from "./RecentPipelinesTable";

interface DashboardViewProps {
  runs: PipelineRunSummary[];
  datasets: Dataset[];
  onNewPipeline: () => void;
  onSelectRun: (runId: string) => void;
  onRequestDeleteRun: (run: PipelineRunSummary) => void;
}

export function DashboardView({
  runs,
  datasets,
  onNewPipeline,
  onSelectRun,
  onRequestDeleteRun,
}: DashboardViewProps) {
  const waitingCount = runs.filter((r) => r.status === "WAITING_APPROVAL").length;
  const readyCount = runs.filter((r) => r.status === "RELEASE_READY").length;

  const stats = [
    {
      label: "Total Pipelines",
      value: runs.length,
      icon: GitBranch,
    },
    {
      label: "Awaiting Approval",
      value: waitingCount,
      icon: Clock,
    },
    {
      label: "Verified Models",
      value: readyCount,
      icon: Box,
    },
    {
      label: "Datasets in MinIO",
      value: datasets.length,
      icon: Database,
    },
  ];

  return (
    <div className="mx-auto w-full max-w-6xl space-y-6 px-4 py-6 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold tracking-tight text-ink">
            Dashboard
          </h1>
          <p className="mt-1 text-sm text-muted">
            Overview of your ML pipelines, pending human reviews, and packaged models.
          </p>
        </div>

        <button
          type="button"
          onClick={onNewPipeline}
          className="inline-flex items-center gap-2 rounded-xl bg-accent px-4 py-2.5 text-sm font-semibold text-accent-ink shadow-xs transition hover:bg-accent-hover"
        >
          <Play className="h-3.5 w-3.5 fill-current" aria-hidden="true" />
          <span>New ML Pipeline</span>
        </button>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {stats.map((stat) => {
          const Icon = stat.icon;
          return (
            <div
              key={stat.label}
              className="rounded-2xl border border-line bg-surface p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)]"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-muted">{stat.label}</span>
                <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-transparent text-ink-secondary">
                  <Icon className="h-4 w-4" aria-hidden="true" />
                </span>
              </div>
              <div className="mt-3 font-display text-2xl font-bold text-ink">
                {stat.value}
              </div>
            </div>
          );
        })}
      </div>

      {/* All Pipelines Table */}
      <RecentPipelinesTable
        runs={runs}
        title="All Pipelines"
        onSelectRun={onSelectRun}
        onRequestDeleteRun={onRequestDeleteRun}
      />
    </div>
  );
}
