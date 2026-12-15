import { useState, type FormEvent } from "react";
import {
  ArrowRight,
  BrainCircuit,
  Check,
  Database,
  Eye,
  EyeOff,
  LockKeyhole,
  Moon,
  Rocket,
  ShieldCheck,
  Sparkles,
  Sun,
} from "lucide-react";
import { api, ApiError } from "../lib/api";
import type { AuthTokenResponse } from "../types/api";
import type { ResolvedTheme } from "../lib/theme";

interface AuthViewProps {
  theme: ResolvedTheme;
  onToggleTheme: () => void;
  onAuthenticated: (auth: AuthTokenResponse) => void;
}

const workflowSteps = [
  { number: "01", name: "Prepare", detail: "Clean data", icon: Database },
  { number: "02", name: "Train", detail: "Compare models", icon: BrainCircuit },
  { number: "03", name: "Validate", detail: "Check quality", icon: Check },
  { number: "04", name: "Release", detail: "Package pipeline", icon: Rocket },
];

export function AuthView({ theme, onToggleTheme, onAuthenticated }: AuthViewProps) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const response =
        mode === "login"
          ? await api.login(username.trim(), password)
          : await api.register(username.trim(), password);
      onAuthenticated(response);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not reach the API server.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-screen bg-canvas text-ink md:grid md:grid-cols-[0.78fr_1.22fr] lg:grid-cols-2">
      <section className="auth-hero relative isolate flex min-h-[430px] flex-col overflow-hidden bg-[#09121f] px-6 py-6 text-white sm:px-10 sm:py-8 md:min-h-screen md:px-7 md:py-8 lg:px-14 lg:py-10">
        <div className="auth-grid-pattern pointer-events-none absolute inset-0 -z-10 opacity-60" />
        <div className="auth-glow pointer-events-none absolute -right-36 top-12 -z-10 h-96 w-96 rounded-full" />
        <div className="auth-glow pointer-events-none absolute -bottom-48 -left-36 -z-10 h-96 w-96 rounded-full opacity-50" />

        <header className="flex items-center gap-3">
          <img
            src="/modelpilot-mark.svg"
            alt=""
            className="h-10 w-10 rounded-xl shadow-lg shadow-blue-500/20"
          />
          <div>
            <div className="font-display text-sm font-bold tracking-tight text-white">ModelPilot</div>
            <div className="mt-0.5 text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-400">
              Multi-Agent ML Studio
            </div>
          </div>
        </header>

        <div className="auth-hero-content relative mx-auto flex w-full max-w-xl flex-1 flex-col justify-center py-8 sm:py-12 md:py-8 lg:py-16">
          <div className="mb-6 inline-flex w-fit items-center gap-2 rounded-full border border-white/10 bg-white/[0.06] px-3 py-1.5 text-[11px] font-medium text-slate-300 shadow-sm backdrop-blur">
            <Sparkles className="h-3.5 w-3.5 text-cyan-300" aria-hidden="true" />
            AI agents, with you in control
          </div>
          <h1 className="max-w-xl font-display text-4xl font-semibold leading-[1.08] tracking-[-0.045em] text-white sm:text-5xl">
            Build models
            <br />
            <span className="bg-gradient-to-r from-cyan-200 via-sky-300 to-blue-400 bg-clip-text text-transparent">
              worth shipping.
            </span>
          </h1>
          <p className="mt-5 max-w-lg text-sm leading-6 text-slate-300 sm:text-base sm:leading-7">
            Go from raw dataset to a release-ready ML pipeline. Your agents do the heavy lifting;
            you review every important decision.
          </p>

          <div className="auth-workflow mt-9">
            <div className="mb-3 flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500">
              <span>Your workflow</span>
              <span>One clear path to production</span>
            </div>
            <ol className="hidden grid-cols-2 gap-2.5 sm:gap-3 lg:grid">
              {workflowSteps.map((step) => (
                <li
                  key={step.number}
                  className="group rounded-xl border border-white/[0.09] bg-white/[0.045] p-3.5 transition duration-200 hover:-translate-y-0.5 hover:border-cyan-300/25 hover:bg-white/[0.075] sm:p-4"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[10px] font-medium text-slate-500">
                      {step.number}
                    </span>
                    <step.icon
                      className="h-4 w-4 text-cyan-300/80 transition group-hover:text-cyan-200"
                      aria-hidden="true"
                    />
                  </div>
                  <div className="mt-3 text-sm font-semibold text-slate-100">{step.name}</div>
                  <div className="mt-0.5 text-xs text-slate-400">{step.detail}</div>
                </li>
              ))}
            </ol>
          </div>
        </div>

        <footer className="auth-hero-footer flex items-center gap-2 border-t border-white/[0.08] pt-5 text-xs text-slate-500">
          <ShieldCheck className="h-4 w-4 text-emerald-400" aria-hidden="true" />
          Your data and decisions stay in your hands.
        </footer>
      </section>

      <section className="auth-form-panel flex min-h-[640px] flex-col px-5 pb-10 pt-5 sm:px-10 sm:pb-12 sm:pt-7 md:min-h-screen md:px-7 md:py-8 lg:px-12 xl:px-16">
        <header className="auth-topbar flex items-center justify-end">
          <div className="auth-mobile-brand hidden items-center gap-2.5">
            <img src="/modelpilot-mark.svg" alt="" className="h-8 w-8 rounded-lg" />
            <div>
              <div className="font-display text-sm font-bold leading-tight text-ink">ModelPilot</div>
              <div className="text-[9px] font-semibold uppercase tracking-[0.13em] text-muted">
                Multi-Agent ML Studio
              </div>
            </div>
          </div>
          <button
            type="button"
            onClick={onToggleTheme}
            aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
            className="inline-flex h-9 items-center gap-2 rounded-lg border border-line bg-surface px-3 text-xs font-medium text-ink-secondary transition hover:bg-subtle"
          >
            {theme === "dark" ? (
              <Sun className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <Moon className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {theme === "dark" ? "Light mode" : "Dark mode"}
          </button>
        </header>

        <main className="auth-main mx-auto flex w-full max-w-[410px] flex-1 flex-col justify-center py-10 md:py-8 lg:py-16">
          <div className="auth-secure-label mb-7 flex items-center gap-2 text-xs font-medium text-muted">
            <LockKeyhole className="h-3.5 w-3.5 text-success" aria-hidden="true" />
            Private, secure workspace
          </div>

          <div className="auth-intro mb-7">
            <h2 className="font-display text-3xl font-bold tracking-tight text-ink">
              {mode === "login" ? "Welcome back" : "Create your account"}
            </h2>
            <p className="mt-2 text-sm leading-6 text-ink-secondary">
              {mode === "login"
                ? "Sign in and pick up where your agents left off."
                : "Set up your workspace and start building with ModelPilot."}
            </p>
          </div>

          <div className="auth-card rounded-2xl border border-line bg-surface p-5 shadow-[0_18px_50px_-28px_rgba(15,23,42,0.28)] sm:p-7">
            <div className="flex rounded-xl bg-subtle p-1" role="tablist" aria-label="Account mode">
              <button
                type="button"
                role="tab"
                aria-selected={mode === "login"}
                onClick={() => {
                  setMode("login");
                  setError(null);
                }}
                className={`flex-1 rounded-lg py-2.5 text-sm font-semibold transition ${
                  mode === "login"
                    ? "bg-surface text-ink shadow-sm"
                    : "text-muted hover:text-ink"
                }`}
              >
                Sign in
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={mode === "register"}
                onClick={() => {
                  setMode("register");
                  setError(null);
                }}
                className={`flex-1 rounded-lg py-2.5 text-sm font-semibold transition ${
                  mode === "register"
                    ? "bg-surface text-ink shadow-sm"
                    : "text-muted hover:text-ink"
                }`}
              >
                Create account
              </button>
            </div>

            <form onSubmit={handleSubmit} className="auth-form mt-6 space-y-5">
              <div className="auth-field">
                <label htmlFor="auth-username" className="block text-sm font-semibold text-ink">
                  Username
                </label>
                <p id="username-hint" className="mt-1 text-xs text-muted">
                  At least 3 characters.
                </p>
                <div className="relative mt-2">
                  <input
                    id="auth-username"
                    name="username"
                    type="text"
                    required
                    minLength={3}
                    maxLength={64}
                    autoComplete="username"
                    spellCheck={false}
                    autoCapitalize="none"
                    autoCorrect="off"
                    enterKeyHint="next"
                    aria-describedby="username-hint"
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    className="h-12 w-full rounded-xl border border-line bg-canvas pl-11 pr-3.5 text-sm text-ink transition placeholder:text-muted/70 hover:border-line-strong focus:border-accent focus:bg-surface"
                    placeholder="Your username"
                  />
                  <span className="pointer-events-none absolute inset-y-0 left-3.5 flex items-center text-muted">
                    <span className="font-display text-sm font-semibold" aria-hidden="true">
                      @
                    </span>
                  </span>
                </div>
              </div>

              <div className="auth-field">
                <div className="flex items-center justify-between">
                  <label htmlFor="auth-password" className="block text-sm font-semibold text-ink">
                    Password
                  </label>
                  <span className="text-[11px] text-muted">6+ characters</span>
                </div>
                <div className="relative mt-2">
                  <input
                    id="auth-password"
                    name="password"
                    type={showPassword ? "text" : "password"}
                    required
                    minLength={6}
                    maxLength={128}
                    autoComplete={mode === "login" ? "current-password" : "new-password"}
                    enterKeyHint="done"
                    aria-describedby="password-hint"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="h-12 w-full rounded-xl border border-line bg-canvas pl-11 pr-12 text-sm text-ink transition hover:border-line-strong focus:border-accent focus:bg-surface"
                  />
                  <LockKeyhole
                    className="pointer-events-none absolute inset-y-0 left-3.5 my-auto h-4 w-4 text-muted"
                    aria-hidden="true"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="absolute inset-y-0 right-2 my-auto flex h-8 w-8 items-center justify-center rounded-lg text-muted transition hover:bg-subtle hover:text-ink"
                  >
                    {showPassword ? (
                      <EyeOff className="h-4 w-4" aria-hidden="true" />
                    ) : (
                      <Eye className="h-4 w-4" aria-hidden="true" />
                    )}
                  </button>
                </div>
                <p id="password-hint" className="sr-only">
                  Password must be at least 6 characters.
                </p>
              </div>

              {error && (
                <div
                  role="alert"
                  className="rounded-xl border border-danger/30 bg-danger-soft px-3.5 py-3 text-xs font-medium text-danger"
                >
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={busy}
                className="group flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-accent px-4 text-sm font-semibold text-accent-ink shadow-lg shadow-blue-900/10 transition hover:-translate-y-0.5 hover:bg-accent-hover hover:shadow-xl disabled:translate-y-0 disabled:cursor-wait disabled:opacity-60"
              >
                <span>
                  {busy
                    ? mode === "login"
                      ? "Signing in..."
                      : "Creating account..."
                    : mode === "login"
                      ? "Sign in to ModelPilot"
                      : "Create account"}
                </span>
                <ArrowRight
                  className="h-4 w-4 transition-transform group-hover:translate-x-0.5"
                  aria-hidden="true"
                />
              </button>
            </form>

            <div className="auth-card-footer mt-5 flex items-center justify-center gap-2 border-t border-line pt-5 text-xs text-muted">
              <ShieldCheck className="h-3.5 w-3.5 text-success" aria-hidden="true" />
              Credentials are sent securely to your workspace.
            </div>
          </div>

          <p className="auth-note mt-6 text-center text-xs leading-5 text-muted">
            Human review stays part of every important decision.
          </p>
        </main>
      </section>
    </div>
  );
}
