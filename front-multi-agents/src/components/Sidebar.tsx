import { useRef, useState } from "react";
import {
  Database,
  FileSpreadsheet,
  Layers,
  LogOut,
  MessageSquare,
  Moon,
  Plus,
  Sun,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { formatBytes, formatRelativeTime, getStatusMeta } from "../lib/format";
import type { ResolvedTheme } from "../lib/theme";
import type { Dataset, PipelineRunSummary, User } from "../types/api";

interface SidebarProps {
  user: User;
  runs: PipelineRunSummary[];
  datasets: Dataset[];
  activeRunId: string | null;
  theme: ResolvedTheme;
  mobileOpen: boolean;
  uploadingDataset: boolean;
  onCloseMobile: () => void;
  onNewPipeline: (datasetId?: string) => void;
  onSelectRun: (runId: string) => void;
  onRequestDeleteRun: (run: PipelineRunSummary) => void;
  onUploadDataset: (file: File) => void;
  onRequestDeleteDataset: (dataset: Dataset) => void;
  onToggleTheme: () => void;
  onLogout: () => void;
}

const DOT_CLASSES: Record<string, string> = {
  neutral: "bg-muted",
  accent: "bg-accent",
  warning: "bg-warning",
  success: "bg-success",
  danger: "bg-danger",
};

export function Sidebar({
  user,
  runs,
  datasets,
  activeRunId,
  theme,
  mobileOpen,
  uploadingDataset,
  onCloseMobile,
  onNewPipeline,
  onSelectRun,
  onRequestDeleteRun,
  onUploadDataset,
  onRequestDeleteDataset,
  onToggleTheme,
  onLogout,
}: SidebarProps) {
  const [tab, setTab] = useState<"conversations" | "datasets">("conversations");
  const fileInputRef = useRef<HTMLInputElement>(null);

  function handleFilePicked(files: FileList | null) {
    const file = files?.[0];
    if (file) {
      onUploadDataset(file);
    }
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  }

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/40 lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      <aside
        aria-label="Workspace navigation"
        className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col border-r border-line bg-surface transition-transform lg:static lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {/* Brand header */}
        <div className="flex items-center justify-between border-b border-line px-4 py-3.5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent text-accent-ink">
              <Layers className="h-4 w-4" aria-hidden="true" />
            </div>
            <div>
              <div className="font-display text-sm font-bold leading-none text-ink">
                MLOps Studio
              </div>
              <div className="mt-0.5 text-[11px] text-muted">Multi-Agent Pipeline</div>
            </div>
          </div>
          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close sidebar"
            className="flex h-8 w-8 items-center justify-center rounded-lg text-muted hover:bg-subtle hover:text-ink lg:hidden"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        {/* New Pipeline CTA */}
        <div className="p-3">
          <button
            type="button"
            onClick={() => {
              onNewPipeline();
              onCloseMobile();
            }}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-accent px-3.5 py-2.5 text-sm font-medium text-accent-ink transition hover:bg-accent-hover"
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            <span>New pipeline</span>
          </button>
        </div>

        {/* Section switcher: Conversations / Datasets */}
        <div className="px-3 pb-2">
          <div className="grid grid-cols-2 rounded-lg bg-subtle p-1" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={tab === "conversations"}
              onClick={() => setTab("conversations")}
              className={`flex items-center justify-center gap-1.5 rounded-md py-1.5 text-xs font-medium transition ${
                tab === "conversations"
                  ? "bg-surface text-ink shadow-xs"
                  : "text-muted hover:text-ink"
              }`}
            >
              <MessageSquare className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Pipelines</span>
              <span className="font-mono text-[10px] text-muted">{runs.length}</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={tab === "datasets"}
              onClick={() => setTab("datasets")}
              className={`flex items-center justify-center gap-1.5 rounded-md py-1.5 text-xs font-medium transition ${
                tab === "datasets"
                  ? "bg-surface text-ink shadow-xs"
                  : "text-muted hover:text-ink"
              }`}
            >
              <Database className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Datasets</span>
              <span className="font-mono text-[10px] text-muted">{datasets.length}</span>
            </button>
          </div>
        </div>

        {/* Scrollable list */}
        <nav aria-label={tab === "conversations" ? "Pipeline conversations" : "Uploaded datasets"} className="flex-1 overflow-y-auto px-2 pb-3">
          {tab === "conversations" ? (
            runs.length === 0 ? (
              <div className="px-3 py-8 text-center">
                <p className="text-xs font-medium text-ink-secondary">No pipelines yet</p>
                <p className="mt-1 text-xs text-muted">
                  Upload a CSV and start your first pipeline conversation.
                </p>
              </div>
            ) : (
              <ul className="space-y-1">
                {runs.map((run) => {
                  const active = run.run_id === activeRunId;
                  const meta = getStatusMeta(run.status);
                  return (
                    <li key={run.run_id} className="group relative">
                      <button
                        type="button"
                        onClick={() => {
                          onSelectRun(run.run_id);
                          onCloseMobile();
                        }}
                        className={`flex w-full flex-col rounded-lg px-3 py-2.5 pr-9 text-left transition ${
                          active
                            ? "bg-accent-soft text-ink"
                            : "text-ink-secondary hover:bg-subtle hover:text-ink"
                        }`}
                      >
                        <div className="flex items-center gap-2">
                          <span
                            className={`h-2 w-2 shrink-0 rounded-full ${DOT_CLASSES[meta.tone]}`}
                            aria-hidden="true"
                          />
                          <span className="truncate text-sm font-medium text-ink">
                            {run.title || run.objective}
                          </span>
                        </div>
                        <div className="mt-1 flex items-center justify-between gap-2 pl-4 text-[11px] text-muted">
                          <span className="truncate">
                            {meta.label}
                            {run.target ? ` · ${run.target}` : ""}
                          </span>
                          <span className="shrink-0">{formatRelativeTime(run.updated_at)}</span>
                        </div>
                      </button>
                      <button
                        type="button"
                        onClick={() => onRequestDeleteRun(run)}
                        aria-label={`Delete pipeline ${run.title || run.run_id}`}
                        className="absolute right-1.5 top-2.5 flex h-7 w-7 items-center justify-center rounded-md text-muted opacity-0 transition hover:bg-danger-soft hover:text-danger focus:opacity-100 group-hover:opacity-100"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </li>
                  );
                })}
              </ul>
            )
          ) : (
            <div className="space-y-2 px-1">
              <input
                ref={fileInputRef}
                type="file"
                accept=".csv,text/csv"
                className="sr-only"
                onChange={(e) => handleFilePicked(e.target.files)}
              />
              <button
                type="button"
                disabled={uploadingDataset}
                onClick={() => fileInputRef.current?.click()}
                className="flex w-full items-center justify-center gap-2 rounded-lg border border-dashed border-line-strong bg-canvas px-3 py-2 text-xs font-medium text-ink-secondary transition hover:border-accent hover:text-accent disabled:opacity-60"
              >
                <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{uploadingDataset ? "Uploading CSV..." : "Upload CSV dataset"}</span>
              </button>

              {datasets.length === 0 ? (
                <p className="px-2 py-6 text-center text-xs text-muted">
                  Uploaded CSV files stored in MinIO appear here.
                </p>
              ) : (
                <ul className="space-y-1">
                  {datasets.map((ds) => (
                    <li
                      key={ds.id}
                      className="group flex items-center justify-between gap-2 rounded-lg border border-transparent px-2.5 py-2 transition hover:border-line hover:bg-subtle"
                    >
                      <button
                        type="button"
                        onClick={() => {
                          onNewPipeline(ds.id);
                          onCloseMobile();
                        }}
                        className="flex min-w-0 flex-1 items-center gap-2.5 text-left"
                      >
                        <FileSpreadsheet
                          className="h-4 w-4 shrink-0 text-accent"
                          aria-hidden="true"
                        />
                        <div className="min-w-0">
                          <div className="truncate text-xs font-medium text-ink">
                            {ds.filename}
                          </div>
                          <div className="text-[11px] text-muted">
                            {formatBytes(ds.size_bytes)} · {formatRelativeTime(ds.created_at)}
                          </div>
                        </div>
                      </button>
                      <button
                        type="button"
                        onClick={() => onRequestDeleteDataset(ds)}
                        aria-label={`Delete dataset ${ds.filename}`}
                        className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-muted opacity-0 transition hover:bg-danger-soft hover:text-danger focus:opacity-100 group-hover:opacity-100"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </nav>

        {/* Account & theme footer */}
        <div className="border-t border-line px-3 py-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex min-w-0 items-center gap-2.5">
              <div
                aria-hidden="true"
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-subtle font-display text-xs font-semibold uppercase text-ink"
              >
                {user.username.slice(0, 2)}
              </div>
              <div className="min-w-0">
                <div className="truncate text-xs font-semibold text-ink">{user.username}</div>
                <div className="text-[11px] text-muted">Signed in</div>
              </div>
            </div>
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={onToggleTheme}
                aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
                className="flex h-8 w-8 items-center justify-center rounded-lg text-muted transition hover:bg-subtle hover:text-ink"
              >
                {theme === "dark" ? (
                  <Sun className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <Moon className="h-4 w-4" aria-hidden="true" />
                )}
              </button>
              <button
                type="button"
                onClick={onLogout}
                aria-label="Sign out"
                className="flex h-8 w-8 items-center justify-center rounded-lg text-muted transition hover:bg-danger-soft hover:text-danger"
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}
