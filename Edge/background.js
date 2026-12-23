// Timado Focus Lock — service worker.
//
// Every 2 s (while the app is reachable) it reads /state from the Timado app and:
//   * Lock mode: keeps Edge's blocking rules in sync with the allow list
//   * Both modes: logs which site you're on (only while Edge is the focused window)
// When the app is closed the loop stops; an alarm re-checks every 30 s.

import {
  api, hostOf, isFocus, isLocked, allowedDomains, blockedDomains, isAllowed, onBaseList,
  lockStyle,
} from "./common.js";

const POLL_MS = 2000;
const FLUSH_SECS = 60;           // long stays are logged in 60 s chunks
const BLOCKED_URL = chrome.runtime.getURL("blocked.html");
const RULE_REDIRECT = 1, RULE_ALLOW = 2;

let state = null;                // last /state from the app (null = unreachable)
let stateAt = 0;
let lastError = "";
let loopRunning = false;
let rulesKey = null;             // what the current blocking rules represent

// ---------------------------------------------------------------- loop
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function poll() {
  try {
    state = await api("GET", "/state");
    lastError = "";
  } catch (e) {
    state = null;
    lastError = e.message === "no-token" ? "no-token"
      : e.message === "unauthorized" ? "unauthorized" : "offline";
  }
  stateAt = Date.now();
  // the storage call also keeps the service worker alive while we loop
  await chrome.storage.session.set({ state, stateAt, lastError });
  await applyLock(state);
  await updateBadge(state);
  await trackTick(state);
  return state;
}

async function loop() {
  if (loopRunning) return;
  loopRunning = true;
  try {
    while (await poll()) await sleep(POLL_MS);
  } finally {
    loopRunning = false;
  }
}

function kick() { loop(); }      // never awaited: event handlers return quickly

chrome.alarms.create("kick", { periodInMinutes: 0.5 });
chrome.alarms.onAlarm.addListener(kick);
chrome.runtime.onStartup.addListener(kick);
chrome.runtime.onInstalled.addListener((d) => {
  kick();
  if (d.reason === "install") chrome.runtime.openOptionsPage();
});
chrome.storage.onChanged.addListener((ch, area) => {
  if (area === "local" && (ch.token || ch.port)) kick();
});
kick();

// ---------------------------------------------------------------- lock
async function applyLock(st) {
  const locked = isLocked(st);
  const style = lockStyle(st);
  const domains = locked ? allowedDomains(st) : [];
  const blocked = locked ? blockedDomains(st) : [];
  const key = locked ? `lock:${style}:${blocked.join(",")}:${domains.join(",")}` : "off";
  if (key === rulesKey) return;

  const addRules = [];
  // allow style: redirect everything; block style: redirect only the block list
  if (locked && (style === "allow" || blocked.length)) {
    const condition = { regexFilter: "^https?://.*", resourceTypes: ["main_frame"] };
    if (style === "block") condition.requestDomains = blocked;
    addRules.push({
      id: RULE_REDIRECT, priority: 1,
      action: { type: "redirect", redirect: { regexSubstitution: BLOCKED_URL + "#\\0" } },
      condition,
    });
    if (domains.length) {
      addRules.push({
        id: RULE_ALLOW, priority: 2, action: { type: "allow" },
        condition: { requestDomains: domains, resourceTypes: ["main_frame"] },
      });
    }
  }
  await chrome.declarativeNetRequest.updateDynamicRules({
    removeRuleIds: [RULE_REDIRECT, RULE_ALLOW], addRules,
  });
  const wasOff = rulesKey === null || rulesKey === "off";
  rulesKey = key;
  if (locked && wasOff) await sweepTabs(st);   // tabs already open when the lock began
  await restoreTabs(st);                        // lock ended / site unlocked
}

function blockedUrlFor(url) { return BLOCKED_URL + "#" + url; }

/** Send every blocker tab back to the page it was blocked from, once that page is
 *  reachable again: the focus session ended (break, Stop, app closed) or the site
 *  was unlocked. Runs on every rule change, so it also catches background tabs. */
async function restoreTabs(st) {
  const prefix = BLOCKED_URL + "#";
  const tabs = await chrome.tabs.query({});
  for (const t of tabs) {
    if (!t.url || !t.url.startsWith(prefix)) continue;
    const target = t.url.slice(prefix.length);
    const h = hostOf(target);
    if (h && (!isLocked(st) || isAllowed(h, st))) {
      chrome.tabs.update(t.id, { url: target }).catch(() => {});
    }
  }
}

async function sweepTabs(st) {
  const tabs = await chrome.tabs.query({});
  for (const t of tabs) {
    const h = hostOf(t.url || "");
    if (h && !isAllowed(h, st)) {
      chrome.tabs.update(t.id, { url: blockedUrlFor(t.url) }).catch(() => {});
    }
  }
}

