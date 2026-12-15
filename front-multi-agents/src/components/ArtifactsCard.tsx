import { useState } from "react";
import {
  Check,
  Copy,
  Download,
  ExternalLink,
  FileCode2,
  FileJson,
  Link2,
  PackageCheck,
} from "lucide-react";
import { api, ApiError } from "../lib/api";
import type { ArtifactDownload } from "../types/api";

interface ArtifactsCardProps {
  runId: string;
  artifacts: ArtifactDownload[];
  target: string | null;
  onOpenLiveApp: (runId: string) => void;
  onError: (message: string) => void;
}

const USAGE_SNIPPET = `import joblib
import pandas as pd

# Load the single end-to-end preprocessing + model pipeline
pipeline = joblib.load("pipeline.joblib")

# Pass raw feature columns directly (imputation & encoding run automatically)
predictions = pipeline.predict(pd.DataFrame([
    # {"feature_1": ..., "feature_2": ...}
]))
print(predictions)`;

export function ArtifactsCard({
  runId,
  artifacts,
  target,
  onOpenLiveApp,
  onError,
}: ArtifactsCardProps) {
  const [downloading, setDownloading] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [copiedLink, setCopiedLink] = useState(false);

  const shareUrl = `${window.location.origin}/s/${runId}`;

  async function handleCopyShareLink() {
    try {
      await navigator.clipboard.writeText(shareUrl);
      setCopiedLink(true);
      window.setTimeout(() => setCopiedLink(false), 1800);
    } catch {}
  }

  async function handleDownload(artifact: ArtifactDownload) {
    setDownloading(artifact.name);
    try {
      await api.downloadArtifact(artifact.download_url, artifact.name);
    } catch (err) {
      onError(err instanceof ApiError ? err.message : `Could not download ${artifact.name}.`);
    } finally {
      setDownloading(null);
    }
  }

  async function handleCopySnippet() {
    try {
      await navigator.clipboard.writeText(USAGE_SNIPPET);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // Ignore clipboard failures in insecure contexts.
    }
  }

  return (
    <section className="rounded-2xl border border-success/40 bg-surface p-5 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-line bg-transparent text-ink-secondary">
            <PackageCheck className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-sm font-semibold text-ink">Release Package Ready</h2>
            <p className="text-xs text-muted">
              Verified single scikit-learn pipeline{target ? ` for target "${target}"` : ""}.
            </p>
          </div>
        </div>
        <span className="rounded-full bg-success-soft px-2.5 py-1 text-[11px] font-semibold text-success">
          v1.0.0 verified
        </span>
      </div>

      {/* Live Deployed Model Link Banner */}
      <div className="mt-4 flex flex-col justify-between gap-3 rounded-xl border border-line bg-canvas p-3.5 sm:flex-row sm:items-center">
        <div className="min-w-0">
          <div className="text-xs font-semibold text-ink">Live Model Playground & API</div>
          <div className="mt-0.5 truncate font-mono text-[11px] text-muted">{shareUrl}</div>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <button
            type="button"
            onClick={() => void handleCopyShareLink()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-medium text-ink transition hover:bg-subtle"
          >
            {copiedLink ? (
              <>
                <Check className="h-3.5 w-3.5 text-success" aria-hidden="true" />
                <span className="text-success">Copied</span>
              </>
            ) : (
              <>
                <Link2 className="h-3.5 w-3.5 text-muted" aria-hidden="true" />
                <span>Copy link</span>
              </>
            )}
          </button>
          <button
            type="button"
            onClick={() => onOpenLiveApp(runId)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-accent px-3.5 py-1.5 text-xs font-semibold text-accent-ink transition hover:bg-accent-hover"
          >
            <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Open live app</span>
          </button>
        </div>
      </div>

      {/* Downloadable artifacts */}
      <ul className="mt-4 grid gap-2.5 sm:grid-cols-3">
        {artifacts.map((artifact) => {
          const isModel = artifact.name.endsWith(".joblib");
          const isBusy = downloading === artifact.name;
          return (
            <li
              key={artifact.name}
              className={`flex flex-col justify-between rounded-xl border p-3.5 transition ${
                isModel
                  ? "border-accent/40 bg-accent-soft/60"
                  : "border-line bg-canvas"
              }`}
            >
              <div className="flex items-start gap-2.5">
                {isModel ? (
                  <FileCode2 className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
                ) : (
                  <FileJson className="mt-0.5 h-4 w-4 shrink-0 text-muted" aria-hidden="true" />
                )}
                <div className="min-w-0">
                  <div className="truncate font-mono text-xs font-semibold text-ink">
                    {artifact.name}
                  </div>
                  <div className="mt-0.5 text-[11px] leading-snug text-muted">
                    {artifact.label}
                  </div>
                </div>
              </div>

              <button
                type="button"
                disabled={isBusy}
                onClick={() => handleDownload(artifact)}
                className={`mt-3 inline-flex w-full items-center justify-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition disabled:opacity-60 ${
                  isModel
                    ? "bg-accent text-accent-ink hover:bg-accent-hover"
                    : "border border-line bg-surface text-ink hover:bg-subtle"
                }`}
              >
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{isBusy ? "Downloading..." : "Download"}</span>
              </button>
            </li>
          );
        })}
      </ul>

      {/* Quick inference snippet */}
      <div className="mt-4 overflow-hidden rounded-xl border border-line bg-canvas">
        <div className="flex items-center justify-between border-b border-line px-3.5 py-2">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-muted">
            Inference example (Python)
          </span>
          <button
            type="button"
            onClick={handleCopySnippet}
            className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium text-muted transition hover:bg-subtle hover:text-ink"
          >
            {copied ? (
              <>
                <Check className="h-3.5 w-3.5 text-success" aria-hidden="true" />
                <span className="text-success">Copied</span>
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Copy</span>
              </>
            )}
          </button>
        </div>
        <pre className="overflow-x-auto p-3.5 font-mono text-xs leading-relaxed text-ink-secondary">
          <code>{USAGE_SNIPPET}</code>
        </pre>
      </div>
    </section>
  );
}
