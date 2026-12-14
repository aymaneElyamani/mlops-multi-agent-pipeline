import { useState } from "react";
import { ArrowRight, Box, Download, Loader2, PackageCheck } from "lucide-react";
import { api, ApiError } from "../lib/api";
import {
  datasetDisplayName,
  formatPipelineCode,
  formatShortDateTime,
} from "../lib/format";
import type { PipelineRunSummary } from "../types/api";

interface ModelsViewProps {
  runs: PipelineRunSummary[];
  onSelectRun: (runId: string) => void;
  onNewPipeline: () => void;
  onError: (message: string) => void;
}

export function ModelsView({
  runs,
  onSelectRun,
  onNewPipeline,
  onError,
}: ModelsViewProps) {
  const [downloadingId, setDownloadingId] = useState<string | null>(null);
  const readyRuns = runs.filter((r) => r.status === "RELEASE_READY");

  async function handleQuickDownload(runId: string) {
    setDownloadingId(runId);
    try {
      await api.downloadArtifact(
        `/pipeline/runs/${encodeURIComponent(runId)}/artifacts/release/v1.0.0/pipeline.joblib`,
        `pipeline-${runId.slice(0, 6)}.joblib`
      );
    } catch (err) {
      onError(err instanceof ApiError ? err.message : "Could not download pipeline.joblib.");
    } finally {
      setDownloadingId(null);
    }
  }

  return (
    <div className="mx-auto w-full max-w-6xl space-y-6 px-4 py-6 sm:px-6 lg:px-8">
      <div>
        <h1 className="font-display text-2xl font-bold tracking-tight text-ink">
          Models
        </h1>
        <p className="mt-1 text-sm text-muted">
          Verified end-to-end scikit-learn pipelines ready to download and run locally.
        </p>
      </div>

      {readyRuns.length === 0 ? (
        <section className="rounded-2xl border border-line bg-surface px-6 py-12 text-center shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl border border-line bg-transparent text-ink-secondary">
            <Box className="h-6 w-6" aria-hidden="true" />
          </div>
          <h2 className="mt-4 font-display text-base font-semibold text-ink">
            No released models yet
          </h2>
          <p className="mx-auto mt-1 max-w-md text-xs text-muted">
            Once you approve a pipeline through Data, Training, QA, and Release, its verified
            pipeline.joblib artifact will appear here.
          </p>
          <button
            type="button"
            onClick={onNewPipeline}
            className="mt-5 inline-flex items-center gap-2 rounded-xl bg-accent px-4 py-2 text-xs font-semibold text-accent-ink transition hover:bg-accent-hover"
          >
            <span>Launch a pipeline</span>
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </section>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {readyRuns.map((run) => {
            const isBusy = downloadingId === run.run_id;
            return (
              <article
                key={run.run_id}
                className="flex flex-col justify-between rounded-2xl border border-line bg-surface p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)]"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-semibold text-accent">
                      {formatPipelineCode(run.run_id)}
                    </span>
                    <span className="inline-flex items-center gap-1 rounded-full bg-success-soft px-2.5 py-0.5 text-[11px] font-medium text-success">
                      <PackageCheck className="h-3 w-3" aria-hidden="true" />
                      v1.0.0
                    </span>
                  </div>

                  <h2 className="mt-2.5 line-clamp-2 font-display text-sm font-semibold text-ink">
                    {run.title || run.objective}
                  </h2>

                  <dl className="mt-3 space-y-1.5 text-xs">
                    <div className="flex justify-between gap-2">
                      <dt className="text-muted">Dataset</dt>
                      <dd className="truncate font-mono text-ink">
                        {datasetDisplayName(run.dataset_ref)}
                      </dd>
                    </div>
                    {run.task_type && (
                      <div className="flex justify-between gap-2">
                        <dt className="text-muted">Task</dt>
                        <dd className="capitalize text-ink">{run.task_type}</dd>
                      </div>
                    )}
                    {run.target && (
                      <div className="flex justify-between gap-2">
                        <dt className="text-muted">Target</dt>
                        <dd className="font-mono text-ink">{run.target}</dd>
                      </div>
                    )}
                    <div className="flex justify-between gap-2">
                      <dt className="text-muted">Released</dt>
                      <dd className="text-muted">{formatShortDateTime(run.updated_at)}</dd>
                    </div>
                  </dl>
                </div>

                <div className="mt-5 flex items-center gap-2 border-t border-line pt-4">
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => void handleQuickDownload(run.run_id)}
                    className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-accent px-3 py-2 text-xs font-semibold text-accent-ink transition hover:bg-accent-hover disabled:opacity-60"
                  >
                    {isBusy ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    ) : (
                      <Download className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    <span>{isBusy ? "Downloading..." : "pipeline.joblib"}</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => onSelectRun(run.run_id)}
                    className="inline-flex items-center gap-1 rounded-xl border border-line bg-surface px-3 py-2 text-xs font-medium text-ink transition hover:bg-subtle"
                  >
                    <span>Details</span>
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
