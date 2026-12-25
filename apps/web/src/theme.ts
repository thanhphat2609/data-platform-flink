// Light or dark: the person's choice, or the system's until they choose. tokens.css switches colors on
// <html data-theme>, which main.tsx sets before the first paint.
const KEY = "dpf.theme";
const system = window.matchMedia("(prefers-color-scheme: dark)");

export function isDark(): boolean {
  const choice = localStorage.getItem(KEY);
  return choice ? choice === "dark" : system.matches;
}

function apply() {
  document.documentElement.dataset.theme = isDark() ? "dark" : "light";
}

export function setTheme(choice: "light" | "dark") {
  localStorage.setItem(KEY, choice);
  apply();
}

export function initTheme() {
  apply();
  system.addEventListener("change", apply);
}
