"use client";

import {
  createContext,
  useCallback,
  useContext,
  useLayoutEffect,
  useMemo,
  useSyncExternalStore,
  type ReactNode,
} from "react";

/**
 * Global day/night theme.
 *
 * - Single source of truth: `data-theme="light|dark"` on <html> + a persisted
 *   value in `localStorage`. CSS token overrides react to the attribute, so no
 *   page needs its own theme logic.
 * - Built on `useSyncExternalStore`: server snapshot is always `"light"`, so
 *   SSR + hydration match; the client re-reads persisted state after mount
 *   with no hydration mismatch. No `setState` inside effects.
 * - No flash: a blocking inline script (rendered in <head>, see
 *   app/layout.tsx) applies the stored theme before first paint; a
 *   `useLayoutEffect` re-applies `data-theme` before paint (and after React
 *   StrictMode dev remounts). <html> carries `suppressHydrationWarning`.
 * - Persistence: `localStorage` under `THEME_STORAGE_KEY`; survives
 *   navigation, reloads and reopening in the same browser. Cross-tab synced
 *   via the `storage` event. All storage access is wrapped in try/catch.
 */

export type Theme = "light" | "dark";

export const THEME_STORAGE_KEY = "niveshaksh-theme";
export const DEFAULT_THEME: Theme = "light";

const THEMES: readonly Theme[] = ["light", "dark"];

export function isTheme(value: unknown): value is Theme {
  return typeof value === "string" && (THEMES as readonly string[]).includes(value);
}

/* ----------------------------- external store ---------------------------- */

let currentTheme: Theme | null = null;
const listeners = new Set<() => void>();

function emitChange(): void {
  for (const listener of listeners) listener();
}

function readStoredTheme(): Theme | null {
  try {
    const stored = window.localStorage.getItem(THEME_STORAGE_KEY);
    return isTheme(stored) ? stored : null;
  } catch {
    return null;
  }
}

function persistTheme(theme: Theme): void {
  try {
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    // Storage unavailable (private mode / disabled): theme still applies for
    // this session; nothing else depends on persistence.
  }
}

function applyTheme(theme: Theme): void {
  const root = document.documentElement;
  root.setAttribute("data-theme", theme);
  root.style.colorScheme = theme;
}

/** Seed cache once from storage / the attribute the inline script set. */
function getSnapshot(): Theme {
  if (currentTheme === null) {
    currentTheme =
      readStoredTheme() ??
      (document.documentElement.getAttribute("data-theme") === "dark"
        ? "dark"
        : DEFAULT_THEME);
  }
  return currentTheme;
}

function getServerSnapshot(): Theme {
  return DEFAULT_THEME;
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);

  const onStorage = (event: StorageEvent) => {
    if (event.key !== THEME_STORAGE_KEY) return;
    if (!isTheme(event.newValue)) return;
    currentTheme = event.newValue;
    applyTheme(currentTheme);
    emitChange();
  };

  window.addEventListener("storage", onStorage);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", onStorage);
  };
}

const noopSubscribe = (): (() => void) => () => {};
const alwaysTrue = (): boolean => true;
const alwaysFalse = (): boolean => false;

function setThemeStore(theme: Theme): void {
  currentTheme = theme;
  applyTheme(theme);
  persistTheme(theme);
  emitChange();
}

/* ------------------------------ theme script ----------------------------- */

/**
 * Inline script executed synchronously during HTML parsing, before first
 * paint, applying the persisted theme with no visible flash. Dependency free,
 * try/catch guarded. Stringified into app/layout.tsx.
 */
export const THEME_INIT_SCRIPT = `(function(){try{var k=${JSON.stringify(
  THEME_STORAGE_KEY,
)};var t=window.localStorage.getItem(k);if(t!=="light"&&t!=="dark"){t=${JSON.stringify(
  DEFAULT_THEME,
)};}document.documentElement.setAttribute("data-theme",t);document.documentElement.style.colorScheme=t;}catch(e){try{document.documentElement.setAttribute("data-theme",${JSON.stringify(
  DEFAULT_THEME,
)});}catch(_){}}})();`;

/* ------------------------------- provider -------------------------------- */

export type ThemeContextValue = {
  theme: Theme;
  /** True once rendering on the client (server snapshot vs client snapshot). */
  mounted: boolean;
  setTheme: (theme: Theme) => void;
  toggleTheme: () => void;
};

const ThemeContext = createContext<ThemeContextValue | null>(null);

export function ThemeProvider({ children }: { children: ReactNode }) {
  const theme = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
  const mounted = useSyncExternalStore(noopSubscribe, alwaysTrue, alwaysFalse);

  // Re-apply the attribute before paint (and after StrictMode remounts). This
  // syncs React state with the external DOM system; it does not set state.
  useLayoutEffect(() => {
    applyTheme(theme);
  }, [theme]);

  const setTheme = useCallback((next: Theme) => {
    setThemeStore(next);
  }, []);

  const toggleTheme = useCallback(() => {
    setThemeStore(getSnapshot() === "dark" ? "light" : "dark");
  }, []);

  const value = useMemo<ThemeContextValue>(
    () => ({ theme, mounted, setTheme, toggleTheme }),
    [theme, mounted, setTheme, toggleTheme],
  );

  return (
    <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>
  );
}

export function useTheme(): ThemeContextValue {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error("useTheme must be used within a ThemeProvider.");
  }
  return context;
}
