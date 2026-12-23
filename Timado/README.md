# Timado for Electron

This source project uses Electron for the desktop interface and a local Python process for timing, logs, analytics, optional music and the existing Edge bridge. Keep the extracted folder somewhere writable.

## Start on Windows

1. Install Node.js 22.12 or newer with npm and Python 3.9 or newer. Make sure the Python launcher (py) or python is on PATH.
2. Extract the whole ZIP. For existing history, follow the migration steps below before opening the new app.
3. Double-click **Timado** (the shortcut with the purple stopwatch). You can copy this shortcut to your desktop. It opens the app directly without a console.

If the shortcut is missing or you moved the app folder, run **Start-Timado.cmd** once to create or refresh the shortcut in this folder. The first setup needs internet to download Electron if it is missing. Replace any old desktop copy after moving the folder.

On macOS or Linux, open a terminal in this folder, run `npm ci` once and then `npm start`. The app looks for python3 or python. Set TIMADO_PYTHON to a Python executable path to choose another interpreter.

## Keep your history

Close the Tkinter app. Back up its entire data folder. Copy that folder into this extracted Timado directory beside backend.py so the log is Timado/data/sessions.csv. Avoid nesting data/data. If you tried the new app first, move its test data folder aside before copying. Do not run both apps against the same data or bridge port.

The first launch imports legacy modules and can upgrade sessions.csv with a backup. Keep server.json private. Copying it retains the existing extension pairing. If you start fresh, use Settings to copy the new token to your existing extension. The Edge extension is separate. Browser tracking and locking require it to be installed and connected.

## Themes

Open Themes, choose dark or light, and try Grove. To add a trusted Obsidian theme, select Import theme and choose the individual theme directory inside your vault's .obsidian/themes folder. It must contain manifest.json and theme.css. The app copies these two files into a new local themes subfolder. You can also copy the folder manually, then click Reload styles. Changes apply without restarting the timer.

The interface uses Obsidian color variables, theme classes and selected workspace selectors. Obsidian editor internals, community plugins, Style Settings, CSS imports and external resources are unsupported. A theme can look different or hide controls. Press Ctrl+Shift+R (Cmd+Shift+R on Mac) to clear the snippet and restore Timado dark. For manual recovery, close the app and remove theme, appearance and snippet from data/settings.json after backing it up.

## Study

- Use the three dots above your modules to create, archive or restore a section. Use Group to create a subsection and the selected module dropdown to move a module. Ctrl+F or Cmd+F searches.
- Choose an activity and start focus. Switching modules during a session selects the next target. The current log retains the original selection. Stop saves qualifying partial sessions. The timer runs while minimized. On Windows, use the tray icon to reopen.
- Insights uses bar charts and Calendar shows a month at a time. Review collects flags across active sections. The reports and notifications have been redesigned from the original Tkinter views.
- For optional music, install pygame in the same Python environment, for example with `py -3 -m pip install pygame` on Windows. Restart and choose your own local audio in Settings or put focus.mp3 next to backend.py. No track is included.

## Verification

Run `python test_backend.py` for isolated storage, timer and migration tests. The renderer was exercised in headless Chromium connected to the Python process. Native Electron startup, tray, notifications, file pickers, audio devices and live Edge pairing still need a desktop check. Test first with a one-minute focus and a one-minute break before relying on it for a study day.
