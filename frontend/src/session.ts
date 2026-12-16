// Fragments never travel in HTTP requests. Clear the launch URL immediately.
const prefix = "#tempo=";
let token = location.hash.startsWith(prefix) ? location.hash.slice(prefix.length) : "";
if (token) history.replaceState(null, "", location.pathname);
try {
  if (token) sessionStorage.setItem("tempo-session", token);
  else token = sessionStorage.getItem("tempo-session") ?? "";
} catch {
  // Private webviews may disable storage. The in-memory token still works.
}

export function apiFetch(path: string, options: RequestInit = {}) {
  const url = new URL(path, location.origin);
  if (url.origin !== location.origin || !url.pathname.startsWith("/api/"))
    throw new Error("Expected a local Tempo request.");
  const headers = new Headers(options.headers);
  headers.set("Authorization", "Bearer " + token);
  return fetch(url, { ...options, headers, redirect: "error", credentials: "omit" });
}
