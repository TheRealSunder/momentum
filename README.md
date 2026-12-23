![Momentum — a stopwatch rising over a mountain ridge](momentum.svg)

Momentum helps you build a more productive day, one focused session at a time. **Timado** gives you a place to begin. **Sisyphus** helps you see where that effort went and decide what to pick up tomorrow.

## 01 · Timado

*What can I finish in the next 25 minutes?*

Choose a module, pick an activity, and start the timer. Timado pairs focus blocks with short breaks and schedules a longer rest after four blocks by default. If you switch modules midway through a session, the clock stays with the original task. Your new selection is ready for the next round.

![Timado counting down a sketching session in Illustration, with two review flags and 75 minutes logged toward a two-hour goal](docs/screenshots/timado-focus.png)

The calendar shows when you showed up. Insights breaks down the time you spent, and Review gathers the items you flagged for another pass.

<details>
<summary>See how 25 focus sessions add up across five modules</summary>

![Timado Insights showing 10 hours and 25 minutes over seven days, with Illustration leading at two and a half hours](docs/screenshots/timado-insights.png)

</details>

## 02 · Sisyphus

*What made today worth repeating?*

Start with a morning routine, add a task with **N**, and let the Windows tray agent keep reminders close. At the end of the day, record a highlight, rate the day, or review your habits. A day rolls over at 4 AM by default, so a late study session can stay with the evening that started it.

![Sisyphus Today showing a week of highlights and ratings, morning and evening routines, and a completed sketch alongside two open tasks](docs/screenshots/sisyphus-today.png)

### A day in both apps

| Morning | Afternoon | Evening |
| --- | --- | --- |
| Add *Sketch the first page* to Sisyphus. | Run two 25-minute blocks in Timado under *Illustration*. | Open **Study** in Sisyphus, review both sessions, and write down which sketch to develop tomorrow. |

Timado writes each logged session to `Timado/data/sessions.csv`. In Sisyphus, choose **Sources → Study → Open CSV** and select that file. You’ll see the day, module, and actual minutes for each session. Sisyphus reads the file on demand and leaves it unchanged. Open it again to see newer sessions.

## Features

- **Modular setup.** Run either app on its own. Each has its own Electron interface, Python backend, and local storage. The CSV is the only connection you need.
- **Flexible routines.** Rename Timado sections, drag modules between subsections, and add your own timer activities. In Sisyphus, edit morning habits, evening habits, and hobbies independently.
- **A workspace of your own.** Choose light or dark mode, import a trusted Obsidian theme, or adjust the interface with CSS.
- **Local records.** Session logs, journal entries, pairing credentials, and custom routines stay in ignored folders. Back up both apps’ `data` folders and `Sisyphus/config` separately.

### Optional extra · Microsoft Edge

**Timado and Sisyphus both work without the extension.** If you want the timer in your browser, [Timado Focus Lock](Edge/README.md) shows the countdown in Edge. Use **Track** to see time spent by site, or **Lock** to limit distractions during focus blocks. You choose which sites to allow or block.

## Installation

For both apps, use **Windows** with Git, Node.js 22.12 or newer, npm, Python 3.11 or newer, and MinGW-w64 with C++17 support. Make sure `python` and `g++` work in PowerShell. The compiler builds the Sisyphus tray agent. Timado alone needs no compiler.

**1. Clone the private repository** from an account with access. Choose a writable location.

```powershell
git clone https://github.com/TheRealSunder/momentum.git
cd momentum
```

**2. Install each app and build the tray agent.** Run these commands in PowerShell from the repository root. Each app needs its own copy of Electron. With the pinned version, `npm ci` installs the package, and `install-electron.cmd` downloads the executable that the Windows launcher uses. The first download requires internet access.

```powershell
cd Timado
npm.cmd ci --include=dev
.\node_modules\.bin\install-electron.cmd
cd ..

cd Sisyphus
npm.cmd ci --include=dev
.\node_modules\.bin\install-electron.cmd
g++ -std=c++17 -Os -static -s -mwindows -municode agent/electron.cpp -o SisyphusDesktop.exe -lshell32 -luser32 -lgdi32
cd ..
```

**3. Launch both apps.** In File Explorer, open each app’s folder and double-click **Start-Timado.cmd** or **Start Sisyphus.cmd**. Finish a focus block in Timado, then open its CSV from **Study** in Sisyphus.

**If you already ran `npm ci` and Electron is missing**, run these commands from the repository root, then retry the launchers. Repeat this step after each clean install.

```powershell
.\Timado\node_modules\.bin\install-electron.cmd
.\Sisyphus\node_modules\.bin\install-electron.cmd
```

**If the window opens but clicks do nothing**, check whether you opened `index.html` in a browser. The controls rely on Electron to communicate with Python. Close the browser tab and use the Windows launcher, or run `npm.cmd start` from the app’s folder to see startup errors in PowerShell.

For music, see the [Timado guide](Timado/README.md). For reminders and launch at sign-in, see the [Sisyphus guide](Sisyphus/README.md). To add browser features later, follow the [optional Edge setup](Edge/README.md).
