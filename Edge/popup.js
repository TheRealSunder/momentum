import { fmtClock, isLocked } from "./common.js";

const $ = (id) => document.getElementById(id);
$("opts").onclick = () => chrome.runtime.openOptionsPage();

let last = null;

async function refresh() {
  const r = await chrome.runtime.sendMessage({ type: "state" }).catch(() => null);
  last = { ...r, at: Date.now() };
  render();
}

function render() {
  const st = last?.state;
  const err = last?.lastError;
  $("dot").className = "dot" + (st?.running && !st.paused ? "" : " off");
  if (!st) {
    $("phase").textContent = err === "no-token" ? "Not set up" :
      err === "unauthorized" ? "Wrong token" : "App not running";
    $("clock").textContent = "";
    $("what").textContent = err === "offline" ? "Start Timado to connect." :
      "Paste the token from the app's Settings.";
    $("mode").textContent = "";
    return;
  }
  const names = { focus: "Focus", short_break: "Short break", long_break: "Long break" };
  if (!st.running) {
    $("phase").textContent = "Idle";
    $("clock").textContent = "";
    $("what").textContent = "No session running.";
    $("mode").textContent = "Connected";
    return;
  }
  const left = st.paused ? st.remaining : st.remaining - (Date.now() - last.at) / 1000;
  $("phase").textContent = names[st.phase] + (st.paused ? " · paused" : "");
  $("clock").textContent = fmtClock(left);
  $("what").textContent = st.phase === "focus"
    ? [st.activity, st.module].filter(Boolean).join("  ·  ") : "Lock is off during breaks.";
  $("mode").textContent = st.phase !== "focus" ? "" : isLocked(st) ? "Lock mode" : "Track mode";
}

refresh();
setInterval(render, 250);
setInterval(refresh, 2000);
