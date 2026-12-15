import { ArrowRight, Trash2 } from "lucide-react";
import {
  formatShortDateTime,
  getStatusMeta,
} from "../lib/format";
import type { PipelineRunSummary } from "../types/api";

interface RecentPipelinesTableProps {
  runs: PipelineRunSummary[];
  title?: string;
  limit?: number;
  showViewAll?: boolean;
  onViewAll?: () => void;
  onSelectRun: (runId: string) => void;
  onRequestDeleteRun: (run: PipelineRunSummary) => void;
}

const PILL_STYLES: Record<string, { pill: string; dot: string }> = {
  neutral: { pill: "bg-subtle text-muted", dot: "bg-muted" },
  accent: { pill: "bg-accent-soft text-accent", dot: "bg-accent" },
  warning: { pill: "bg-warning-soft text-warning", dot: "bg-warning" },
  success: { pill: "bg-success-soft text-success", dot: "bg-success" },
  danger: { pill: "bg-danger-soft text-danger", dot: "bg-danger" },
};

export function RecentPipelinesTable({
  runs,
  title = "Recent Pipelines",
  limit,
  showViewAll = false,
  onViewAll,
  onSelectRun,
  onRequestDeleteRun,
}: RecentPipelinesTableProps) {
  const visibleRuns = typeof limit === "number" ? runs.slice(0, limit) : runs;

  return (
    <section className="rounded-2xl border border-line bg-surface shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
      <div className="flex items-center justify-between gap-2 border-b border-line px-5 py-4">
        <h2 className="font-display text-sm font-semibold text-ink">{title}</h2>
        {showViewAll && runs.length > (limit ?? 0) && onViewAll && (
          <button
            type="button"
            onClick={onViewAll}
            className="inline-flex items-center gap-1 text-xs font-medium text-accent transition hover:underline"
          >
            <span>View all</span>
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        )}
      </div>

      {visibleRuns.length === 0 ? (
        <div className="px-5 py-10 text-center">
          <p className="text-sm font-medium text-ink-secondary">No pipelines launched yet</p>
          <p className="mt-1 text-xs text-muted">
            Upload a CSV dataset above and describe your objective to start your first run.
          </p>
        </div>
      ) : (
        <>
          {/* Desktop / Tablet semantic table */}
          <div className="hidden overflow-x-auto md:block">
            <table className="w-full text-left text-xs">
              <caption className="sr-only">{title}</caption>
              <thead className="border-b border-line bg-canvas/60 text-[10px] font-semibold uppercase tracking-wider text-muted">
                <tr>
                  <th scope="col" className="px-5 py-3">
                    Pipeline
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Dataset
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Status
                  </th>
                  <th scope="col" className="px-4 py-3">
                    Date
                  </th>
                  <th scope="col" className="px-5 py-3 text-right">
                    Action
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {visibleRuns.map((run) => {
                  const meta = getStatusMeta(run.status);
                  const colors = PILL_STYLES[meta.tone] ?? PILL_STYLES.neutral;
                  return (
                    <tr
                      key={run.run_id}
                      className="transition hover:bg-canvas/70"
                    >
                      <td className="max-w-[300px] truncate px-5 py-3.5 font-medium">
                        <button
                          type="button"
                          onClick={() => onSelectRun(run.run_id)}
                          className="truncate text-left text-ink transition hover:text-accent hover:underline"
                        >
                          {run.title || run.objective}
                        </button>
                      </td>
                      <td className="max-w-[180px] truncate px-4 py-3.5 font-mono text-ink-secondary">
                        {run.dataset_name}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5">
                        <span
                          className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-medium ${colors.pill}`}
                        >
                          <span className={`h-1.5 w-1.5 rounded-full ${colors.dot}`} aria-hidden="true" />
                          {meta.label}
                        </span>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5 text-muted">
                        {formatShortDateTime(run.updated_at || run.created_at)}
                      </td>
                      <td className="whitespace-nowrap px-5 py-3.5 text-right">
                        <div className="inline-flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => onSelectRun(run.run_id)}
                            className="inline-flex items-center gap-1 font-medium text-accent transition hover:underline"
                          >
                            <span>View</span>
                            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                          </button>
                          <button
                            type="button"
                            onClick={() => onRequestDeleteRun(run)}
                            aria-label={`Delete pipeline ${run.title || run.objective}`}
                            className="flex h-7 w-7 items-center justify-center rounded-md text-muted transition hover:bg-danger-soft hover:text-danger"
                          >
                            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Mobile responsive card list */}
          <ul className="divide-y divide-line md:hidden">
            {visibleRuns.map((run) => {
              const meta = getStatusMeta(run.status);
              const colors = PILL_STYLES[meta.tone] ?? PILL_STYLES.neutral;
              return (
                <li key={run.run_id} className="p-4">
                  <div className="flex items-start justify-between gap-2">
                    <button
                      type="button"
                      onClick={() => onSelectRun(run.run_id)}
                      className="line-clamp-2 text-left text-sm font-medium text-ink hover:text-accent hover:underline"
                    >
                      {run.title || run.objective}
                    </button>
                    <span
                      className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-medium ${colors.pill}`}
                    >
                      <span className={`h-1.5 w-1.5 rounded-full ${colors.dot}`} aria-hidden="true" />
                      {meta.label}
                    </span>
                  </div>
                  <div className="mt-2 flex items-center justify-between gap-2 text-xs text-muted">
                    <span className="truncate font-mono">{run.dataset_name}</span>
                    <span className="shrink-0">{formatShortDateTime(run.updated_at)}</span>
                  </div>
                  <div className="mt-3 flex items-center justify-between">
                    <button
                      type="button"
                      onClick={() => onSelectRun(run.run_id)}
                      className="inline-flex items-center gap-1 text-xs font-medium text-accent"
                    >
                      <span>Open pipeline</span>
                      <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      onClick={() => onRequestDeleteRun(run)}
                      aria-label={`Delete pipeline ${run.title || run.objective}`}
                      className="rounded-md p-1.5 text-muted hover:bg-danger-soft hover:text-danger"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        </>
      )}
    </section>
  );
}
