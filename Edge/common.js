// Shared helpers for the service worker and extension pages.

export const DEFAULTS = { port: 47321, token: "" };

export async function getConf() {
  const c = await chrome.storage.local.get(["port", "token"]);
  return { ...DEFAULTS, ...c };
}

/** Call the Timado app's local server. Throws on any failure. */
export async function api(method, path, body) {
  const { port, token } = await getConf();
  if (!token) throw new Error("no-token");
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), 2500);
  try {
    const headers = { "X-Pomo-Token": token };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    const r = await fetch(`http://127.0.0.1:${port}${path}`, {
      method, headers, cache: "no-store", signal: ctl.signal,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (r.status === 401) throw new Error("unauthorized");
    if (!r.ok) throw new Error(`http-${r.status}`);
    return await r.json();
  } finally {
    clearTimeout(timer);
  }
}

/** Hostname of an http(s) URL, else null (edge://, file://, new tab...). */
export function hostOf(url) {
  try {
    const u = new URL(url);
    return u.protocol === "http:" || u.protocol === "https:" ? u.hostname.toLowerCase() : null;
  } catch {
    return null;
  }
}

/** "*.example.com" -> "example.com". A domain also covers its subdomains,
 *  which is how Edge's blocking rules (requestDomains) match too. */
export const domainOf = (pattern) => pattern.replace(/^\*\./, "").toLowerCase();
export const domainMatch = (host, d) => host === d || host.endsWith("." + d);

export function isFocus(st) {
  return !!(st && st.running && st.phase === "focus");
}
export function isLocked(st) {
  return isFocus(st) && st.browser_mode === "lock";
}

const uniq = (xs) => [...new Set(xs.map(domainOf))].sort();

/** "allow" = block everything except the allow list (default)
 *  "block" = allow everything except the block list */
export const lockStyle = (st) => (st?.lock_style === "block" ? "block" : "allow");

/** Allow style: allow list + tabs opened from it + unlocks. Block style: unlocks. */
export function allowedDomains(st) {
  if (!st) return [];
  const unlocked = (st.unlocks || []).map((u) => u.host);
  if (lockStyle(st) === "block") return uniq(unlocked);
  return uniq([...(st.allow || []), ...(st.session_allow || []), ...unlocked]);
}

/** Block style only: the domains to block. */
export function blockedDomains(st) {
  return st && lockStyle(st) === "block" ? uniq(st.block || []) : [];
}

export function isAllowed(host, st) {
  if (allowedDomains(st).some((d) => domainMatch(host, d))) return true;   // unlocked / listed
  if (lockStyle(st) === "block") return !blockedDomains(st).some((d) => domainMatch(host, d));
  return false;
}

/** Only the real allow list (used for the one-hop "opened from" rule). */
export function onBaseList(host, st) {
  return (st?.allow || []).map(domainOf).some((d) => domainMatch(host, d));
}

export function fmtClock(secs) {
  secs = Math.max(0, Math.ceil(secs));
  const m = Math.floor(secs / 60), s = secs % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}
