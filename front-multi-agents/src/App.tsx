import { useCallback, useEffect, useState } from "react";
import { Loader2, LogOut, Menu, Moon, Sun } from "lucide-react";
import { AuthView } from "./components/AuthView";
import { ConfirmDialog } from "./components/ConfirmDialog";
import { ConversationView } from "./components/ConversationView";
import { DashboardView } from "./components/DashboardView";
import { DatasetsView } from "./components/DatasetsView";
import { ModelsView } from "./components/ModelsView";
import { NewPipelineView } from "./components/NewPipelineView";
import { PublicModelView } from "./components/PublicModelView";
import { Sidebar, type NavSection } from "./components/Sidebar";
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

function parseSharedRunId(): string | null {
  const match = window.location.pathname.match(/^\/s\/([A-Za-z0-9_-]+)\/?$/);
  return match ? match[1] : null;
}

export function App() {
  const [sharedRunId, setSharedRunId] = useState<string | null>(() => parseSharedRunId());
  const [theme, setTheme] = useState<ResolvedTheme>(() => getResolvedTheme());
  const [user, setUser] = useState<User | null>(null);
  const [bootstrapping, setBootstrapping] = useState(true);

  const [section, setSection] = useState<NavSection>("pipelines");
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

  // Sync browser back/forward navigation for /s/:runId shared links.
  useEffect(() => {
    const onPopState = () => setSharedRunId(parseSharedRunId());
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  function openLiveModelApp(runId: string) {
    const nextUrl = `/s/${encodeURIComponent(runId)}`;
    window.history.pushState({}, "", nextUrl);
    setSharedRunId(runId);
  }

  function closeLiveModelApp() {
    window.history.pushState({}, "", "/");
    setSharedRunId(null);
  }

  // Keep color scheme synced across tabs and OS changes.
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

  // Update browser tab title to match active route.
  useEffect(() => {
    if (!user) {
      document.title = "Sign In | ModelPilot";
    } else if (activeRun) {
      document.title = `${activeRun.title || "Pipeline"} | ModelPilot`;
    } else if (section === "dashboard") {
      document.title = "Dashboard | ModelPilot";
    } else if (section === "datasets") {
      document.title = "Datasets | ModelPilot";
    } else if (section === "models") {
      document.title = "Models | ModelPilot";
    } else {
      document.title = "New ML Pipeline | ModelPilot";
    }
  }, [user, activeRun, section]);

  const refreshWorkspace = useCallback(async () => {
    const [runList, datasetList] = await Promise.all([api.listRuns(), api.listDatasets()]);
    setRuns(runList);
    setDatasets(datasetList);
  }, []);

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
    setSection("pipelines");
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
    setSection("pipelines");
  }

  async function handleSelectRun(runId: string) {
    setSection("pipelines");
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
      showToast("info", `Uploaded ${uploaded.filename} to MinIO`);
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

  async function handleSendMessage(payload: { message: string; dataset_id?: string }) {
    if (!activeRun) return;
    setBusyAction(true);
    try {
      const updated = await api.sendMessage(activeRun.run_id, payload);
      setActiveRun(updated);
      await refreshWorkspace();
    } catch (err) {
      showToast("error", err instanceof ApiError ? err.message : "Could not send message.");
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
        showToast("info", "Pipeline deleted.");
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

  // Public shared model playground (/s/:runId) works without signing in.
  if (sharedRunId) {
    return (
      <PublicModelView
        runId={sharedRunId}
        theme={theme}
        onToggleTheme={handleToggleTheme}
        onOpenWorkspace={closeLiveModelApp}
      />
    );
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

  const readyModelsCount = runs.filter((r) => r.status === "RELEASE_READY").length;

  const activeRunSummary: PipelineRunSummary | null = activeRun
    ? runs.find((r) => r.run_id === activeRun.run_id) ?? {
        run_id: activeRun.run_id,
        title: activeRun.title || "Pipeline",
        dataset_name: activeRun.dataset_name || "",
        objective: activeRun.objective || "",
        status: activeRun.status,
        target: activeRun.target,
        task_type: activeRun.task_type,
        created_at: activeRun.created_at || "",
        updated_at: activeRun.updated_at || "",
      }
    : null;

  const breadcrumbParent =
    section === "dashboard"
      ? "Workspace"
      : section === "datasets"
        ? "Workspace"
        : section === "models"
          ? "Workspace"
          : "Pipelines";

  const breadcrumbCurrent =
    section === "dashboard"
      ? "Dashboard"
      : section === "datasets"
        ? "Datasets"
        : section === "models"
          ? "Models"
          : activeRun
            ? activeRun.title || "Pipeline"
            : "New ML Pipeline";

  return (
    <div className="flex h-full bg-canvas text-ink">
      <a
        href="#main-workspace"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-accent focus:px-3 focus:py-2 focus:text-xs focus:font-medium focus:text-accent-ink"
      >
        Skip to workspace
      </a>

      <Sidebar
        activeSection={section}
        runsCount={runs.length}
        datasetsCount={datasets.length}
        modelsCount={readyModelsCount}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
        onSelectSection={(nextSection) => {
          setSection(nextSection);
          setActiveRun(null);
        }}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Crisp top breadcrumb & user bar */}
        <header className="sticky top-0 z-20 flex h-14 shrink-0 items-center justify-between gap-3 border-b border-line bg-surface px-4 sm:px-6 lg:px-8">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation menu"
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-line bg-surface text-ink transition hover:bg-subtle lg:hidden"
            >
              <Menu className="h-4 w-4" aria-hidden="true" />
            </button>

            <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-2 text-xs">
              <button
                type="button"
                onClick={() => {
                  setActiveRun(null);
                  if (section !== "pipelines") setSection("dashboard");
                }}
                className="truncate text-muted transition hover:text-ink"
              >
                {breadcrumbParent}
              </button>
              <span className="text-line-strong" aria-hidden="true">
                /
              </span>
              <span className="truncate font-semibold text-ink">{breadcrumbCurrent}</span>
            </nav>
          </div>

          {/* Right user profile & controls */}
          <div className="flex shrink-0 items-center gap-2 sm:gap-3">
            <button
              type="button"
              onClick={handleToggleTheme}
              aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
              className="flex h-8 w-8 items-center justify-center rounded-lg text-muted transition hover:bg-subtle hover:text-ink"
            >
              {theme === "dark" ? (
                <Sun className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Moon className="h-4 w-4" aria-hidden="true" />
              )}
            </button>

            <div className="flex items-center gap-2.5 pl-1">
              <div
                aria-hidden="true"
                className="flex h-8 w-8 items-center justify-center rounded-full bg-subtle font-display text-xs font-semibold uppercase text-ink"
              >
                {user.username.slice(0, 2)}
              </div>
              <span className="hidden text-xs font-medium text-ink sm:inline">
                {user.username}
              </span>
            </div>

            <button
              type="button"
              onClick={handleLogout}
              aria-label="Sign out"
              className="flex h-8 w-8 items-center justify-center rounded-lg text-muted transition hover:bg-danger-soft hover:text-danger"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </header>

        {/* Scrollable main content */}
        <main
          id="main-workspace"
          tabIndex={-1}
          className={activeRun ? "flex-1 overflow-hidden" : "flex-1 overflow-y-auto"}
        >
          {loadingRun ? (
            <div className="flex h-full items-center justify-center gap-2 text-sm text-muted">
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              <span>Loading pipeline...</span>
            </div>
          ) : activeRun ? (
            <ConversationView
              run={activeRun}
              datasets={datasets}
              busy={busyAction}
              uploadingDataset={uploadingDataset}
              onBack={() => setActiveRun(null)}
              onRefresh={() => void handleSelectRun(activeRun.run_id)}
              onDecision={(payload) => void handleDecision(payload)}
              onSendMessage={handleSendMessage}
              onUploadDataset={handleUploadDataset}
              onOpenLiveApp={openLiveModelApp}
              onRequestDelete={() => {
                if (activeRunSummary) {
                  setDeleteTarget({ kind: "run", item: activeRunSummary });
                }
              }}
              onError={(msg) => showToast("error", msg)}
            />
          ) : section === "dashboard" ? (
            <DashboardView
              runs={runs}
              datasets={datasets}
              onNewPipeline={() => setSection("pipelines")}
              onSelectRun={(runId) => void handleSelectRun(runId)}
              onRequestDeleteRun={(run) => setDeleteTarget({ kind: "run", item: run })}
            />
          ) : section === "datasets" ? (
            <DatasetsView
              datasets={datasets}
              uploadingDataset={uploadingDataset}
              onUploadDataset={handleUploadDataset}
              onLaunchWithDataset={(datasetId) => {
                setPreselectedDatasetId(datasetId);
                setSection("pipelines");
              }}
              onRequestDeleteDataset={(ds) => setDeleteTarget({ kind: "dataset", item: ds })}
            />
          ) : section === "models" ? (
            <ModelsView
              runs={runs}
              onSelectRun={(runId) => void handleSelectRun(runId)}
              onOpenLiveApp={openLiveModelApp}
              onNewPipeline={() => setSection("pipelines")}
              onError={(msg) => showToast("error", msg)}
            />
          ) : (
            <NewPipelineView
              datasets={datasets}
              runs={runs}
              initialDatasetId={preselectedDatasetId}
              uploadingDataset={uploadingDataset}
              startingRun={busyAction}
              onUploadDataset={handleUploadDataset}
              onStartRun={handleStartRun}
              onSelectRun={(runId) => void handleSelectRun(runId)}
              onRequestDeleteRun={(run) => setDeleteTarget({ kind: "run", item: run })}
              onViewAllPipelines={() => setSection("dashboard")}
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
            ? "Delete pipeline?"
            : "Delete uploaded dataset?"
        }
        description={
          deleteTarget?.kind === "run"
            ? `This removes "${deleteTarget.item.title || deleteTarget.item.objective}" and its saved artifacts.`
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
