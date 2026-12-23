import { getConf, api } from "./common.js";

const $ = (id) => document.getElementById(id);

(async () => {
  const c = await getConf();
  $("token").value = c.token;
  $("port").value = c.port;
})();

$("save").onclick = async () => {
  const token = $("token").value.trim();
  const port = parseInt($("port").value, 10) || 47321;
  await chrome.storage.local.set({ token, port });
  $("status").textContent = "Testing…";
  try {
    const st = await api("GET", "/state");
    $("status").textContent = st.app === "pomodoro"
      ? "Connected ✓" : "Something answered, but it isn't the Timado app.";
  } catch (e) {
    $("status").textContent =
      e.message === "unauthorized" ? "Wrong token. Copy it again from the app." :
      e.message === "no-token" ? "Paste the token first." :
      "Can't reach the app. Is Timado running?";
  }
};
