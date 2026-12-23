const {
  app,
  BrowserWindow,
  ipcMain,
  dialog,
  Tray,
  Menu,
  nativeImage,
  Notification,
  shell,
  clipboard,
} = require("electron");
const fs = require("node:fs"),
  path = require("node:path"),
  { spawn, spawnSync } = require("node:child_process");
const file = (...parts) => path.join(__dirname, ...parts);
let win,
  child,
  tray,
  timer,
  closing = false,
  errors = "";
const clockGlyphs = [
  "111101101101111", // 0
  "010110010010111",
  "111001111100111",
  "111001111001111",
  "101101111001001",
  "111100111001111",
  "111100111101111",
  "111001001001001",
  "111101111101111",
  "111101111001111", // 9
];
let trayMinutes;
function updateTray() {
  if (!tray) return;
  const { remaining, mode, paused } = timer;
  const minutes = Math.floor(remaining / 60);
  const pad = (n) => String(n).padStart(2, "0");
  const fullTime = pad(minutes) + ":" + pad(remaining % 60);
  const wholeMinutes = Math.ceil(remaining / 60);
  tray.setToolTip("Timado • " + fullTime + " • " + mode.replace("_", " ") +
    (paused ? " • paused" : ""));
  if (trayMinutes === wholeMinutes) return;

  // Draw pixel-aligned digits for the 16 px Windows tray slot.
  const size = 16;
  const scale = 2;
  const width = size * scale;
  const bitmap = Buffer.alloc(width * width * 4);
  function pixel(x, y, color) {
    for (let dy = 0; dy < scale; dy++)
      for (let dx = 0; dx < scale; dx++)
        bitmap.writeUInt32LE(color, (((y * scale + dy) * width) + x * scale + dx) * 4);
  }
  for (let y = 1; y < size - 1; y++)
    for (let x = 0; x < size; x++)
      pixel(x, y, 0xff23232e);

  const digits = String(wholeMinutes);
  const cellWidth = Math.max(1, 4 - digits.length);
  const cellHeight = 2;
  const gap = cellWidth === 1 ? 1 : 2;
  const textWidth = digits.length * 3 * cellWidth + (digits.length - 1) * gap;
  let x = Math.floor((size - textWidth) / 2);
  const y = (size - 5 * cellHeight) / 2;
  const textColor = 0xfff5f5fa;
  for (const digit of digits) {
    const glyph = clockGlyphs[Number(digit)];
    for (let i = 0; i < glyph.length; i++) {
      if (glyph[i] !== "1") continue;
      const left = x + (i % 3) * cellWidth;
      const top = y + Math.floor(i / 3) * cellHeight;
      for (let dy = 0; dy < cellHeight; dy++)
        for (let dx = 0; dx < cellWidth; dx++)
          pixel(left + dx, top + dy, textColor);
    }
    x += 3 * cellWidth + gap;
  }
  tray.setImage(nativeImage.createFromBitmap(bitmap, { width, height: width, scaleFactor: scale }));
  trayMinutes = wholeMinutes;
}
const send = (packet) => {
  if (win && !win.isDestroyed()) win.webContents.send("packet", packet);
};
const command = (...args) => {
  if (child?.stdin.writable) child.stdin.write(JSON.stringify(args) + "\n");
};
const show = () => {
  win.restore();
  win.show();
  win.focus();
};
let completion;
function showCompletion(phase, message) {
  if (closing || win.isDestroyed()) return;
  if (completion) completion.destroy();
  const popup = new BrowserWindow({
    width: 400,
    height: 246,
    useContentSize: true,
    show: false,
    alwaysOnTop: true,
    resizable: false,
    minimizable: false,
    maximizable: false,
    icon: file("icon.png"),
    backgroundColor: "#19191f",
    webPreferences: { sandbox: true, contextIsolation: true },
  });
  completion = popup;
  popup.once("closed", () => {
    if (completion === popup) completion = null;
  });
  popup.once("ready-to-show", () => {
    if (completion === popup && !closing) popup.showInactive();
  });
  popup.loadFile(file("completion.html"), { query: { phase, message } });
}
const themeFolder = file("themes");
function themes() {
  const list = [];
  for (const item of fs.readdirSync(themeFolder, { withFileTypes: true })) {
    if (!item.isDirectory()) continue;
    const dir = path.join(themeFolder, item.name);
    try {
      const manifest = JSON.parse(
        fs.readFileSync(path.join(dir, "manifest.json"), "utf8"),
      );
      const css = fs.readFileSync(path.join(dir, "theme.css"), "utf8");
      list.push({
        id: item.name,
        name: String(manifest.name || item.name),
        css,
      });
    } catch (e) {
      console.warn(e.message);
    }
  }
  send({ themes: list });
}
async function action(_, key, val) {
  try {
    if (key === "import") {
      const {
        filePaths: [dir],
      } = await dialog.showOpenDialog(win, {
        properties: ["openDirectory"],
        title: "Choose a folder containing theme.css and manifest.json",
      });
      if (!dir) return;
      const name = JSON.parse(
        fs.readFileSync(path.join(dir, "manifest.json"), "utf8"),
      ).name;
      const css = fs.readFileSync(path.join(dir, "theme.css"), "utf8");
      if (typeof name !== "string" || !name.trim() || !css.trim())
        throw Error("Theme needs a name and CSS.");
      const id = require("node:crypto").randomUUID();
      fs.mkdirSync(file("themes", id));
      for (const f of ["theme.css", "manifest.json"])
        fs.copyFileSync(path.join(dir, f), file("themes", id, f));
      themes();
      command("settings", { theme: id });
    } else if (key === "themes") themes();
    else if (key === "folder") {
      const error = await shell.openPath(
        file(val === "themes" ? "themes" : "data"),
      );
      if (error) throw Error(error);
    } else if (key === "token") {
      clipboard.writeText(
        JSON.parse(fs.readFileSync(file("data", "server.json"), "utf8")).token,
      );
      send({ notice: "Extension token copied" });
    } else if (key === "audio") {
      const {
        filePaths: [music_file],
      } = await dialog.showOpenDialog(win, {
        filters: [{ name: "Local audio", extensions: ["mp3", "ogg", "wav"] }],
      });
      if (music_file) command("settings", { music_file });
    } else if (
      [
        "select",
        "toggle",
        "stop",
        "skip",
        "section",
        "rename",
        "addActivity",
        "renameActivity",
        "removeActivity",
        "restore",
        "archive",
        "group",
        "renameGroup",
        "ungroup",
        "module",
        "move",
        "flag",
        "done",
        "volume",
        "volumePreview",
        "settings",
        "report",
        "refresh",
      ].includes(key)
    ) {
      if (key === "settings") delete val.music_file;
      command(key, val);
    }
  } catch (e) {
    send({ error: e.message });
  }
}
function launch() {
  const candidates = process.env.TIMADO_PYTHON
    ? [[process.env.TIMADO_PYTHON]]
    : process.platform === "win32"
      ? [["py", "-3"], ["python"]]
      : [["python3"], ["python"]];
  const python = candidates.find(
    ([p, ...args]) =>
      spawnSync(
        p,
        [...args, "-c", "import sys;sys.exit(sys.version_info < (3,9))"],
        { windowsHide: true },
      ).status === 0,
  );
  if (!python) {
    dialog.showErrorBox("Timado", "Install Python 3.9+ and add it to PATH.");
    app.exit(1);
    return;
  }
  child = spawn(python[0], [...python.slice(1), "-u", file("backend.py")], {
    cwd: __dirname,
    windowsHide: true,
    env: { ...process.env, PYTHONUTF8: "1" },
  });
  child.stderr.on("data", (b) => (errors = (errors + b).slice(-1800)));
  child.stdin.on("error", (e) => (errors = e.message));
  child.on("error", (e) => (errors = e.message));
  child.on("close", () => {
    if (!closing)
      dialog.showErrorBox(
        "Timado backend stopped",
        errors || "Restart Timado.",
      );
    app.exit(closing ? 0 : 1);
  });
  require("node:readline")
    .createInterface({ input: child.stdout })
    .on("line", (line) => {
      let packet;
      try {
        packet = JSON.parse(line);
      } catch {
        return;
      }
      if (packet.timer) {
        timer = packet.timer;
        updateTray();
      }
      if (packet.phaseEnded) {
        showCompletion(packet.phaseEnded, packet.message);
        return;
      }
      if (packet.notice && !win.isFocused() && Notification.isSupported())
        new Notification({
          title: "Timado",
          body: packet.notice,
          silent: true,
        }).show();
      send(packet);
    });
}
function init() {
  fs.mkdirSync(themeFolder, { recursive: true });
  win = new BrowserWindow({
    width: 1240,
    height: 820,
    minWidth: 940,
    minHeight: 670,
    icon: file("icon.png"),
    backgroundColor: "#191922",
    webPreferences: {
      preload: file("preload.js"),
      sandbox: true,
      contextIsolation: true,
      nodeIntegration: false,
    },
  });
  Menu.setApplicationMenu(null);
  win.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  win.webContents.on("will-navigate", (e) => e.preventDefault());
  win.webContents.on("before-input-event", (e, k) => {
    if ((k.control || k.meta) && k.shift && k.key.toLowerCase() === "r") {
      e.preventDefault();
      command("settings", { theme: "", appearance: "dark", snippet: "" });
    }
  });
  ipcMain.on("action", action);
  win.webContents.on("did-finish-load", () => {
    themes();
    if (!child) launch();
    else command("refresh");
  });
  win.loadFile(file("index.html"));
  try {
    tray = new Tray(
      nativeImage
        .createFromPath(file("icon.png"))
        .resize({ width: 20, height: 20 }),
    );
    tray.on("click", show);
    tray.setContextMenu(
      Menu.buildFromTemplate([
        { label: "Open Timado", click: show },
        { label: "Start / pause", click: () => command("toggle") },
        { label: "Stop", click: () => command("stop") },
        { label: "Quit", click: () => win.close() },
      ]),
    );
    win.on("minimize", () => {
      if (process.platform === "win32") win.hide();
    });
  } catch (e) {
    console.warn(e.message);
  }
  win.on("close", (e) => {
    if (!child || closing) return;
    e.preventDefault();
    let save = false;
    if (timer?.running && timer.mode === "focus") {
      const choice = dialog.showMessageBoxSync(win, {
        message: "End your focus session?",
        detail: "Saving uses your minimum log duration.",
        buttons: ["Save and quit", "Discard and quit", "Cancel"],
        cancelId: 2,
      });
      if (choice === 2) return;
      save = choice === 0;
    }
    closing = true;
    command("quit", save);
  });
}
if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on("second-instance", () => {
    if (win) show();
  });
  app.whenReady().then(init);
}
