const $ = (q) => document.querySelector(q),
  send = window.timado.send;
const h = (v) =>
  String(v ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const sum = (rows) => rows.reduce((n, r) => n + r.actual_min, 0);
const fmt = (n) =>
  Math.round(n) >= 60
    ? Math.floor(Math.round(n) / 60) + "h " + (Math.round(n) % 60) + "m"
    : Math.round(n) + "m";
const iso = (d) =>
  [d.getFullYear(), pad(d.getMonth() + 1), pad(d.getDate())].join("-");
const pad = (n) => String(n).padStart(2, "0");
<<<<<<< HEAD
const activities = ["Reading", "Assessment", "Methodology"];
=======
>>>>>>> origin/master
const modes = {
  focus: "Focus",
  short_break: "Short break",
  long_break: "Long break",
};
const icons = {
  Focus:
    "M9 2h6M12 2v3M19 7l2-2M12 9v4l3 2 M20 13a8 8 0 1 1-16 0 8 8 0 1 1 16 0",
  Insights: "M4 20V10M12 20V4M20 20V14",
<<<<<<< HEAD
=======
  Sections: "M3 5h7l2 3h9v12H3ZM7 12h10M7 16h6",
>>>>>>> origin/master
  Calendar: "M4 5H20V21H4ZM4 10H20M8 3V7M16 3V7",
  Review: "M5 21V4Q9 1 13 4T21 4V14Q17 17 13 14T5 14",
  Themes:
    "M12 2a10 10 0 0 0 0 20c6 0-2-7 5-7s6-13-5-13ZM7 10h.5M11 6h.5M16 8h.5M7 15h.5",
  Settings: "M3 6h4m4 0h10M3 17h10m4 0h4M7 4h4v4H7zM13 15h4v4h-4z",
  left: "M3 4h18v16H3zM9 4v16",
  right: "M3 4h18v16H3zM15 4v16",
  flame: "M12 2c1 6-6 7-4 12-2-1-2-3-2-4-5 8 2 12 6 12 8 0 11-9 4-15 0 3-1 4-2 4 1-4 0-7-2-9Z",
  plus: "M5 12h14M12 5v14",
  folder: "M3 6V4h7l2 3h9v13H3Z M12 10v7M8.5 13.5h7",
  book: "M3 4q5-2 9 1 4-3 9-1v15q-5-2-9 1-4-3-9-1ZM12 5v15",
  play: "M7 4l12 8-12 8Z",
  pause: "M8 5v14M16 5v14",
  stop: "M6 6h12v12H6z",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6",
  music:
    "M9 17V5l11-2v12M9 17a3 3 0 1 1-6 0 3 3 0 1 1 6 0M20 15a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
};
const icon = (k) =>
  '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="' +
  icons[k] +
  '"/></svg>';
const btn = (a, label, v = "", cls = "", attrs = "") =>
  '<button type="button" class="' +
  cls +
  '" data-a="' +
  a +
  '" data-v="' +
  h(v) +
  '" ' +
  attrs +
  ">" +
  label +
  "</button>";
const options = (list, v) =>
  list
    .map(
      (x) =>
        "<option " + (x === v ? "selected" : "") + ">" + h(x) + "</option>",
    )
    .join("");
const row = (title, control) =>
  '<div class="setting-item"><span>' +
  h(title) +
  "</span>" +
  control +
  "</div>";
let d,
  t,
  s,
  themes = [],
  page = "Focus",
  search = "",
  report,
  range = "Last 7 days",
  chart = "Module",
  date = new Date(),
  day = iso(date),
  toastId;
const main = $("main"),
  dlg = $("dialog");
function toast(msg) {
  $("#toast").textContent = msg;
  $("#toast").hidden = false;
  clearTimeout(toastId);
  toastId = setTimeout(() => ($("#toast").hidden = true), 4200);
}
let lastCSS;
function style() {
  if (!s) return;
  document.body.className =
    "is-desktop theme-" + (s.appearance === "light" ? "light" : "dark");
  const css =
    (themes.find((x) => x.id === s.theme)?.css || "") +
    "\n" +
    (s.snippet || "");
  if (lastCSS !== css) {
    const sheet = new CSSStyleSheet();
    sheet.replaceSync(css);
    document.adoptedStyleSheets = [sheet];
    lastCSS = css;
  }
}
function groups() {
  return Object.entries(d.sections[d.section].subsections);
}
function info(sec = d.section, mod = d.module) {
  return d.meta[sec]?.[mod] || {};
}
function flags(all = false) {
  const list = [];
  for (const sec of all ? Object.keys(d.sections) : [d.section]) {
    for (const mod of all ? Object.keys(d.meta[sec] || {}) : [d.module]) {
      (info(sec, mod).flags || []).forEach((flag, i) =>
        list.push(
          '<div class="flag">' +
            btn(
              "done",
              "✓",
              JSON.stringify([sec, mod, i]),
              "tiny",
              'title="Mark done"',
            ) +
            "<div>" +
            (all
              ? btn(
                  "jump",
                  h(sec + " / " + mod),
                  JSON.stringify([sec, mod]),
                  "link",
                )
              : "") +
            "<div>" +
            h(flag) +
            "</div></div></div>",
        ),
      );
    }
  }
  return (
    list.join("") ||
    '<p class="empty">No open flags' + (all ? "" : " for this module") + ".</p>"
  );
}
function modules() {
  const el = $("#modules"),
    scroll = el.scrollTop;
  el.innerHTML =
    [["", d.sections[d.section].modules], ...groups()]
      .map(([name, items]) => {
        const visible = items.filter((m) =>
          m.toLowerCase().includes(search.toLowerCase()),
        );
        return (
<<<<<<< HEAD
          (name && !search
            ? '<div class="group">' +
              h(name) +
=======
          '<div class="module-zone" data-group="' + h(name) + '">' +
          (name || groups().length
            ? '<div class="group">' +
              "<span>" + h(name || "Ungrouped") + "</span>" +
              (name ? '<div class="actions">' +
              btn("module", icon("plus"), name, "tiny", 'title="New module in this submodule" aria-label="Add module to ' + h(name) + '"') +
>>>>>>> origin/master
              btn(
                "ungroup",
                "×",
                name,
                "tiny",
<<<<<<< HEAD
                'title="Remove group and keep modules"',
              ) +
=======
                'title="Remove submodule and keep modules"',
              ) + "</div>" : "") +
>>>>>>> origin/master
              "</div>"
            : "") +
          visible
            .map((m) => {
              const mins = sum(
                d.rows.filter((r) => r.section === d.section && r.module === m),
              );
              return btn(
                "pick",
                icon("book") +
                  "<span>" +
                  h(m) +
                  "</span><small>" +
<<<<<<< HEAD
                  (info(d.section, m).methodology ? "✓ " : "") +
=======
>>>>>>> origin/master
                  (info(d.section, m).flags?.length ? "⚑ " : "") +
                  (mins ? fmt(mins) : "") +
                  "</small>",
                m,
                "nav-file-title " + (m === d.module ? "is-active" : ""),
<<<<<<< HEAD
                'title="' + h(m) + '"',
              );
            })
            .join("")
        );
      })
      .join("") || '<p class="empty">No modules found.</p>';
=======
                'draggable="true" title="' + h(m) + '"',
              );
            })
            .join("") +
          (name && !items.length ? '<div class="drop-hint">Drop modules here</div>' : "") +
          "</div>"
        );
      })
      .join("");
  if (!el.querySelector("[data-a=pick]"))
    el.insertAdjacentHTML("afterbegin", '<p class="empty">No modules found.</p>');
