import { hostOf, isLocked, isAllowed, fmtClock } from "./common.js";

// the blocked URL rides in the fragment; only ever navigate back to http(s)
const raw = location.hash.slice(1);
const target = hostOf(raw) ? raw : "";
const host = hostOf(target) || "(unknown site)";
const $ = (id) => document.getElementById(id);
$("host").textContent = host;

let last = null;            // { state, at } — at = when we received it
let reported = false;
let restoring = false;

async function refresh() {
  try {
    const r = await chrome.runtime.sendMessage({ type: "state" });
    last = { state: r.state, at: Date.now() };
  } catch {
    last = { state: null, at: Date.now() };
  }
  render();
}

function render() {
  if (!last) return;            // nothing heard from the app yet
  const st = last.state;
  const hostOk = st && isAllowed(hostOf(target) || "", st);
  if (!isLocked(st) || hostOk) {
    $("locked").style.display = "none";
    $("free").style.display = "block";
    $("freeTitle").textContent = hostOk ? "Unlocked" : st ? "Not locked" : "App not running";
    $("freeText").textContent = hostOk
      ? `${host} is allowed right now. Taking you back…`
      : st && st.running && st.phase !== "focus" ? "You're on a break. The lock is off."
      : st ? "No locked focus session is running." : "The Timado app isn't reachable, so nothing is locked.";
    // the background worker sends this tab back on its own; this is the fallback
    if (target && !restoring) { restoring = true; setTimeout(() => location.replace(target), 1500); }
    document.title = "Timado";
    return;
  }
  $("locked").style.display = "block";
  $("free").style.display = "none";
  if (!reported) {
    reported = true;
    chrome.runtime.sendMessage({ type: "blocked", host });
  }
  const left = st.paused ? st.remaining : st.remaining - (Date.now() - last.at) / 1000;
  $("clock").textContent = fmtClock(left);
  $("phase").textContent = st.paused ? "Focus · paused · still locked" : "Focus · locked";
  $("what").textContent = [st.activity, st.module].filter(Boolean).join("  ·  ");
  document.title = `${fmtClock(left)} · Locked`;
}

if (history.length > 1) {
  $("back").onclick = () => history.back();
} else {
  $("back").textContent = "Close tab";
  $("back").onclick = async () => chrome.tabs.remove((await chrome.tabs.getCurrent()).id);
}
$("need").onclick = () => {
  $("unlockBox").style.display = "block";
  $("need").style.display = "none";
  $("reason").focus();
};
$("cancel").onclick = () => {
  $("unlockBox").style.display = "none";
  $("need").style.display = "inline-block";
  $("err").textContent = "";
};
$("unlock").onclick = async () => {
  const reason = $("reason").value.trim();
  if (reason.length < 3) {
    $("err").textContent = "Give yourself an actual reason.";
    return;
  }
  $("unlock").disabled = true;
  const r = await chrome.runtime.sendMessage({ type: "unlock", host: hostOf(target), reason });
  $("unlock").disabled = false;
  if (r?.ok && target) location.replace(target);
  else $("err").textContent = r?.error || "Unlock failed.";
};
$("open").onclick = () => target && location.replace(target);

refresh();
setInterval(render, 250);    // smooth countdown
setInterval(refresh, 3000);  // re-sync with the app