// Belt and braces: catches back/forward-cache restores the rules can miss.
chrome.tabs.onUpdated.addListener((tabId, info) => {
  if (info.url && isLocked(state)) {
    const h = hostOf(info.url);
    if (h && !isAllowed(h, state)) {
      chrome.tabs.update(tabId, { url: blockedUrlFor(info.url) }).catch(() => {});
    }
  }
  if (info.url) trackTick(state);
});

// A tab opened BY an allow-listed page is allowed
// for the rest of the session. One hop only: the opener must be on the real list.
chrome.webNavigation.onCreatedNavigationTarget.addListener(async (d) => {
  if (!isLocked(state) || lockStyle(state) !== "allow") return;
  const host = hostOf(d.url);
  if (!host || isAllowed(host, state)) return;
  const src = await chrome.tabs.get(d.sourceTabId).catch(() => null);
  const opener = hostOf(src?.url || "");
  if (!opener || !onBaseList(opener, state)) return;
  try {
    const r = await api("POST", "/allow-child", { host, opener });
    if (r.ok) {
      await poll();                                   // rules now include it
      chrome.tabs.update(d.tabId, { url: d.url }).catch(() => {});
    }
  } catch { /* app unreachable: stays blocked */ }
});

// ---------------------------------------------------------------- tracking
// One open "segment" = the site you're on right now. It's closed (and sent to
// the app) when you switch site/tab, leave Edge, the session ends, or after 60 s.
async function getSeg() {
  return (await chrome.storage.session.get("seg")).seg || null;
}

async function activeHost() {
  const win = await chrome.windows.getLastFocused().catch(() => null);
  if (!win || !win.focused) return null;            // Edge isn't the window in front
  const [tab] = await chrome.tabs.query({ active: true, windowId: win.id });
  return tab ? hostOf(tab.url || "") : null;
}

async function flush(seg, now) {
  const secs = Math.round((now - seg.start) / 1000);
  if (secs >= 1) {
    try { await api("POST", "/visit", { host: seg.host, secs }); } catch { /* lost */ }
  }
}

let tracking = Promise.resolve();
function trackTick(st) {                            // serialized: no double flushes
  tracking = tracking.then(() => trackStep(st)).catch(() => {});
  return tracking;
}

async function trackStep(st) {
  const now = Date.now();
  const seg = await getSeg();
  const active = isFocus(st) && !st.paused;
  const host = active ? await activeHost() : null;
  const sid = st?.session_id || null;

  if (seg && seg.host === host && seg.sid === sid && host) {
    if ((now - seg.start) / 1000 >= FLUSH_SECS) {
      await flush(seg, now);
      await chrome.storage.session.set({ seg: { ...seg, start: now } });
    }
    return;
  }
  if (seg) await flush(seg, now);
  await chrome.storage.session.set({ seg: host ? { host, sid, start: now } : null });
}

chrome.tabs.onActivated.addListener(() => trackTick(state));
chrome.windows.onFocusChanged.addListener(() => trackTick(state));

// ---------------------------------------------------------------- badge
async function updateBadge(st) {
  let text = "", color = "#35605a";
  if (st && st.running) {
    const mins = Math.max(1, Math.ceil(st.remaining / 60));
    text = st.paused ? "II" : String(mins);
    if (st.paused) color = "#6b818c";
    else if (isLocked(st)) color = "#31e981";
    else if (st.phase !== "focus") color = "#6b818c";
  } else if (lastError === "no-token" || lastError === "unauthorized") {
    text = "!"; color = "#7b5e7b";
  }
  await chrome.action.setBadgeText({ text });
  await chrome.action.setBadgeBackgroundColor({ color });
  if (chrome.action.setBadgeTextColor) {
    await chrome.action.setBadgeTextColor({ color: color === "#31e981" ? "#00120b" : "#ffffff" });
  }
}

// ---------------------------------------------------------------- messages
chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  (async () => {
    switch (msg?.type) {
      case "state":
        if (!state || Date.now() - stateAt > 3000) await poll();
        kick();
        return reply({ state, stateAt, lastError });
      case "unlock": {
        try {
          const r = await api("POST", "/unlock", { host: msg.host, reason: msg.reason });
          if (r.ok) await poll();
          return reply(r);
        } catch (e) {
          return reply({ ok: false, error: "Can't reach the Timado app." });
        }
      }
      case "blocked":
        api("POST", "/event", { type: "blocked", host: msg.host }).catch(() => {});
        return reply({ ok: true });
      default:
        return reply({ ok: false });
    }
  })();
  return true; // async reply
});