>>>>>>> origin/master
  el.scrollTop = scroll;
  if (!search && el.querySelector(".is-active"))
    el.querySelector(".is-active").scrollIntoView({ block: "nearest" });
}
function render() {
  if (!d) return;
  style();
<<<<<<< HEAD
  $("nav").innerHTML = ["Focus", "Insights", "Calendar", "Review", "Themes", "Settings"]
=======
  $("nav").innerHTML = ["Focus", "Sections", "Insights", "Calendar", "Review", "Themes", "Settings"]
>>>>>>> origin/master
    .map((k) => btn("page", icon(k) + "<span>" + k + "</span>", k,
      page === k ? "is-active" : "", 'aria-label="' + k + '"' +
      (page === k ? ' aria-current="page"' : "")))
    .join("");
  const scroll = $("#modules")?.scrollTop || 0;
  $("aside").innerHTML =
    `<div class="brand">${icon("Focus")}Timado</div>
<<<<<<< HEAD
    <div class="section-picker"><select id="section" aria-label="Study section">
    ${options(Object.keys(d.sections), d.section)}</select>
    ${btn("manage", "•••", "", "tiny", 'title="Manage sections" aria-label="Manage sections"')}</div>
    <div class="search">${icon("search")}
    <input type="search" placeholder="Find a module" aria-label="Find a module" value="${h(search)}" id="search"></div>
    <div class="label">Modules <div class="actions">
    ${btn("group", icon("folder"), "", "tiny", 'title="New group" aria-label="New group"')}
=======
    <div class="section-picker"><select id="section" aria-label="Section">
    ${options(Object.keys(d.sections), d.section)}</select>
    ${btn("section", icon("plus"), "", "tiny", 'title="New section" aria-label="New section"')}</div>
    <div class="search">${icon("search")}
    <input type="search" placeholder="Find a module" aria-label="Find a module" value="${h(search)}" id="search"></div>
    <div class="label">Modules <div class="actions">
    ${btn("group", icon("folder"), "", "tiny", 'title="New submodule" aria-label="New submodule"')}
>>>>>>> origin/master
    ${btn("module", icon("plus"), "", "tiny", 'title="New module" aria-label="New module"')}</div></div>
    <div id="modules" class="nav-files-container"></div>
    <section class="daily"><div class="label">Daily goal <span id="percent"></span></div>
    <div id="goal"></div><div class="bar"><i id="progress"></i></div>
    <div class="pair"><span id="count"></span><span>${icon("flame")}${d.stats.streak} day streak</span></div></section>`;
  $("#modules").scrollTop = scroll;
  modules();
  const panelButton = (side, name) => btn("panel", icon(side), side, "tiny",
    `title="Toggle ${name}" aria-label="Toggle ${name}" aria-expanded="${!document.body.hasAttribute("data-hide-" + side)}"`);
  const top = `<header>${panelButton("left", "modules")}<h1>${page}</h1>
    <span>${new Date().toLocaleDateString("en", {
      weekday: "long", month: "long", day: "numeric",
    })}</span>${page === "Focus" ? panelButton("right", "module details") : ""}</header>`;
  main.innerHTML =
    top + '<div class="view-content">' +
    {
      Focus: focus,
<<<<<<< HEAD
=======
      Sections: sections,
>>>>>>> origin/master
      Themes: appearance,
      Settings: settings,
      Insights: insights,
      Calendar: calendar,
      Review: () =>
        "<article><h2>Open review flags</h2>" + flags(true) + "</article>",
    }[page]() +
    "</div>";
  tick();
}
<<<<<<< HEAD
=======
function sections() {
  const active = Object.keys(d.sections);
  return `<article class="section-list">
    <div class="pair"><h2>Active sections</h2>${btn("section", icon("plus") + "New section", "", "mod-cta")}</div>
    ${active.map((name) => {
      const locked = t.running && t.mode === "focus" && t.section === name;
      const reason = locked ? "Finish this focus session first" :
        active.length === 1 ? "Keep one active section" : "";
      const { modules, subsections } = d.sections[name];
      const count = modules.length + Object.values(subsections).flat().length;
      return `<div class="setting-item">
        <div><strong>${h(name)}</strong><small>${count} module${count === 1 ? "" : "s"}</small></div>
        <div class="actions">${btn("rename", "Rename", name)}
        ${btn("archive", "Archive", name, "", reason ? 'disabled title="' + reason + '"' : "")}</div>
      </div>`;
    }).join("")}
  </article>
  <article class="section-list"><h2>Archived sections</h2>
    ${d.deleted.map((name) => row(name, btn("restore", "Restore", name))).join("") ||
      '<p class="empty">No archived sections.</p>'}
  </article>`;
}
>>>>>>> origin/master
function focus() {
  const group = groups().find(([, a]) => a.includes(d.module))?.[0] || "";
  const activity = t.running && t.mode === "focus" ? t.activity : d.activity;
  const recent = d.rows.filter(
    (r) => r.section === d.section && r.module === d.module,
  );
  return `<div class="columns"><article class="timer">
  <div class="label" id="context"></div><h2 id="target"></h2>
<<<<<<< HEAD
  <div class="segments">${activities.map((a) => btn("activity", a, a, a === activity ? "is-active" : "", t.running && t.mode === "focus" ? "disabled" : "")).join("")}</div>
=======
  <div class="segments" role="group" aria-label="Focus activity">
    ${s.activities.map((a) => btn("activity", h(a), a, a === activity ? "is-active" : "",
      `aria-pressed="${a === activity}" ${t.running && t.mode === "focus" ? "disabled" : ""}`)).join("")}
    ${btn("addActivity", icon("plus"), "", "tiny", 'title="Add activity" aria-label="Add activity"' +
      (t.running && t.mode === "focus" ? " disabled" : ""))}
  </div>
>>>>>>> origin/master
  <div class="dial"><div><span id="phase"></span><b id="time"></b><small id="cycle"></small></div></div>
  <div class="actions">${btn("toggle", "", "", "mod-cta", 'id="toggle"')}${btn("stop", icon("stop"), "", "", 'id="stop" title="Stop" aria-label="Stop"')}${t.mode !== "focus" ? btn("skip", "Skip") : ""}</div>
  <footer>${btn("mute", icon("music") + (!d.music.startsWith("♪") ? "Set up music" : s.music_muted || !s.music_enabled ? "Music off" : "Music on"), "", "link", 'title="' + h(d.music) + '"')}<span id="edge"></span></footer></article>
  <div class="stack"><article><div class="label">Module details</div>
  ${d.module ? `<h3>${h(d.module)}</h3>
  <div class="pair">Studied <span>${fmt(sum(recent))}</span></div>
  <div class="pair">Last session <span>${h(recent.at(-1)?.date || "None yet")}</span></div>
  ${groups().length ? `
<<<<<<< HEAD
  <select id="move" aria-label="Move module"><option value="">No group</option>${options(
    groups().map(([g]) => g),
    group,
  )}</select>` : ""}
  <label><input type="checkbox" id="method" ${info().methodology ? "checked" : ""}> Methodology complete</label>`
=======
  <select id="move" aria-label="Move module"><option value="">Ungrouped</option>${options(
    groups().map(([g]) => g),
    group,
  )}</select>` : ""}
  `
>>>>>>> origin/master
      : btn("module", icon("plus") + "Add module", "", "link")
  }</article>
  <article><div class="label">Review flags ${btn("page", "View all", "Review", "link")}</div>${info().flags?.length ? flags() : ""}
  ${d.module ? '<form id="flag"><input name="flag" aria-label="Review flag" placeholder="Flag for review…" required><button aria-label="Add flag">＋</button></form>' : ""}</article></div></div>`;
}
function tick() {
  if (!t || !d || !$("#goal")) return;
  const clock = pad(Math.floor(t.remaining / 60)) + ":" + pad(t.remaining % 60);
  document.title = t.running
    ? clock + " · " + modes[t.mode] + " · Timado"
    : "Timado";
  const live = t.running && t.mode === "focus";
  const today = d.rows.filter((r) => r.date === iso(new Date()));
  const minutes = sum(today) + (live ? (t.duration - t.remaining) / 60 : 0);
  const pct = Math.floor((minutes / (s.daily_goal_hours * 60)) * 100);
  $("#goal").textContent = fmt(minutes) + " / " + s.daily_goal_hours + "h";
  $("#percent").textContent = pct + "%";
  $("#progress").style.width = Math.min(pct, 100) + "%";
  $("#count").textContent =
    today.length + " session" + (today.length === 1 ? "" : "s");
  if (!$("#time")) return;
  $("#context").textContent = live ? t.section : d.section;
  $("#target").textContent = (live ? t.module : d.module) || "Choose a module";
  $("#time").textContent = clock;
  $("#phase").textContent = t.paused ? "Paused" : modes[t.mode];
  $("#cycle").textContent =
    "Session " +
    (t.mode === "focus"
      ? (t.cycle % s.sessions_before_long) + 1
      : ((t.cycle - 1) % s.sessions_before_long) + 1) +
    " of " +
    s.sessions_before_long;
  $(".dial").style.setProperty(
    "--remaining",
    (100 * t.remaining) / t.duration + "%",
  );
  $("#toggle").innerHTML =
    icon(t.running && !t.paused ? "pause" : "play") +
    (t.running
      ? t.paused
        ? "Resume"
        : "Pause"
      : t.mode === "focus"
        ? "Start focus"
        : "Start break");
  $("#toggle").disabled = !t.running && t.mode === "focus" && !d.module;
  $("#stop").disabled = !t.running;
  $("#edge").classList.toggle("connected", !d.error && Boolean(t.connected));
  $("#edge").textContent =
    "Edge · " +
    (d.error ? "Unavailable" : t.connected ? "Connected" : "Offline");
}
function appearance() {
  return `<article><h2>Appearance</h2>${row("Color scheme", '<select id="appearance">' + options(["dark", "light"], s.appearance || "dark") + "</select>")}
  ${row("Theme", '<select id="theme"><option value="">Timado</option>' + themes.map((x) => '<option value="' + h(x.id) + '" ' + (s.theme === x.id ? "selected" : "") + ">" + h(x.name) + "</option>").join("") + "</select>")}
  <p>Choose an Obsidian theme folder with manifest.json and theme.css. Only import styles you trust. External assets and plugins are disabled.</p>
  <div class="actions">${btn("import", "Import theme", "", "mod-cta")}${btn("folder", "Open themes", "themes")}${btn("themes", "Reload styles")}</div></article>
  <article><h2>CSS snippet</h2><p>Applied after the theme. Press Ctrl / Cmd + Shift + R to reset the theme and clear this snippet.</p>
  <textarea id="snippet" rows="7" placeholder=".theme-dark { --interactive-accent: #a3be8c; }">${h(s.snippet)}</textarea>
  <div class="actions">${btn("snippet", "Apply CSS", "", "mod-cta")}${btn("reset", "Reset appearance")}</div></article>`;
}
function settings() {
  const fields = [
    ["focus_min", "Focus minutes"],
    ["short_break_min", "Short break minutes"],
    ["long_break_min", "Long break minutes"],
    ["sessions_before_long", "Sessions per cycle"],
    ["min_log_minutes", "Log partial sessions from (min)", 0],
    ["daily_goal_hours", "Daily goal (hours)", 0.1, 24, 0.1],
    ["streak_min_minutes", "Streak minimum (min)"],
    ["cutoff_hour", "Cutoff hour (0–23)", 0, 23],
    ["auto_start_breaks", "Start breaks automatically"],
    ["auto_start_focus", "Start focus automatically"],
  ];
  const controls = (items) =>
    items
      .map(([k, title, min = 1, max = 1440, step = 1]) =>
        row(
          title,
          typeof s[k] === "boolean"
            ? '<input type="checkbox" name="' +
                k +
                '" ' +
                (s[k] ? "checked" : "") +
                ">"
            : '<input type="number" required name="' +
                k +
                '" min="' +
                min +
                '" max="' +
                max +
                '" step="' +
                step +
                '" value="' +
                h(s[k]) +
                '">',
        ),
      )
      .join("");
  return `<form id="prefs"><article><h2>Timer & goals</h2>${controls(fields)}</article>
  <article><h2>Focus music</h2><p>${h(d.music)}</p>${controls([
    ["music_enabled", "Play during focus"],
    ["music_muted", "Mute"],
    ["music_volume", "Volume (%)", 0, 100],
  ])}${btn("audio", "Choose local audio")}</article>
  <article><h2>Edge extension</h2><p>${h(d.error || "Local port " + d.port + " · Changes take effect next focus session.")}</p>
  ${row("Mode", '<select name="browser_mode">' + options(["track", "lock"], s.browser_mode) + "</select>")}
  ${row("Lock list", '<select name="lock_style">' + options(["allow", "block"], s.lock_style) + "</select>")}
  ${["allow", "block"].map((k) => "<label>" + k.toUpperCase() + ' · one host per line<textarea name="' + k + '" rows="4">' + h(d[k].join("\n")) + "</textarea></label>").join("")}
  ${btn("token", "Copy extension token")}</article>
  <div class="actions sticky"><button class="mod-cta">Save settings</button>${btn("folder", "Open data folder", "data")}</div></form>`;
}
function bars(entries) {
  const max = Math.max(1, ...entries.map((e) => e[1]));
  return (
    entries
      .map(
        ([key, n]) =>
          '<div class="metric"><span>' +
          h(key) +
          '</span><div class="bar"><i style="width:' +
          (100 * n) / max +
          '%"></i></div><span>' +
          fmt(n) +
          "</span></div>",
      )
      .join("") || "<p>No sessions in this range.</p>"
  );
}
function insights() {
  const controls =
    '<div class="actions"><select id="chart">' +
    options(
      ["Module", "Activity", "Daily", "Weekly", "Time of day", "Browsing"],
      chart,
    ) +
    '</select><select id="range">' +
    options(["Today", "Last 7 days", "Last 30 days", "All time"], range) +
    "</select></div>";
  if (!report) return controls + "<p>Loading…</p>";
  const { rows, hours, browser: b } = report;
  const totals = new Map();
  for (const r of rows) {
    let k = r.date;
    if (chart === "Weekly") {
      const mon = new Date(k + "T12:00:00");
      mon.setDate(mon.getDate() - ((mon.getDay() + 6) % 7));
      k = iso(mon);
    } else if (chart === "Module") k = r.section + " / " + r.module;
    else if (chart === "Activity") k = r.activity;
    totals.set(k, (totals.get(k) || 0) + r.actual_min);
  }
  let entries = [...totals],
    summary = fmt(sum(rows)) + " · " + rows.length + " sessions";
  if (chart === "Time of day")
    entries = hours[0].map((_, i) => [
      pad(i) + ":00",
      hours.reduce((n, a) => n + a[i], 0),
    ]);
  if (chart === "Browsing") {
    entries = Object.entries(b.per_host).map(([k, v]) => [k, v / 60]);
    summary =
      fmt(b.total / 60) +
      " · " +
      Math.round(100 * b.on_share) +
      "% on allowlist · " +
      b.blocked +
      " blocked · " +
      b.unlocks.length +
      " unlocks · " +
      b.switches.toFixed(1) +
      " switches/session";
  }
  if (["Module", "Activity", "Browsing"].includes(chart))
    entries.sort((a, b) => b[1] - a[1]);
  return (
    controls +
    "<article><h2>" +
    summary +
    "</h2>" +
    bars(entries) +
    "</article>"
  );
}
function calendar() {
  const y = date.getFullYear(),
    m = date.getMonth(),
    first = new Date(y, m, 1),
    n = new Date(y, m + 1, 0).getDate();
  let grid =
    ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
      .map((a) => "<small>" + a + "</small>")
      .join("") + "<span></span>".repeat((first.getDay() + 6) % 7);
  for (let i = 1; i <= n; i++) {
    const key = iso(new Date(y, m, i)),
      mins = sum(d.rows.filter((r) => r.date === key));
    grid += btn(
      "day",
      i + "<small>" + (mins ? fmt(mins) : "") + "</small>",
      key,
      key === day ? "chosen" : "",
      'style="--level:' + (mins ? Math.min(85, 18 + mins / 4) : 0) + '%"',
    );
  }
  const rows = d.rows.filter((r) => r.date === day);
  return `<article><div class="pair">${btn("month", "‹", "-1")}<h2>${date.toLocaleDateString("en", { month: "long", year: "numeric" })}</h2>${btn("month", "›", "1")}${btn("today", "Today")}</div><div class="calendar">${grid}</div>
  <p>Current streak · ${d.stats.streak} days　 Best · ${d.stats.best_streak} days　 This week · ${fmt(d.stats.this_week)}　 Last week · ${fmt(d.stats.last_week)}</p></article>
  <article><h2>${day} · ${fmt(sum(rows))}</h2>${rows.map((r) => row(r.start + " · " + r.module + " / " + r.activity, fmt(r.actual_min))).join("") || "<p>No logged sessions.</p>"}</article>`;
}
<<<<<<< HEAD
function promptName(key) {
  const name = {
    module: "module",
    section: "section",
    group: "subsection",
    flag: "review flag",
  }[key];
  dlg.innerHTML =
    '<form id="name"><h2>New ' +
    name +
    '</h2><input required autofocus maxlength="160" name="value" placeholder="Name"><div class="actions"><button class="mod-cta" value="' +
    key +
    '">Add</button>' +
    btn("cancel", "Cancel") +
    "</div></form>";
  dlg.showModal();
}
=======
function promptName(key, previous) {
  const label = {
    module: "New module", section: "New section", rename: "Rename section",
    group: "New submodule", addActivity: "New activity",
  }[key];
  const rename = key === "rename";
  dlg.innerHTML = `<form id="name"><h2>${label}</h2>
    <input required autofocus maxlength="160" name="value" aria-label="${label}" placeholder="Name">
    <div class="actions">${btn("cancel", "Cancel")}
    <button class="mod-cta" value="${key}">${rename ? "Save" : "Add"}</button></div></form>`;
  const input = dlg.querySelector("input");
  if (rename) input.value = previous;
  input.form.dataset.previous = previous;
  dlg.showModal();
  input.select();
}

