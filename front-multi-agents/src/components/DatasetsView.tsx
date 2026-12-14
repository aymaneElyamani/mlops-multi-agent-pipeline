import { useRef, useState, type DragEvent } from "react";
import { FileSpreadsheet, Loader2, Play, Trash2, Upload } from "lucide-react";
import { formatBytes, formatShortDateTime } from "../lib/format";
import type { Dataset } from "../types/api";

interface DatasetsViewProps {
  datasets: Dataset[];
  uploadingDataset: boolean;
  onUploadDataset: (file: File) => Promise<Dataset | null>;
  onLaunchWithDataset: (datasetId: string) => void;
  onRequestDeleteDataset: (dataset: Dataset) => void;
}

export function DatasetsView({
  datasets,
  uploadingDataset,
  onUploadDataset,
  onLaunchWithDataset,
  onRequestDeleteDataset,
}: DatasetsViewProps) {
  const [dragging, setDragging] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  async function handleFile(file: File | undefined) {
    if (!file) return;
    await onUploadDataset(file);
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    void handleFile(event.dataTransfer.files?.[0]);
  }

  return (
    <div className="mx-auto w-full max-w-6xl space-y-6 px-4 py-6 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold tracking-tight text-ink">
            Datasets
          </h1>
          <p className="mt-1 text-sm text-muted">
            Manage CSV datasets stored in MinIO and launch new ML pipelines directly from them.
          </p>
        </div>

        <div>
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
          <button
            type="button"
            disabled={uploadingDataset}
            onClick={() => fileInputRef.current?.click()}
            className="inline-flex items-center gap-2 rounded-xl bg-accent px-4 py-2.5 text-sm font-semibold text-accent-ink shadow-xs transition hover:bg-accent-hover disabled:opacity-60"
          >
            {uploadingDataset ? (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <Upload className="h-4 w-4" aria-hidden="true" />
            )}
            <span>{uploadingDataset ? "Uploading..." : "Upload CSV"}</span>
          </button>
        </div>
      </div>

      {/* Dropzone banner */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        className={`flex flex-col items-center justify-center rounded-2xl border-2 border-dashed px-4 py-7 text-center transition ${
          dragging
            ? "border-accent bg-accent-soft"
            : "border-line-strong bg-surface hover:border-accent/60"
        }`}
      >
        <p className="text-sm font-medium text-ink">
          Drag and drop a CSV file here to upload it to MinIO
        </p>
        <p className="mt-1 text-xs text-muted">
          Datasets remain private to your account and can be reused across multiple pipelines.
        </p>
      </div>

      {/* Dataset List */}
      <section className="rounded-2xl border border-line bg-surface shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
        <div className="border-b border-line px-5 py-4">
          <h2 className="font-display text-sm font-semibold text-ink">
            Uploaded Datasets ({datasets.length})
          </h2>
        </div>

        {datasets.length === 0 ? (
          <div className="px-5 py-10 text-center">
            <p className="text-sm font-medium text-ink-secondary">No datasets uploaded yet</p>
            <p className="mt-1 text-xs text-muted">
              Click Upload CSV above to store your first dataset in MinIO.
            </p>
          </div>
        ) : (
          <ul className="divide-y divide-line">
            {datasets.map((ds) => (
              <li
                key={ds.id}
                className="flex flex-col justify-between gap-3 px-5 py-4 transition hover:bg-canvas/60 sm:flex-row sm:items-center"
              >
                <div className="flex min-w-0 items-center gap-3">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-line bg-transparent text-ink-secondary">
                    <FileSpreadsheet className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <div className="min-w-0">
                    <div className="truncate text-sm font-semibold text-ink">{ds.filename}</div>
                    <div className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-0.5 text-xs text-muted">
                      <span>{formatBytes(ds.size_bytes)}</span>
                      <span>{formatShortDateTime(ds.created_at)}</span>
                      <span className="hidden truncate font-mono text-[11px] sm:inline">
                        {ds.dataset_ref}
                      </span>
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-2 self-end sm:self-center">
                  <button
                    type="button"
                    onClick={() => onLaunchWithDataset(ds.id)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-semibold text-accent transition hover:border-accent/40 hover:bg-accent-soft"
                  >
                    <Play className="h-3 w-3 fill-current" aria-hidden="true" />
                    <span>Use in pipeline</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => onRequestDeleteDataset(ds)}
                    aria-label={`Delete dataset ${ds.filename}`}
                    className="flex h-8 w-8 items-center justify-center rounded-lg text-muted transition hover:bg-danger-soft hover:text-danger"
                  >
                    <Trash2 className="h-4 w-4" aria-hidden="true" />
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
