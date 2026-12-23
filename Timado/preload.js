const { contextBridge, ipcRenderer } = require("electron");
contextBridge.exposeInMainWorld("timado", {
  send: (key, value) => ipcRenderer.send("action", key, value),
  listen: (fn) => ipcRenderer.on("packet", (_, packet) => fn(packet)),
});
