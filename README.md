<p align="center">
  <img src="icon_512.png" width="120" alt="arkBrowse red shield logo"/>
</p>

<h1 align="center">arkBrowse</h1>

<p align="center">
  A fast, privacy-first desktop browser with a clean, modern interface,
  built with Python, PyQt6 and QtWebEngine (Chromium).
</p>

<p align="center">Part of the <strong>ARK Ecosystem</strong></p>

## Screenshots

### Start page

<p align="center">
  <img src="docs/screenshots/start-page.png" width="860" alt="arkBrowse start page"/>
</p>

<p align="center"><em>Red shield start page with live privacy counters.</em></p>

<br/>

### Main window

<p align="center">
  <img src="docs/screenshots/main-window.png" width="860" alt="arkBrowse main window"/>
</p>

<p align="center"><em>Equal-width tabs, filled icons and a clean toolbar.</em></p>

<br/>

### Showcase video

<p align="center">
  <a href="docs/screenshots/arkBrowse-showcase.mp4">▶ Watch the arkBrowse showcase video</a>
</p>

## About

arkBrowse is a desktop web browser designed around a simple idea:
browsing should be private by default, without giving up a polished,
easy-to-use interface. It was the first project of the ARK Ecosystem.

There is no account, no sync and no telemetry. Blocking, privacy
controls and diagnostics are built in rather than added through
extensions.

## Features

- **Built-in privacy blocking** — bundled, offline rules for ads and
  trackers, with Standard and Strict modes and a live Privacy Shield
  showing what was blocked on each page.
- **Per-site control** — pause blocking on any site from the Privacy
  Shield panel and manage paused sites in Settings.
- **Private by default** — browsing data is kept in memory only
  unless you choose otherwise. An optional Remember me mode keeps
  sign-ins and cache between restarts for normal windows.
- **Incognito windows** — a separate, isolated profile that leaves
  nothing behind when closed.
- **Safer navigation** — HTTPS warnings and upgrades, certificate
  prompts, and default-deny prompts for camera, microphone, location
  and similar site permissions.
- **Modern interface** — red shield brand, filled icons, equal-width
  tabs, an address bar with suggestions, a command palette,
  split-screen view, a sidebar for bookmarks, downloads and privacy,
  reader mode, and simple grouped Settings.
- **Helpful diagnostics** — a built-in diagnostics page summarises
  the browser engine, media support and privacy mode in a report
  that is safe to share when asking for help.

### Toolbar icons

<p align="center">
  <img src="docs/screenshots/toolbar-icons.png" width="760" alt="Toolbar icons"/>
</p>

<br/>

### Tabs

<p align="center">
  <img src="docs/screenshots/tabs.png" width="760" alt="Tabs"/>
</p>

<br/>

### Settings

<p align="center">
  <img src="docs/screenshots/settings.png" width="640" alt="Settings"/>
</p>

## Download

Packaged Windows builds are published on this repository's
[Releases page](https://github.com/AbdurRahmanKhan000/arkBrowse/releases).
You can also run arkBrowse from source, as below.

## Run from source

Requirements: Python 3.11 or newer, with the dependencies pinned in
`requirements.txt` (PyQt6 and PyQt6-WebEngine versions must match).

```powershell
git clone https://github.com/AbdurRahmanKhan000/arkBrowse.git
cd arkBrowse
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python arkbrowse.py
```

On Linux or macOS, create the virtual environment with
`python3 -m venv .venv` and activate it with
`source .venv/bin/activate`; the remaining steps are the same.

## Settings and data

Settings are stored per user — on Windows in
`%APPDATA%\arkBrowse\settings.json`. Deleting the
`%APPDATA%\arkBrowse` folder removes settings, bookmarks and any
remembered profile completely.

## Keyboard shortcuts

| Shortcut | Action |
|---|---|
| Ctrl+T / Ctrl+W | New tab / close tab |
| Ctrl+Shift+T | Reopen closed tab |
| Ctrl+N / Ctrl+Shift+N | New window / incognito window |
| Ctrl+K | Command palette |
| Ctrl+L | Focus address bar |
| Ctrl+B | Sidebar |
| Alt+S | Split-screen view |
| Alt+R | Reader mode |
| F12 | Developer tools |

## Notes

arkBrowse is built on QtWebEngine, so media format support follows
that engine; some sites' video formats may not play in every case.
Memory-only privacy also means first visits can load a little slower
than in disk-cached browsers — Remember me is available in Settings
if you prefer persistence.

## Contributing

Issues and suggestions are welcome in
[GitHub Issues](https://github.com/AbdurRahmanKhan000/arkBrowse/issues).

## Author

**Abdur Rahman Khan** — Software Engineering student at the
University of Engineering and Technology Peshawar, and developer of
the ARK Ecosystem tools.

- GitHub: https://github.com/AbdurRahmanKhan000
- LinkedIn: https://www.linkedin.com/in/abdur-rahman-khan-a51ba33ab/

## Licence

arkBrowse is released under the [MIT Licence](LICENSE). It uses Qt,
PyQt6 and QtWebEngine under their own licences; Qt is a trademark of
The Qt Company, and this project is not endorsed by The Qt Company
or Riverbank Computing.
