import { useState, type FormEvent } from "react";
import { ArrowRight, Eye, EyeOff, Moon, Sun } from "lucide-react";
import { api, ApiError } from "../lib/api";
import type { AuthTokenResponse } from "../types/api";
import type { ResolvedTheme } from "../lib/theme";

interface AuthViewProps {
  theme: ResolvedTheme;
  onToggleTheme: () => void;
  onAuthenticated: (auth: AuthTokenResponse) => void;
}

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
    <div className="flex min-h-full flex-col bg-canvas">
      <header className="flex items-center justify-between px-6 py-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent font-display text-sm font-bold text-white">
            M
          </div>
          <div>
            <div className="font-display text-sm font-bold leading-none text-ink">
              FlowForge
            </div>
            <div className="mt-0.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-muted">
              ML Platform
            </div>
          </div>
        </div>
        <button
          type="button"
          onClick={onToggleTheme}
          className="inline-flex items-center gap-2 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-medium text-ink-secondary transition hover:bg-subtle"
        >
          {theme === "dark" ? (
            <>
              <Sun className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Light</span>
            </>
          ) : (
            <>
              <Moon className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Dark</span>
            </>
          )}
        </button>
      </header>

      <main className="mx-auto flex w-full max-w-5xl flex-1 items-center justify-center px-6 py-10">
        <div className="grid w-full items-center gap-12 lg:grid-cols-[1.1fr_0.9fr]">
          {/* Left editorial intro */}
          <section className="space-y-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-line bg-surface px-3 py-1 text-xs font-medium text-ink-secondary">
              <span className="h-2 w-2 rounded-full bg-success" aria-hidden="true" />
              Human-in-the-Loop Multi-Agent Workbench
            </div>
            <h1 className="font-display text-3xl font-bold leading-tight text-ink sm:text-4xl">
              From raw CSV to verified scikit-learn pipeline, with approval at every gate.
            </h1>
            <p className="max-w-lg text-base leading-relaxed text-ink-secondary">
              Upload a dataset, describe what you want to predict, and review each agent&apos;s
              decisions across Data preparation, Model training, QA testing, and Release packaging.
            </p>

            <ol className="grid gap-3 pt-2 sm:grid-cols-2">
              {[
                { step: "01", name: "Data Agent", desc: "Splits data and proposes cleaning rules" },
                { step: "02", name: "Training Agent", desc: "Trains and scores candidate models" },
                { step: "03", name: "QA Agent", desc: "Selects winner and runs one test check" },
                { step: "04", name: "Release Agent", desc: "Bundles one deployable pipeline.joblib" },
              ].map((item) => (
                <li
                  key={item.step}
                  className="rounded-xl border border-line bg-surface px-4 py-3"
                >
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-medium text-accent">{item.step}</span>
                    <span className="text-sm font-semibold text-ink">{item.name}</span>
                  </div>
                  <p className="mt-1 text-xs text-muted">{item.desc}</p>
                </li>
              ))}
            </ol>
          </section>

          {/* Right auth card */}
          <section className="rounded-2xl border border-line bg-surface p-7 shadow-sm">
            <div className="flex rounded-lg bg-subtle p-1" role="tablist" aria-label="Account mode">
              <button
                type="button"
                role="tab"
                aria-selected={mode === "login"}
                onClick={() => {
                  setMode("login");
                  setError(null);
                }}
                className={`flex-1 rounded-md py-2 text-sm font-medium transition ${
                  mode === "login"
                    ? "bg-surface text-ink shadow-xs"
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
                className={`flex-1 rounded-md py-2 text-sm font-medium transition ${
                  mode === "register"
                    ? "bg-surface text-ink shadow-xs"
                    : "text-muted hover:text-ink"
                }`}
              >
                Create account
              </button>
            </div>

            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              <div>
                <label htmlFor="auth-username" className="block text-sm font-medium text-ink">
                  Username
                </label>
                <p id="username-hint" className="mt-0.5 text-xs text-muted">
                  At least 3 characters.
                </p>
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
                  className="mt-1.5 w-full rounded-lg border border-line bg-canvas px-3.5 py-2.5 text-sm text-ink transition focus:border-accent"
                  placeholder="alice"
                />
              </div>

              <div>
                <label htmlFor="auth-password" className="block text-sm font-medium text-ink">
                  Password
                </label>
                <p id="password-hint" className="mt-0.5 text-xs text-muted">
                  At least 6 characters.
                </p>
                <div className="relative mt-1.5">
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
                    className="w-full rounded-lg border border-line bg-canvas py-2.5 pl-3.5 pr-11 text-sm text-ink transition focus:border-accent"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="absolute inset-y-0 right-1.5 my-auto flex h-8 w-8 items-center justify-center rounded-md text-muted transition hover:bg-subtle hover:text-ink"
                  >
                    {showPassword ? (
                      <EyeOff className="h-4 w-4" aria-hidden="true" />
                    ) : (
                      <Eye className="h-4 w-4" aria-hidden="true" />
                    )}
                  </button>
                </div>
              </div>

              {error && (
                <div
                  role="alert"
                  className="rounded-lg border border-danger/30 bg-danger-soft px-3.5 py-2.5 text-xs font-medium text-danger"
                >
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={busy}
                className="flex w-full items-center justify-center gap-2 rounded-lg bg-accent px-4 py-2.5 text-sm font-medium text-accent-ink transition hover:bg-accent-hover disabled:opacity-60"
              >
                <span>
                  {busy
                    ? mode === "login"
                      ? "Signing in..."
                      : "Creating account..."
                    : mode === "login"
                      ? "Sign in"
                      : "Create account"}
                </span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </button>
            </form>
          </section>
        </div>
      </main>
    </div>
  );
}
