# Timado for Electron

This source project uses Electron for the desktop interface and a local Python process for timing, logs, analytics, optional music and the existing Edge bridge. Keep the extracted folder somewhere writable.

## Start on Windows

1. Install Node.js 22.12 or newer with npm and Python 3.9 or newer. Make sure the Python launcher (py) or python is on PATH.
2. If you downloaded a ZIP, extract it first. For existing history, follow the migration steps below before opening the new app.
3. Open PowerShell in the Timado folder and run both commands. The second command downloads the Electron executable. Repeat it after each clean install.

   ```powershell
   npm.cmd ci --include=dev
   .\node_modules\.bin\install-electron.cmd
   ```

4. Double-click **Start-Timado.cmd** to launch Timado and create the purple stopwatch shortcut. Opening `index.html` in a browser leaves the controls disconnected from Python.

You can copy the shortcut to your desktop. If you move the app folder, run **Start-Timado.cmd** again and replace any old desktop copy.

On macOS or Linux, open a terminal in this folder, run `npm ci` once and then `npm start`. The app looks for python3 or python. Set TIMADO_PYTHON to a Python executable path to choose another interpreter.

## Keep your history

Close the Tkinter app. Back up its entire data folder. Copy that folder into this extracted Timado directory beside backend.py so the log is Timado/data/sessions.csv. Avoid nesting data/data. If you tried the new app first, move its test data folder aside before copying. Do not run both apps against the same data or bridge port.

The first launch imports legacy modules and can upgrade sessions.csv with a backup. Keep server.json private. Copying it retains the existing extension pairing. If you start fresh, use Settings to copy the new token to your existing extension. The [optional Edge extension](../Edge/README.md) is included in the repository and installed separately. Browser tracking and locking require it to be installed and connected.

## Themes

Open Themes, choose dark or light, and try Grove. To add a trusted Obsidian theme, select Import theme and choose the individual theme directory inside your vault's .obsidian/themes folder. It must contain manifest.json and theme.css. The app copies these two files into a new local themes subfolder. You can also copy the folder manually, then click Reload styles. Changes apply without restarting the timer.

The interface uses Obsidian color variables, theme classes and selected workspace selectors. Obsidian editor internals, community plugins, Style Settings, CSS imports and external resources are unsupported. A theme can look different or hide controls. Press Ctrl+Shift+R (Cmd+Shift+R on Mac) to clear the snippet and restore Timado dark. For manual recovery, close the app and remove theme, appearance and snippet from data/settings.json after backing it up.

## Study

<<<<<<< HEAD
- Use the three dots above your modules to create, archive or restore a section. Use Group to create a subsection and the selected module dropdown to move a module. Ctrl+F or Cmd+F searches.
- Choose an activity and start focus. Switching modules during a session selects the next target. The current log retains the original selection. Stop saves qualifying partial sessions. The timer runs while minimized. On Windows, use the tray icon to reopen.
=======
- Use **+** beside the section picker to create a section. Open **Sections** in the left toolbar to rename any active section, archive it, or restore an archived section. Renaming updates the section name in past sessions and keeps review flags with their modules.
- Organize work as **Section → Submodule → Module**. The folder button creates a submodule. Use **+** beside its name to add a module directly, or drag a module onto a submodule or **Ungrouped**. The **Move module** dropdown in Module details also works. Ctrl+F or Cmd+F searches.
- **Reading** is the only built-in timer activity. Use **+** next to it to add activities such as Writing or Practice. Activities are available across sections, and each section remembers its selection.
- Switching modules during a session selects the next target. The current log retains the original module and activity. Stop saves qualifying partial sessions. The timer runs while minimized. On Windows, use the tray icon to reopen.
>>>>>>> origin/master
- Insights uses bar charts and Calendar shows a month at a time. Review collects flags across active sections. The reports and notifications have been redesigned from the original Tkinter views.
- For optional music, install pygame in the same Python environment, for example with `py -3 -m pip install pygame` on Windows. Restart and choose your own local audio in Settings or put focus.mp3 next to backend.py. No track is included.

## Verification

Run `python test_backend.py` for isolated storage, timer and migration tests. The renderer was exercised in headless Chromium connected to the Python process. Native Electron startup, tray, notifications, file pickers, audio devices and live Edge pairing still need a desktop check. Test first with a one-minute focus and a one-minute break before relying on it for a study day.
