import { useCallback, useEffect, useState } from "react";
import { Loader2, Menu } from "lucide-react";
import { AuthView } from "./components/AuthView";
import { ConfirmDialog } from "./components/ConfirmDialog";
import { ConversationView } from "./components/ConversationView";
import { NewPipelineView } from "./components/NewPipelineView";
import { Sidebar } from "./components/Sidebar";
import { api, ApiError, getStoredToken, setStoredToken } from "./lib/api";
import { applyThemeMeta, getResolvedTheme, toggleTheme, type ResolvedTheme } from "./lib/theme";
import type {
  ApprovalRequestPayload,
  AuthTokenResponse,
  Dataset,
  PipelineRunResponse,
  PipelineRunSummary,
  User,
} from "./types/api";

type DeleteTarget =
  | { kind: "run"; item: PipelineRunSummary }
  | { kind: "dataset"; item: Dataset }
  | null;

export function App() {
  const [theme, setTheme] = useState<ResolvedTheme>(() => getResolvedTheme());
  const [user, setUser] = useState<User | null>(null);
  const [bootstrapping, setBootstrapping] = useState(true);

  const [runs, setRuns] = useState<PipelineRunSummary[]>([]);
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [activeRun, setActiveRun] = useState<PipelineRunResponse | null>(null);
  const [preselectedDatasetId, setPreselectedDatasetId] = useState<string | null>(null);

  const [loadingRun, setLoadingRun] = useState(false);
  const [busyAction, setBusyAction] = useState(false);
  const [uploadingDataset, setUploadingDataset] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<DeleteTarget>(null);
  const [toast, setToast] = useState<{ kind: "info" | "error"; message: string } | null>(null);

  const showToast = useCallback((kind: "info" | "error", message: string) => {
    setToast({ kind, message });
  }, []);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 4500);
    return () => window.clearTimeout(timer);
  }, [toast]);

  // Keep theme in sync across tabs and system changes.
  useEffect(() => {
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const syncTheme = () => {
      let stored: string | null = null;
      try {
        stored = localStorage.getItem("color-scheme");
      } catch {}
      applyThemeMeta(stored === "light" || stored === "dark" ? stored : null);
      setTheme(getResolvedTheme());
    };
    media.addEventListener("change", syncTheme);
    window.addEventListener("storage", syncTheme);
    return () => {
      media.removeEventListener("change", syncTheme);
      window.removeEventListener("storage", syncTheme);
    };
  }, []);

  // Update browser tab title to match the active view.
  useEffect(() => {
    if (!user) {
      document.title = "Sign In | MLOps Studio";
    } else if (activeRun) {
      document.title = `${activeRun.title || "Pipeline"} | MLOps Studio`;
    } else {
      document.title = "New Pipeline | MLOps Studio";
    }
  }, [user, activeRun]);

  const refreshWorkspace = useCallback(async () => {
    const [runList, datasetList] = await Promise.all([api.listRuns(), api.listDatasets()]);
    setRuns(runList);
    setDatasets(datasetList);
  }, []);

  // Bootstrap existing JWT session on initial page load.
  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setBootstrapping(false);
      return;
    }

    api
      .me()
      .then(async (currentUser) => {
        setUser(currentUser);
        await refreshWorkspace();
      })
      .catch(() => {
        setStoredToken(null);
      })
      .finally(() => {
        setBootstrapping(false);
      });
  }, [refreshWorkspace]);

  function handleToggleTheme() {
    setTheme(toggleTheme());
  }

  async function handleAuthenticated(auth: AuthTokenResponse) {
    setStoredToken(auth.access_token);
    setUser(auth.user);
    try {
      await refreshWorkspace();
    } catch (err) {
      showToast(
        "error",
        err instanceof ApiError ? err.message : "Signed in, but could not load workspace."
      );
    }
  }

  function handleLogout() {
    setStoredToken(null);
    setUser(null);
    setRuns([]);
    setDatasets([]);
    setActiveRun(null);
    setPreselectedDatasetId(null);
  }

  async function handleSelectRun(runId: string) {
    setLoadingRun(true);
    try {
      const detail = await api.getRun(runId);
      setActiveRun(detail);
    } catch (err) {
      showToast("error", err instanceof ApiError ? err.message : "Could not open pipeline.");
    } finally {
      setLoadingRun(false);
    }
  }

  async function handleUploadDataset(file: File): Promise<Dataset | null> {
    setUploadingDataset(true);
    try {
      const uploaded = await api.uploadDataset(file);
      setDatasets((prev) => [uploaded, ...prev]);
      showToast("info", `Uploaded ${uploaded.filename}`);
      return uploaded;
    } catch (err) {
      showToast("error", err instanceof ApiError ? err.message : "Dataset upload failed.");
      return null;
    } finally {
      setUploadingDataset(false);
    }
  }

  async function handleStartRun(payload: {
    dataset_id: string;
    objective: string;
    title?: string;
  }) {
    setBusyAction(true);
    try {
      const created = await api.createRun(payload);
      setActiveRun(created);
      await refreshWorkspace();
    } catch (err) {
      showToast("error", err instanceof ApiError ? err.message : "Could not start pipeline.");
    } finally {
      setBusyAction(false);
    }
  }

  async function handleDecision(payload: ApprovalRequestPayload) {
    if (!activeRun) return;
    setBusyAction(true);
    try {
      const updated = await api.resumeRun(activeRun.run_id, payload);
      setActiveRun(updated);
      await refreshWorkspace();
    } catch (err) {
      showToast("error", err instanceof ApiError ? err.message : "Could not submit decision.");
    } finally {
      setBusyAction(false);
    }
  }

  async function handleConfirmDelete() {
    const target = deleteTarget;
    setDeleteTarget(null);
    if (!target) return;

    try {
      if (target.kind === "run") {
        await api.deleteRun(target.item.run_id);
        setRuns((prev) => prev.filter((r) => r.run_id !== target.item.run_id));
        if (activeRun?.run_id === target.item.run_id) {
          setActiveRun(null);
        }
        showToast("info", "Pipeline conversation deleted.");
      } else {
        await api.deleteDataset(target.item.id);
        setDatasets((prev) => prev.filter((d) => d.id !== target.item.id));
        if (preselectedDatasetId === target.item.id) {
          setPreselectedDatasetId(null);
        }
        showToast("info", `Deleted ${target.item.filename}.`);
      }
    } catch (err) {
      showToast("error", err instanceof ApiError ? err.message : "Delete failed.");
    }
  }

  if (bootstrapping) {
    return (
      <div className="flex h-full items-center justify-center bg-canvas text-muted">
        <Loader2 className="h-5 w-5 animate-spin" aria-hidden="true" />
      </div>
    );
  }

  if (!user) {
    return (
      <AuthView
        theme={theme}
        onToggleTheme={handleToggleTheme}
        onAuthenticated={(auth) => void handleAuthenticated(auth)}
      />
    );
  }

  const activeRunSummary: PipelineRunSummary | null = activeRun
    ? runs.find((r) => r.run_id === activeRun.run_id) ?? {
        run_id: activeRun.run_id,
        title: activeRun.title || "Pipeline",
        dataset_ref: activeRun.dataset_ref || "",
        objective: activeRun.objective || "",
        status: activeRun.status,
        target: activeRun.target,
        task_type: activeRun.task_type,
        created_at: activeRun.created_at || "",
        updated_at: activeRun.updated_at || "",
      }
    : null;

  return (
    <div className="flex h-full bg-canvas text-ink">
      <a
        href="#main-workspace"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-accent focus:px-3 focus:py-2 focus:text-xs focus:font-medium focus:text-accent-ink"
      >
        Skip to workspace
      </a>

      <Sidebar
        user={user}
        runs={runs}
        datasets={datasets}
        activeRunId={activeRun?.run_id ?? null}
        theme={theme}
        mobileOpen={mobileMenuOpen}
        uploadingDataset={uploadingDataset}
        onCloseMobile={() => setMobileMenuOpen(false)}
        onNewPipeline={(datasetId) => {
          setActiveRun(null);
          setPreselectedDatasetId(datasetId ?? null);
        }}
        onSelectRun={(runId) => void handleSelectRun(runId)}
        onRequestDeleteRun={(run) => setDeleteTarget({ kind: "run", item: run })}
        onUploadDataset={(file) => void handleUploadDataset(file)}
        onRequestDeleteDataset={(ds) => setDeleteTarget({ kind: "dataset", item: ds })}
        onToggleTheme={handleToggleTheme}
        onLogout={handleLogout}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Mobile top bar */}
        <div className="flex items-center justify-between border-b border-line bg-surface px-4 py-3 lg:hidden">
          <button
            type="button"
            onClick={() => setMobileMenuOpen(true)}
            aria-label="Open navigation menu"
            className="flex h-9 w-9 items-center justify-center rounded-lg border border-line text-ink hover:bg-subtle"
          >
            <Menu className="h-4 w-4" aria-hidden="true" />
          </button>
          <span className="font-display text-sm font-semibold text-ink">MLOps Studio</span>
          <div className="w-9" aria-hidden="true" />
        </div>

        <main id="main-workspace" tabIndex={-1} className="flex-1 overflow-y-auto">
          {loadingRun ? (
            <div className="flex h-full items-center justify-center gap-2 text-sm text-muted">
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              <span>Loading pipeline conversation...</span>
            </div>
          ) : activeRun ? (
            <ConversationView
              run={activeRun}
              busy={busyAction}
              onRefresh={() => void handleSelectRun(activeRun.run_id)}
              onDecision={(payload) => void handleDecision(payload)}
              onRequestDelete={() => {
                if (activeRunSummary) {
                  setDeleteTarget({ kind: "run", item: activeRunSummary });
                }
              }}
              onError={(msg) => showToast("error", msg)}
            />
          ) : (
            <NewPipelineView
              datasets={datasets}
              initialDatasetId={preselectedDatasetId}
              uploadingDataset={uploadingDataset}
              startingRun={busyAction}
              onUploadDataset={handleUploadDataset}
              onStartRun={handleStartRun}
            />
          )}
        </main>
      </div>

      {/* Status toast */}
      {toast && (
        <div
          role={toast.kind === "error" ? "alert" : "status"}
          aria-live={toast.kind === "error" ? "assertive" : "polite"}
          className={`fixed bottom-5 right-5 z-50 max-w-sm rounded-xl border px-4 py-3 text-xs font-medium shadow-lg ${
            toast.kind === "error"
              ? "border-danger/40 bg-danger-soft text-danger"
              : "border-line bg-surface text-ink"
          }`}
        >
          {toast.message}
        </div>
      )}

      {/* Native confirmation modal */}
      <ConfirmDialog
        open={deleteTarget !== null}
        title={
          deleteTarget?.kind === "run"
            ? "Delete pipeline conversation?"
            : "Delete uploaded dataset?"
        }
        description={
          deleteTarget?.kind === "run"
            ? `This removes "${deleteTarget.item.title || deleteTarget.item.run_id}" and its saved artifacts.`
            : deleteTarget?.kind === "dataset"
              ? `This permanently deletes "${deleteTarget.item.filename}" from storage.`
              : ""
        }
        confirmLabel="Delete"
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
