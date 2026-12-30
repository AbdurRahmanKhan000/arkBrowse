<p align="center">
  <img src="icon_512.png" width="120" alt="arkBrowse red shield logo"/>
</p>

<h1 align="center">arkBrowse</h1>

<p align="center">
  A fast, privacy-first desktop browser with an Apple-feel interface,
  built with Python, PyQt6 and QtWebEngine (Chromium).
</p>

<p align="center">
  Part of the <strong>ARK Ecosystem</strong> · Version 2.2.1
</p>

![arkBrowse start page](docs/screenshots/start-page.png)

![arkBrowse main window](docs/screenshots/main-window.png)

## Why arkBrowse

arkBrowse was the first project of the ARK Ecosystem. It is a modular
desktop browser — not a single file — with privacy defaults that are
on from the first launch: memory-only browsing profiles, built-in
ad/tracker blocking, HTTPS warnings, and no account, no sync, no
telemetry.

## Features

- **Privacy blocking** — bundled, offline filter rules in two modes:
  **Standard** (ads + trackers, recommended) and **Strict**
  (+ social/strict rules). First-party resources are never blocked.
- **Per-site pause** — pause blocking on the current site from the
  Privacy Shield panel; remembered for normal windows, session-only
  in incognito. A Settings allow-list manager shows every paused site.
- **Live Privacy Shield** — per-page and session blocked-request
  counts with a category breakdown and blocked-domain list.
- **Memory-only by default** — normal and incognito profiles keep
  cookies, cache and history in memory only. Nothing browsing-related
  is written to disk unless you opt in.
- **Remember me (opt-in, off by default)** — persistent cookies and
  disk cache for normal windows, so sign-ins survive restarts and
  repeat visits load faster. Incognito is always memory-only.
- **Incognito windows** — isolated profile, purple accent, bookmarks
  hidden, pauses and downloads kept separate and cleared on close.
- **HTTPS protection** — top-level HTTP warnings with an HTTPS
  upgrade path, certificate prompts that name the host, and
  localhost/LAN development servers left usable.
- **Permissions, default-deny** — camera, microphone, location,
  notifications and similar requests prompt with the site and
  capability named; decisions are in-memory only.
- **Apple-feel interface** — red shield brand, filled realistic
  icons, equal-width pill tabs with a precise close button, pill
  address bar with suggestions, command palette (Ctrl+K), split-screen
  study view, sidebar (bookmarks / downloads / Privacy Shield),
  reader mode, and grouped-card Settings.
- **Diagnostics** — `arkbrowse://diagnostics` shows engine/Chromium
  version, codec support, GPU flags, cookie/cache mode and blocking
  state in a copyable report with no personal data. An opt-in local
  diagnostic log (off by default) records sanitised errors and is
  never uploaded.
- **Video compatibility** — recognised video sites auto-pause
  blocking by default (the state proven to play), with an honest
  shield note, one-tap override, and “Open Current Page in Default
  Browser” in the command palette.

![Toolbar icons](docs/screenshots/toolbar-icons.png)

![Tabs](docs/screenshots/tabs.png)

![Settings](docs/screenshots/settings.png)

## Honest limitations

- **Video codecs:** Qt's prebuilt WebEngine ships **without
  proprietary codecs**, so **H.264 and AAC are not supported**;
  VP9 and AV1 are. YouTube usually works via VP9; H.264-heavy sites
  (Facebook, Instagram reels) may stop or buffer. There is no pip
  wheel or codec pack that adds H.264/AAC — that needs a custom Qt
  source build with patent-licensing duties, or a different engine.
  See issue #5.
- **Memory-only privacy has a cost:** a cold cache every restart
  means first visits load slower than disk-cached browsers, and
  sites may show reCAPTCHA more often. Remember me (opt-in) is the
  trade-off switch.
- **Unsigned builds:** Windows SmartScreen may warn on first run of a
  downloaded executable (More info → Run anyway).

## Download

A packaged Windows release will be published from this repository's
Releases page. Until then, run from source below.

## Run from source

Requirements: Python 3.11+ and the pinned dependencies in
`requirements.txt` (PyQt6 and PyQt6-WebEngine versions must match
exactly).

```powershell
git clone https://github.com/AbdurRahmanKhan000/arkBrowse.git
cd arkBrowse
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python arkbrowse.py
```

On Linux/macOS the same steps apply with `python3 -m venv .venv` and
`source .venv/bin/activate`.

## Settings and data

- Settings: `%APPDATA%\arkBrowse\settings.json` on Windows
  (`~/.config/arkBrowse/settings.json` on Linux).
- Remember-me profile (only when enabled):
  `%APPDATA%\arkBrowse\profile`.
- Deleting the `%APPDATA%\arkBrowse` folder removes settings,
  bookmarks and any remembered profile completely.

## Keyboard shortcuts

| Shortcut | Action |
|---|---|
| Ctrl+T / Ctrl+W | New tab / close tab |
| Ctrl+Shift+T | Reopen closed tab |
| Ctrl+N / Ctrl+Shift+N | New window / incognito window |
| Ctrl+K | Command palette (incl. tab search) |
| Ctrl+L | Focus address bar |
| Ctrl+B | Sidebar |
| Alt+S | Split-screen study view |
| Alt+R | Reader mode |
| F12 / Ctrl+Shift+I | Developer tools (toggle) |

## Project structure

```text
arkbrowse.py      Entry point
core/             Window, views, network/blocking, settings,
                  start page, styles/icons, dialogs, diagnostics
filters.txt       Bundled categorised blocking rules
tests/            Unit and GUI test suites
docs/             Phase reports, performance and release documents
packaging/        Portable / single-file Windows packaging scripts
tools/            Benchmarks and asset generation
```

## Contributing

Issues and suggestions are welcome in
[GitHub Issues](https://github.com/AbdurRahmanKhan000/arkBrowse/issues).
Please include the diagnostics report (`arkbrowse://diagnostics`,
Copy report) for video, captcha or speed problems — it contains no
personal data.

## Author

**Abdur Rahman Khan** — Software Engineering student at the
University of Engineering and Technology Peshawar, developer of the
ARK Ecosystem tools.

- GitHub: https://github.com/AbdurRahmanKhan000
- LinkedIn: https://www.linkedin.com/in/abdur-rahman-khan-a51ba33ab/

## Licence

arkBrowse is released under the [MIT Licence](LICENSE).

arkBrowse uses Qt / PyQt6 / QtWebEngine under their own licences
(LGPLv3 for the open-source Qt libraries, dynamically linked; PyQt6
is GPLv3/commercial — see the Riverbank and Qt licensing pages for
terms that apply to redistribution). Qt is a trademark of The Qt
Company; this project is not endorsed by The Qt Company or Riverbank
Computing.
