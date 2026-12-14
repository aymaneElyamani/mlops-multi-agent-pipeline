import { useEffect, useRef, useState, type DragEvent, type FormEvent } from "react";
import {
  FileSpreadsheet,
  Loader2,
  Play,
  Upload,
  X,
} from "lucide-react";
import { formatBytes } from "../lib/format";
import type { Dataset, PipelineRunSummary } from "../types/api";
import { PipelineWorkflow } from "./PipelineWorkflow";
import { RecentPipelinesTable } from "./RecentPipelinesTable";

interface NewPipelineViewProps {
  datasets: Dataset[];
  runs: PipelineRunSummary[];
  initialDatasetId: string | null;
  uploadingDataset: boolean;
  startingRun: boolean;
  onUploadDataset: (file: File) => Promise<Dataset | null>;
  onStartRun: (payload: { dataset_id: string; objective: string; title?: string }) => Promise<void>;
  onSelectRun: (runId: string) => void;
  onRequestDeleteRun: (run: PipelineRunSummary) => void;
  onViewAllPipelines: () => void;
}

const EXAMPLE_OBJECTIVES = [
  "I want to predict median_house_value using housing and location features.",
  "Classify customer churn (Yes or No) using historical customer billing data.",
  "Predict diamond price based on carat, cut, color, clarity, and dimensions.",
];

