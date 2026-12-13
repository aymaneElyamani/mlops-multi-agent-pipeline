import { useEffect, useRef, useState, type DragEvent, type FormEvent } from "react";
import {
  ArrowRight,
  CheckCircle2,
  FileSpreadsheet,
  Loader2,
  Sparkles,
  UploadCloud,
} from "lucide-react";
import { formatBytes } from "../lib/format";
import type { Dataset } from "../types/api";

interface NewPipelineViewProps {
  datasets: Dataset[];
  initialDatasetId: string | null;
  uploadingDataset: boolean;
  startingRun: boolean;
  onUploadDataset: (file: File) => Promise<Dataset | null>;
  onStartRun: (payload: { dataset_id: string; objective: string; title?: string }) => Promise<void>;
}

const EXAMPLE_OBJECTIVES = [
  "Predict the house price from surface, rooms, and city.",
  "Classify customer churn based on subscription and usage metrics.",
  "Predict monthly sales revenue using marketing and store features.",
];

export function NewPipelineView({
  datasets,
  initialDatasetId,
  uploadingDataset,
  startingRun,
  onUploadDataset,
  onStartRun,
}: NewPipelineViewProps) {
  const [selectedDatasetId, setSelectedDatasetId] = useState<string>(
    initialDatasetId ?? datasets[0]?.id ?? ""
  );
  const [objective, setObjective] = useState("");
  const [title, setTitle] = useState("");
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

  async function handleFile(file: File | undefined) {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".csv")) {
      setLocalError("Only CSV files are supported.");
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
      setLocalError("Upload or select a CSV dataset first.");
      return;
    }
    if (!objective.trim()) {
      setLocalError("Describe the prediction objective so the Data Agent knows the target.");
      return;
    }

    await onStartRun({
      dataset_id: selectedDatasetId,
      objective: objective.trim(),
      title: title.trim() || undefined,
    });
  }

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col px-4 py-8 sm:px-6 sm:py-12">
      <div className="mb-8">
        <div className="inline-flex items-center gap-1.5 rounded-full border border-line bg-surface px-3 py-1 text-xs font-medium text-ink-secondary">
          <Sparkles className="h-3.5 w-3.5 text-accent" aria-hidden="true" />
          New Pipeline Conversation
        </div>
        <h1 className="mt-3 font-display text-2xl font-bold text-ink sm:text-3xl">
          Start a supervised ML pipeline
        </h1>
        <p className="mt-1.5 text-sm text-ink-secondary">
          Upload a CSV dataset to MinIO, describe your target objective, and approve each agent
          decision step by step.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6">
        {/* Step 1: Dataset Upload & Selection */}
        <section className="rounded-2xl border border-line bg-surface p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-ink">1. Choose a CSV dataset</h2>
            <span className="text-xs text-muted">Stored securely in MinIO</span>
          </div>

          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
            className={`mt-3 flex flex-col items-center justify-center rounded-xl border border-dashed px-4 py-7 text-center transition ${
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
            {uploadingDataset ? (
              <Loader2 className="h-6 w-6 animate-spin text-accent" aria-hidden="true" />
            ) : (
              <UploadCloud className="h-6 w-6 text-muted" aria-hidden="true" />
            )}
            <p className="mt-2 text-sm font-medium text-ink">
              {uploadingDataset ? "Uploading dataset..." : "Drop a CSV file here, or browse"}
            </p>
            <p className="mt-0.5 text-xs text-muted">
              Standard comma-separated CSV with header row
            </p>
            <button
              type="button"
              disabled={uploadingDataset}
              onClick={() => fileInputRef.current?.click()}
              className="mt-3 rounded-lg border border-line bg-surface px-3.5 py-1.5 text-xs font-medium text-ink transition hover:bg-subtle disabled:opacity-60"
            >
              Browse files
            </button>
          </div>

          {datasets.length > 0 && (
            <div className="mt-4">
              <div className="text-xs font-medium text-muted">Or use an uploaded dataset</div>
              <div className="mt-2 grid gap-2 sm:grid-cols-2">
                {datasets.map((ds) => {
                  const selected = ds.id === selectedDatasetId;
                  return (
                    <button
                      key={ds.id}
                      type="button"
                      onClick={() => setSelectedDatasetId(ds.id)}
                      aria-pressed={selected}
                      className={`flex items-center justify-between gap-2.5 rounded-xl border px-3.5 py-2.5 text-left transition ${
                        selected
                          ? "border-accent bg-accent-soft text-ink"
                          : "border-line bg-canvas text-ink-secondary hover:border-line-strong hover:bg-subtle"
                      }`}
                    >
                      <div className="flex min-w-0 items-center gap-2.5">
                        <FileSpreadsheet
                          className={`h-4 w-4 shrink-0 ${selected ? "text-accent" : "text-muted"}`}
                          aria-hidden="true"
                        />
                        <div className="min-w-0">
                          <div className="truncate text-xs font-semibold text-ink">
                            {ds.filename}
                          </div>
                          <div className="text-[11px] text-muted">
                            {formatBytes(ds.size_bytes)}
                          </div>
                        </div>
                      </div>
                      {selected && (
                        <CheckCircle2
                          className="h-4 w-4 shrink-0 text-accent"
                          aria-hidden="true"
                        />
                      )}
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </section>

        {/* Step 2: Objective & Title */}
        <section className="rounded-2xl border border-line bg-surface p-5 shadow-xs space-y-4">
          <h2 className="text-sm font-semibold text-ink">2. Describe your prediction goal</h2>

          <div>
            <label htmlFor="pipeline-objective" className="block text-xs font-medium text-ink">
              Objective
            </label>
            <textarea
              id="pipeline-objective"
              rows={3}
              required
              value={objective}
              onChange={(e) => setObjective(e.target.value)}
              placeholder="Example: Predict the price of a house using surface, rooms, and city."
              className="mt-1.5 w-full rounded-xl border border-line bg-canvas p-3 text-sm text-ink transition focus:border-accent"
            />
            <div className="mt-2 flex flex-wrap gap-1.5">
              {EXAMPLE_OBJECTIVES.map((sample) => (
                <button
                  key={sample}
                  type="button"
                  onClick={() => setObjective(sample)}
                  className="rounded-full border border-line bg-canvas px-2.5 py-1 text-[11px] text-muted transition hover:border-accent/50 hover:text-ink"
                >
                  {sample}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label htmlFor="pipeline-title" className="block text-xs font-medium text-ink">
              Conversation title <span className="font-normal text-muted">(optional)</span>
            </label>
            <input
              id="pipeline-title"
              type="text"
              maxLength={160}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="House Price Regression v1"
              className="mt-1.5 w-full rounded-xl border border-line bg-canvas px-3.5 py-2 text-sm text-ink transition focus:border-accent"
            />
          </div>
        </section>

        {localError && (
          <div
            role="alert"
            className="rounded-xl border border-danger/30 bg-danger-soft px-4 py-3 text-xs font-medium text-danger"
          >
            {localError}
          </div>
        )}

        <div className="flex items-center justify-end gap-3">
          <button
            type="submit"
            disabled={startingRun || uploadingDataset || !selectedDatasetId}
            className="inline-flex items-center gap-2 rounded-xl bg-accent px-5 py-2.5 text-sm font-medium text-accent-ink transition hover:bg-accent-hover disabled:opacity-60"
          >
            {startingRun ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Analyzing dataset...</span>
              </>
            ) : (
              <>
                <span>Start pipeline</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </>
            )}
          </button>
        </div>
      </form>
    </div>
  );
}
