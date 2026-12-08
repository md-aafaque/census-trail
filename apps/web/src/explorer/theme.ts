/**
 * Light or dark. The reader's choice is remembered; without one, the system setting applies.
 * An inline script in the root layout applies a remembered choice before the first paint.
 */
import { useCallback, useEffect, useState } from "react";
import type { Theme } from "@/design/palette";
import { THEME_KEY } from "./theme-script";

function stored(): Theme | null {
  try {
    const value = window.localStorage.getItem(THEME_KEY);
    return value === "light" || value === "dark" ? value : null;
  } catch {
    return null;
  }
}

function system(): Theme {
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export function useTheme(): [Theme, (theme: Theme) => void] {
  const [theme, setThemeState] = useState<Theme>(() => stored() ?? system());

  useEffect(() => {
    const query = window.matchMedia("(prefers-color-scheme: dark)");
    const follow = () => {
      if (!stored()) setThemeState(system());
    };
    query.addEventListener("change", follow);
    return () => query.removeEventListener("change", follow);
  }, []);

  const setTheme = useCallback((next: Theme) => {
    try {
      window.localStorage.setItem(THEME_KEY, next);
    } catch {
      // Storage can be unavailable (private modes); the choice then lasts for this visit.
    }
    document.documentElement.dataset.theme = next;
    setThemeState(next);
  }, []);

  return [theme, setTheme];
}
