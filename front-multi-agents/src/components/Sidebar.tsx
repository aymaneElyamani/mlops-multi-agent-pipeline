import {
  Box,
  Database,
  GitBranch,
  LayoutDashboard,
  X,
} from "lucide-react";

export type NavSection = "dashboard" | "pipelines" | "datasets" | "models";

interface SidebarProps {
  activeSection: NavSection;
  runsCount: number;
  datasetsCount: number;
  modelsCount: number;
  mobileOpen: boolean;
  onCloseMobile: () => void;
  onSelectSection: (section: NavSection) => void;
}

export function Sidebar({
  activeSection,
  runsCount,
  datasetsCount,
  modelsCount,
  mobileOpen,
  onCloseMobile,
  onSelectSection,
}: SidebarProps) {
  const navItems: Array<{
    id: NavSection;
    label: string;
    icon: typeof LayoutDashboard;
    count?: number;
  }> = [
    { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
    { id: "pipelines", label: "Pipelines", icon: GitBranch, count: runsCount },
    { id: "datasets", label: "Datasets", icon: Database, count: datasetsCount },
    { id: "models", label: "Models", icon: Box, count: modelsCount },
  ];

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/50 backdrop-blur-[1px] lg:hidden"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      <aside
        aria-label="Workspace navigation"
        className={`fixed inset-y-0 left-0 z-40 flex w-64 shrink-0 flex-col bg-rail text-rail-ink transition-transform duration-200 lg:static lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {/* Brand header */}
        <div className="flex items-center justify-between px-5 py-5">
          <button
            type="button"
            onClick={() => {
              onSelectSection("pipelines");
              onCloseMobile();
            }}
            className="flex items-center gap-3 text-left"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-accent font-display text-sm font-bold text-white shadow-sm">
              M
            </div>
            <div>
              <div className="font-display text-sm font-bold leading-tight text-white">
                FlowForge
              </div>
              <div className="mt-0.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-rail-muted">
                ML Platform
              </div>
            </div>
          </button>

          <button
            type="button"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
            className="flex h-8 w-8 items-center justify-center rounded-lg text-rail-muted transition hover:bg-rail-hover hover:text-white lg:hidden"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        {/* Workspace Navigation (without Deployments) */}
        <nav aria-label="Primary" className="mt-2 flex-1 px-3">
          <div className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-[0.14em] text-rail-muted/80">
            Workspace
          </div>
          <ul className="space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = activeSection === item.id;
              return (
                <li key={item.id}>
                  <button
                    type="button"
                    aria-current={active ? "page" : undefined}
                    onClick={() => {
                      onSelectSection(item.id);
                      onCloseMobile();
                    }}
                    className={`relative flex w-full items-center justify-between rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                      active
                        ? "bg-rail-surface text-white shadow-xs"
                        : "text-rail-muted hover:bg-rail-hover hover:text-white"
                    }`}
                  >
                    <span className="flex items-center gap-3">
                      <Icon
                        className={`h-4 w-4 ${active ? "text-blue-400" : "text-rail-muted"}`}
                        aria-hidden="true"
                      />
                      <span>{item.label}</span>
                    </span>

                    <span className="flex items-center gap-2">
                      {typeof item.count === "number" && item.count > 0 && (
                        <span className="rounded-md bg-white/5 px-1.5 py-0.5 font-mono text-[11px] text-rail-muted">
                          {item.count}
                        </span>
                      )}
                      {active && (
                        <span
                          className="h-4 w-0.5 rounded-full bg-blue-500"
                          aria-hidden="true"
                        />
                      )}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        </nav>

        {/* Bottom environment status */}
        <div className="border-t border-rail-border/70 px-4 py-4">
          <div className="flex items-center gap-2.5 rounded-xl border border-rail-border bg-rail-surface px-3.5 py-2.5">
            <span className="relative flex h-2.5 w-2.5 shrink-0">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-60" />
              <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-emerald-500" />
            </span>
            <span className="truncate text-xs font-medium text-slate-200">
              Connected · MinIO + PG
            </span>
          </div>
          <p className="mt-2.5 px-1 text-[11px] text-rail-muted">
            Pipeline agents · 4 online
          </p>
        </div>
      </aside>
    </>
  );
}