let drag;
function clearDrop() {
  $("#modules .drop-target")?.classList.remove("drop-target");
}
document.addEventListener("dragstart", (e) => {
  const source = e.target.closest("#modules [data-a=pick]");
  if (!source) return;
  drag = [d.section, source.dataset.v];
  e.dataTransfer.effectAllowed = "move";
  e.dataTransfer.setData("text/plain", source.dataset.v);
});
document.addEventListener("dragover", (e) => {
  if (!drag) return;
  const zone = e.target.closest(".module-zone");
  clearDrop();
  if (!zone) return;
  e.preventDefault();
  e.dataTransfer.dropEffect = "move";
  zone.classList.add("drop-target");
});
document.addEventListener("drop", (e) => {
  const zone = e.target.closest(".module-zone");
  if (!drag || !zone) return;
  e.preventDefault();
  send("move", [...drag, zone.dataset.group]);
  clearDrop();
  drag = null;
});
document.addEventListener("dragend", () => {
  clearDrop();
  drag = null;
});
>>>>>>> origin/master
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-a]");
  if (!b) return;
  const { a, v } = b.dataset;
  switch (a) {
    case "panel": {
      const hidden = document.body.toggleAttribute("data-hide-" + v);
      b.setAttribute("aria-expanded", String(!hidden));
      if (!hidden && v === "left") modules();
      break;
    }
    case "page":
      page = v;
      if (v === "Insights") send("report", range);
      render();
      main.scrollTop = 0;
      break;
    case "jump":
      page = "Focus";
      search = "";
      send("select", JSON.parse(v));
      break;
    case "pick":
      page = "Focus";
      send("select", [d.section, v]);
      break;
    case "activity":
      send("select", [d.section, d.module, v]);
      break;
    case "done":
      send(a, JSON.parse(v));
      break;
    case "mute":
      if (!d.music.startsWith("♪")) {
        page = "Settings";
        render();
        toast(d.music);
      } else
        send("settings", {
          music_enabled: true,
          music_muted: s.music_enabled && !s.music_muted,
        });
      break;
<<<<<<< HEAD
    case "manage":
      dlg.innerHTML =
        '<h2>Study sections</h2><div class="actions">' +
        btn("section", "New section") +
        btn("archive", "Archive " + h(d.section)) +
        "</div>" +
        d.deleted.map((k) => row(k, btn("restore", "Restore", k))).join("") +
        btn("cancel", "Close");
      dlg.showModal();
      break;
=======
>>>>>>> origin/master
    case "cancel":
      dlg.close();
      break;
    case "restore":
<<<<<<< HEAD
      dlg.close();
      send(a, v);
      break;
    case "archive":
      dlg.close();
      if (confirm("Archive this section? You can restore it later."))
        send(a, v);
      break;
    case "ungroup":
      if (confirm("Remove this group and keep its modules?")) send(a, v);
=======
      search = "";
      send(a, v);
      break;
    case "archive":
      if (confirm("Archive " + v + "? You can restore it later."))
        send(a, v);
      break;
    case "ungroup":
      if (confirm("Remove this submodule and keep its modules?")) send(a, v);
>>>>>>> origin/master
      break;
    case "module":
    case "group":
    case "section":
<<<<<<< HEAD
      dlg.close();
      promptName(a);
=======
    case "rename":
    case "addActivity":
      promptName(a, v);
>>>>>>> origin/master
      break;
    case "day":
      day = v;
      render();
      break;
    case "month":
      date = new Date(date.getFullYear(), date.getMonth() + Number(v), 1);
      day = iso(date);
      render();
      break;
    case "today":
      date = new Date();
      day = iso(date);
      render();
      break;
    case "snippet":
      send("settings", { snippet: $("#snippet").value });
      break;
    case "reset":
      send("settings", { theme: "", appearance: "dark", snippet: "" });
      break;
    default:
      send(a, v);
  }
});
document.addEventListener("input", (e) => {
  if (e.target.id === "search") {
    search = e.target.value;
    modules();
  }
});
document.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key === "f") {
    e.preventDefault();
    if (document.body.hasAttribute("data-hide-left"))
      $('header [data-v="left"]').click();
    $("#search").select();
  }
  if (e.target.id === "search" && e.key === "Enter")
    $("#modules .nav-file-title")?.click();
});
document.addEventListener("change", (e) => {
  const { id, value } = e.target;
  if (id === "section") {
    search = "";
    send("select", [value]);
  }
<<<<<<< HEAD
  if (id === "move" || id === "method") send(id, value);
=======
  if (id === "move") send(id, value);
>>>>>>> origin/master
  if (id === "theme" || id === "appearance") send("settings", { [id]: value });
  if (id === "range") {
    range = value;
    send("report", range);
  }
  if (id === "chart") {
    chart = value;
    render();
  }
});
document.addEventListener("submit", (e) => {
  e.preventDefault();
  const f = e.target;
  if (f.id === "name") {
    search = "";
<<<<<<< HEAD
    send(e.submitter.value, f.elements.value.value);
=======
    const key = e.submitter.value;
    const name = f.elements.value.value;
    send(key, key === "rename" || key === "module" ? [f.dataset.previous, name] : name);
>>>>>>> origin/master
    dlg.close();
  }
  if (f.id === "flag") send("flag", f.elements.flag.value);
  if (f.id === "prefs") {
    const value = {};
    for (const el of f.elements)
      if (el.name)
        value[el.name] =
          el.type === "checkbox"
            ? el.checked
            : el.type === "number"
              ? el.valueAsNumber
              : el.value;
    send("settings", value);
    toast("Settings submitted");
  }
});
window.timado.listen((packet) => {
  if (packet.error || packet.notice) toast(packet.error || packet.notice);
  if (packet.themes) themes = packet.themes;
  if (packet.timer) t = packet.timer;
  if (packet.report) report = packet.report;
  if (packet.data) {
    d = packet.data;
    s = d.settings;
    if (page === "Insights") send("report", range);
  }
  if (packet.data || packet.themes || (packet.report && page === "Insights"))
    render();
  else tick();
});
