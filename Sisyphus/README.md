# Sisyphus Electron

## Start on Windows

For a fresh source checkout, install Node.js 22.12 or newer with npm, Python 3.11 or newer and MinGW-w64. Make sure `python` and `g++` are on PATH. Run these commands in PowerShell from the Sisyphus folder. The second command downloads the Electron executable and must be repeated after each clean install.

```powershell
npm.cmd ci --include=dev
.\node_modules\.bin\install-electron.cmd
g++ -std=c++17 -Os -static -s -mwindows -municode agent/electron.cpp -o SisyphusDesktop.exe -lshell32 -luser32 -lgdi32
```

Double-click **Start Sisyphus.cmd**. Opening `index.html` in a browser leaves the controls disconnected from Python. The dashboard starts a separate native tray agent for the current Windows session.

- **Today** uses the local 04:00 day boundary. Select a date or use the arrows. Yesterday's review stays available. Morning requires all checks and a positive weight. Evening entries are optional. A blank answer stays unknown. Saved check-ins are final. You can edit the highlight and rating independently.
- Press **N** on Today or Tasks to add a task. Use Tasks to edit, pause or remove it. Completing a task records it immediately.
- **Journal** reads local records on demand. Study and CVEs open a selected sessions.csv or VulnerabilityKB folder read-only for this session. The app does not monitor these sources.
- **Appearance** lets you import trusted local Obsidian theme folders or standalone CSS files. Choose a theme and Light or Dark. Imports are editable copies in the Electron themes folder. Open themes reveals those copies. Use Reload styles after editing theme.css. A previously imported palette remains selectable as saved colors. Reimport the original to get all of its rules.
- **CSS snippet** applies after the theme across all pages. Preview is temporary. Apply CSS or Ctrl+S saves in your Electron profile. Revert discards the draft. Reset appearance or Ctrl+Shift+R clears the snippet and selects default dark without deleting installed themes. Full CSS rules can hide controls. Remote assets, CSS imports, plugins and Obsidian-specific settings are unsupported.
- Calendar colors and stars use Obsidian color variables and the active accent. Override any score with a snippet such as `body { --rating-0: #dc6577; --rating-5: var(--interactive-accent); }`. Use `.theme-light` or `.theme-dark` instead of body for mode-specific styles. Other useful selectors include `.cal-day`, `.meter .filled`, `.hero`, and `aside`.
- This copy keeps its own data/ directory beside backend.py. Use **Today > Daily routines > Edit lists** to add, rename, remove or reorder morning habits, evening habits and hobbies. You can also choose **Edit hobbies** in Hobbies. Save each list separately. Changes persist in config/*.txt and leave completed entries intact. Renaming a hobby updates its display name in history. Keep stable IDs and back up data before editing anything manually. The Python core and modules are independent copies. Python exits after each request.
- The Electron agent always uses this folder's data directory. It ignores the legacy data_dir setting. There is no migration or shared task state with the original.

## Highlights and ratings

Choose 0 or one of five stars in Evening review, or select a date on Today or Highlights and use Add highlight or Edit. Clear returns the rating to Unrated. Arrow keys adjust the score. A separate highlight never completes a review. Today opens on the current week and expands to a month. The full selected note appears below the calendar.

Old highlights.csv entries stay intact and start unrated. New highlights and revisions are stored in data/journal_v1.csv. Review entries become visible when the matching reviews.csv row commits. Clearing a highlight hides it but preserves its revision history locally.

## Windows tray and login

**Enable startup.cmd** registers the interactive, limited per-user Sisyphus-Electron task, checks it, then disables the original login task if present. **Disable startup.cmd** disables Electron sign-in only. **Restore original startup.cmd** switches back. Check with `python -B startup.py status`. Changes apply at the next sign-in. Exit the current agent separately through its tray menu.

At login the agent requests the morning form if the behavioral day has no completed morning. At night an outstanding morning takes priority over an evening review at sign-in. Closing or escaping an unsaved check-in leaves it incomplete. A scheduled evening prompt is due at evening_start (default 20:00) or when the agent resumes during that window. No shutdown interception, automatic shutdown or service installation is involved.

Click the tray icon to reopen the dashboard. Right-click for check-ins, new tasks, appearance, reminders and Exit agent. Closing or minimizing the dashboard exits Electron. Minimize restores an open form so you do not lose drafts. The native agent stays active for reminders and the task badge. It no longer records PC activity. Existing power.csv files are left untouched. For optional daily reminders, create `config/reminders.txt` in the Sisyphus folder. Add one line per reminder, such as `10:00|stretch|Take a stretch break`, using a unique ID for each. Exit and restart the agent. Pause applies to configured reminders only for that session.

Rebuild with MinGW-w64 after exiting the agent using `g++ -std=c++17 -Os -Wall -Wextra -Wpedantic -static -s -mwindows -municode agent/electron.cpp -o SisyphusDesktop.exe -lshell32 -luser32 -lgdi32`. The Python launcher desktop.py runs only on demand. The older tools/install.py installer is for the Tk application. Use the startup commands above for Electron.

## Verification

Run `npm test` on Windows. Unit tests and the hidden Electron smoke test use temporary data. The smoke test checks navigation, themes, task completion and check-ins. Its temporary directory contains a screenshot. Test window resizing, the native file picker and your particular theme manually.
