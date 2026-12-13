const STORAGE_KEY = "color-scheme";

export type ResolvedTheme = "light" | "dark";

function getSystemTheme(): ResolvedTheme {
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function getStoredOverride(): ResolvedTheme | null {
  try {
    const value = localStorage.getItem(STORAGE_KEY);
    return value === "light" || value === "dark" ? value : null;
  } catch {
    return null;
  }
}

export function getResolvedTheme(): ResolvedTheme {
  return getStoredOverride() ?? getSystemTheme();
}

export function applyThemeMeta(override: ResolvedTheme | null): void {
  const meta = document.querySelector<HTMLMetaElement>('meta[name="color-scheme"]');
  if (meta) {
    meta.content = override ?? "light dark";
  }
}

// Two-state toggle: switches to the opposite of the currently rendered scheme,
// and reverts to system default when toggling back to match the OS preference.
export function toggleTheme(): ResolvedTheme {
  const current = getResolvedTheme();
  const target: ResolvedTheme = current === "dark" ? "light" : "dark";
  const system = getSystemTheme();

  try {
    if (target === system) {
      localStorage.removeItem(STORAGE_KEY);
      applyThemeMeta(null);
    } else {
      localStorage.setItem(STORAGE_KEY, target);
      applyThemeMeta(target);
    }
  } catch {
    applyThemeMeta(target);
  }

  return target;
}