export function NewPipelineView({
  datasets,
  runs,
  initialDatasetId,
  uploadingDataset,
  startingRun,
  onUploadDataset,
  onStartRun,
  onSelectRun,
  onRequestDeleteRun,
  onViewAllPipelines,
}: NewPipelineViewProps) {
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>(
    initialDatasetId ?? datasets[0]?.id ?? ""
  );
  const [objective, setObjective] = useState("");
  const [dragging, setDragging] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (initialDatasetId) {
      setSelectedDatasetId(initialDatasetId);
    } else if (!selectedDatasetId && datasets.length > 0) {
      setSelectedDatasetId(datasets[0].id);
    }
  }, [initialDatasetId, datasets, selectedDatasetId]);

  const selectedDataset = datasets.find((d) => d.id === selectedDatasetId) ?? null;

  async function handleFile(file: File | undefined) {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".csv")) {
      setLocalError("Only CSV files are currently supported.");
      return;
    }
    setLocalError(null);
    const uploaded = await onUploadDataset(file);
    if (uploaded) {
      setSelectedDatasetId(uploaded.id);
    }
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    void handleFile(event.dataTransfer.files?.[0]);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLocalError(null);

    if (!selectedDatasetId) {
      setLocalError("Upload or select a CSV dataset before launching the pipeline.");
      return;
    }
    if (!objective.trim()) {
      setLocalError("Describe your prediction goal so the Data Agent can identify the target.");
      return;
    }

    await onStartRun({
      dataset_id: selectedDatasetId,
      objective: objective.trim(),
    });
  }

  return (
    <div className="mx-auto w-full max-w-6xl space-y-6 px-4 py-6 sm:px-6 lg:px-8">
      {/* Page heading */}
      <div>
        <h1 className="font-display text-2xl font-bold tracking-tight text-ink">
          New ML Pipeline
        </h1>
        <p className="mt-1 text-sm text-muted">
          Submit a dataset and describe your goal. Specialized agents will handle the ML workflow
          with human approval gates.
        </p>
      </div>

      {/* Main split Launch Card */}
      <form
        onSubmit={handleSubmit}
        className="rounded-2xl border border-line bg-surface p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)] sm:p-6"
      >
        <div className="grid gap-6 lg:grid-cols-2">
          {/* Left: Upload Dataset */}
          <div className="flex flex-col">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-ink">Upload Dataset</span>
              {datasets.length > 1 && (
                <label className="flex items-center gap-1.5 text-xs text-muted">
                  <span className="sr-only">Choose existing dataset</span>
                  <select
                    aria-label="Choose existing dataset"
                    value={selectedDatasetId}
                    onChange={(e) => setSelectedDatasetId(e.target.value)}
                    className="max-w-[190px] rounded-lg border border-line bg-canvas px-2 py-1 text-xs text-ink focus:border-accent"
                  >
                    <option value="">Saved in MinIO...</option>
                    {datasets.map((ds) => (
                      <option key={ds.id} value={ds.id}>
                        {ds.filename}
                      </option>
                    ))}
                  </select>
                </label>
              )}
            </div>

            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={handleDrop}
              className={`mt-2.5 flex flex-1 flex-col items-center justify-center rounded-xl border-2 border-dashed px-4 py-7 text-center transition ${
                dragging
                  ? "border-accent bg-accent-soft"
                  : "border-line-strong bg-canvas hover:border-accent/60"
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".csv,text/csv"
                className="sr-only"
                onChange={(e) => {
                  void handleFile(e.target.files?.[0]);
                  e.target.value = "";
                }}
              />

              <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-line bg-transparent text-ink-secondary">
                {uploadingDataset ? (
                  <Loader2 className="h-5 w-5 animate-spin" aria-hidden="true" />
                ) : (
                  <Upload className="h-5 w-5" aria-hidden="true" />
                )}
              </div>

              <p className="mt-3 text-sm font-semibold text-ink">
                {uploadingDataset ? "Uploading to MinIO..." : "Drop your dataset here"}
              </p>

              <div className="mt-2 flex items-center gap-2 text-xs text-muted">
                <span>or</span>
                <button
                  type="button"
                  disabled={uploadingDataset}
                  onClick={() => fileInputRef.current?.click()}
                  className="rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-semibold text-ink shadow-2xs transition hover:bg-subtle disabled:opacity-60"
                >
                  Browse Files
                </button>
              </div>

              <p className="mt-2.5 text-[11px] text-muted">
                CSV with header row · Stored automatically in MinIO
              </p>
            </div>

            {/* Selected CSV file pill */}
            {selectedDataset && (
              <div className="mt-3 flex items-center justify-between gap-3 rounded-xl border border-line bg-canvas px-3.5 py-2.5">
                <div className="flex min-w-0 items-center gap-3">
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-line bg-transparent text-ink-secondary">
                    <FileSpreadsheet className="h-4 w-4" aria-hidden="true" />
                  </div>
                  <div className="min-w-0">
                    <div className="truncate text-xs font-semibold text-ink">
                      {selectedDataset.filename}
                    </div>
                    <div className="text-[11px] text-muted">
                      {formatBytes(selectedDataset.size_bytes)} · Ready to launch
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setSelectedDatasetId("")}
                  aria-label="Clear selected dataset"
                  className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-muted transition hover:bg-subtle hover:text-ink"
                >
                  <X className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            )}
          </div>

          {/* Right: Describe Your Objective */}
          <div className="flex flex-col">
            <label htmlFor="pipeline-objective" className="text-xs font-semibold text-ink">
              Describe Your Objective
            </label>

            <div className="mt-2.5 flex flex-1 flex-col rounded-xl border border-line bg-surface transition focus-within:border-accent">
              <textarea
                id="pipeline-objective"
                rows={4}
                required
                value={objective}
                onChange={(e) => setObjective(e.target.value)}
                placeholder="Describe what you want to achieve with your dataset..."
                className="w-full flex-1 resize-none rounded-t-xl bg-transparent px-4 py-3 text-sm text-ink placeholder:text-muted focus:outline-none"
              />

              <div className="border-t border-line bg-canvas/50 px-4 py-3 rounded-b-xl">
                <div className="text-[10px] font-semibold uppercase tracking-wider text-muted">
                  Example
                </div>
                <div className="mt-1.5 flex flex-col gap-1.5">
                  {EXAMPLE_OBJECTIVES.map((sample) => (
                    <button
                      key={sample}
                      type="button"
                      onClick={() => setObjective(sample)}
                      className="text-left text-xs text-ink-secondary transition hover:text-accent"
                    >
                      {sample}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>

        {localError && (
          <div
            role="alert"
            className="mt-4 rounded-xl border border-danger/30 bg-danger-soft px-4 py-2.5 text-xs font-medium text-danger"
          >
            {localError}
          </div>
        )}

        {/* Footer action bar */}
        <div className="mt-5 flex flex-col-reverse items-stretch justify-between gap-3 border-t border-line pt-4 sm:flex-row sm:items-center">
          <p className="text-xs text-muted">
            Your data stays private and is versioned automatically.
          </p>
          <button
            type="submit"
            disabled={startingRun || uploadingDataset || !selectedDatasetId}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-accent px-5 py-2.5 text-sm font-semibold text-accent-ink shadow-xs transition hover:bg-accent-hover disabled:opacity-60"
          >
            {startingRun ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Launching Pipeline...</span>
              </>
            ) : (
              <>
                <Play className="h-3.5 w-3.5 fill-current" aria-hidden="true" />
                <span>Launch Pipeline</span>
              </>
            )}
          </button>
        </div>
      </form>

      {/* 6-Stage Pipeline Workflow strip */}
      <PipelineWorkflow busy={startingRun} datasetReady={Boolean(selectedDataset)} />

      {/* Recent Pipelines Table */}
      <RecentPipelinesTable
        runs={runs}
        limit={5}
        showViewAll={runs.length > 5}
        onViewAll={onViewAllPipelines}
        onSelectRun={onSelectRun}
        onRequestDeleteRun={onRequestDeleteRun}
      />
    </div>
  );
}
