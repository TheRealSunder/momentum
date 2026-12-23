![Momentum — a stopwatch rising over a mountain ridge](momentum.svg)

Momentum helps you build a more productive day, one focused session at a time. **Timado** gives you a place to begin. **Sisyphus** helps you see where that effort went and decide what to pick up tomorrow.

## 01 · Timado

*What can I finish in the next 25 minutes?*

Choose a module, pick an activity, and start the timer. Timado pairs focus blocks with short breaks and schedules a longer rest after four blocks by default. If you switch modules midway through a session, the clock stays with the original task. Your new selection is ready for the next round.

The calendar shows when you showed up. Insights breaks down the time you spent, and Review gathers the items you flagged for another pass.

## 02 · Sisyphus

*What made today worth repeating?*

Start with a morning routine, add a task with **N**, and let the Windows tray agent keep reminders close. At the end of the day, record a highlight, rate the day, or review your habits. A day rolls over at 4 AM by default, so a late study session can stay with the evening that started it.

### A day in both apps

| Morning | Afternoon | Evening |
| --- | --- | --- |
| Add *Sketch the first page* to Sisyphus. | Run two 25-minute blocks in Timado under *Illustration*. | Open **Study** in Sisyphus, review both sessions, and write down which sketch to develop tomorrow. |

Timado writes each logged session to `Timado/data/sessions.csv`. In Sisyphus, choose **Sources → Study → Open CSV** and select that file. You’ll see the day, module, and actual minutes for each session. Sisyphus reads the file on demand and leaves it unchanged. Open it again to see newer sessions.

## Features

- **Modular setup.** Run either app on its own. Each has its own Electron interface, Python backend, and local storage. The CSV is the only connection you need.
- **Flexible routines.** Group Timado modules into sections and subsections. In Sisyphus, edit morning habits, evening habits, and hobbies independently.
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

**2. Install each app and build the tray agent.** Run these commands from the repository root.

```powershell
npm.cmd ci --prefix Timado
cd Sisyphus
npm.cmd ci
g++ -std=c++17 -Os -static -s -mwindows -municode agent/electron.cpp -o SisyphusDesktop.exe -lshell32 -luser32 -lgdi32
cd ..
```

**3. Launch both apps.** Double-click [Start-Timado.cmd](Timado/Start-Timado.cmd) and [Start Sisyphus.cmd](Sisyphus/Start%20Sisyphus.cmd) in File Explorer. Finish a focus block in Timado, then open its CSV from **Study** in Sisyphus.

For music, see the [Timado guide](Timado/README.md). For reminders and launch at sign-in, see the [Sisyphus guide](Sisyphus/README.md). To add browser features later, follow the [optional Edge setup](Edge/README.md).
