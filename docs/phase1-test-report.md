# arkBrowse Phase 1 — test report

Date: 2026-12-29. Stack: Python 3.12, PyQt6 6.11.0, QtWebEngine (Chromium).
Scope: Phase 1 foundation fixes + slim portable Windows package.
Method: automated unit tests (`tests/test_phase1.py`, 24 tests), headless
GUI component tests (`tests/test_gui_phase1.py`, 7 tests, Qt offscreen),
existing smoke harness (`test_smoke.py`, 24 checks), package verification
(fresh unzip, PE inspection, path grep). Real Windows execution is the
owner's test — items that only Windows can prove are marked **WIN**.

## Results summary

| Suite | Result |
|---|---|
| `python -m unittest discover -s tests` | 31 tests, OK |
| `python test_smoke.py` (offscreen) | 24 checks, ALL SMOKE TESTS PASSED |
| `py_compile` all app/test/packaging files | OK |
| Portable ZIP fresh-unzip verification | 149 files, layout correct, no `.venv`, no absolute paths |

Two real defects were found by testing and fixed during Phase 1:
the search-bridge origin check initially blocked the start page itself
(`setHtml` navigates via an internal `data:` URL and reports an empty
`url()`), caught by the smoke harness failing where the original passed.

## Component matrix

Legend: ✅ automated pass · 🧪 headless GUI pass · **WIN** = needs the
owner's Windows run · 📋 logged for a later phase (not silently fixed).

| Component | Technical / reliability | UX | Security / privacy | Status |
|---|---|---|---|---|
| Entry / startup | Window constructs, start page loads | Obsidian Dark start page | No repo settings inherited | 🧪 + **WIN** (exe launch) |
| Window / tabs | Add/close/reopen/cycle in smoke + GUI tests | Tab buttons, tooltips | Closed-tab list memory-only | 🧪 |
| Omnibox / URL parsing | 30+ classification cases: local/LAN→http, public→https, invalid ports→search, IDN, IPv6 | Bare word stays search | Dangerous schemes never navigate; credentials rejected | ✅ |
| Navigation / history | Back/forward/reload wired to active pane | Stop/reload state | file:// only when typed; javascript/data/blob blocked top-level | 🧪 + **WIN** |
| Start page / search bridge | Bridge parses to search/address | Search box, pills | Origin check: only start page may use `arkbrowse://search`; bridge scheme allowlist | ✅🧪 |
| Blocking / filters | Filter parsing unchanged, >100 rules load | Shield counter | Host-only blocking unchanged (Phase 2 redesign) | ✅ 📋 |
| HTTPS upgrade / warning | Main-frame GET only; POST and custom ports never auto-upgraded; LAN exempt | Warning dialog with Use HTTPS / Continue / Cancel | No silent POST loss; session-only HTTP exceptions | ✅ + **WIN** (dialog) |
| Certificates | Overridable-only prompt, default Go back | Clear warning text | No silent acceptance | 🧪 code path, **WIN** live site |
| Profiles normal/incognito | Separate profiles + session policies verified | Incognito badge/labels | Normal window from incognito gets normal profile; bookmarks/downloads/permissions isolated | 🧪 |
| Bookmarks | Toggle/add/remove, validation | Star sync, sidebar | Incognito cannot save/change bookmarks; dangerous URLs rejected | ✅🧪 |
| Downloads | Save dialog, progress records | Sidebar list | Normal/incognito lists strictly separated | ✅ + **WIN** (real download) |
| Permissions | Feature enum verified against PyQt6 6.11 API | Prompt names site + capability, Block is default | Default-deny, per-origin memory-only, incognito isolated, non-web origins denied | 🧪 (fake dialog) + **WIN** (real site prompt) |
| Fullscreen / auth | `fullScreenRequested` + `authenticationRequired` handled | Window mirrors fullscreen; sign-in dialog | Credentials never stored | 🧪 code path, **WIN** live |
| Split view | Active-pane tracking, focus indication | Ctrl+W closes split, not a tab; find/reader/screenshot/zoom/bookmark target focused pane | — | 🧪 |
| Sidebar | Bookmarks/downloads/privacy populate | Single-activation (double-fire fixed) | Incognito downloads only in incognito | 🧪 |
| Command palette | Commands target active pane | Ctrl+K list/filter | — | 🧪 construction, **WIN** feel |
| Reader / screenshot / print | Reader overlay, viewport grab, print dialog wired to active pane | Toasts | Reader runs in page context only | **WIN** |
| DevTools | DevTools page created on the window's own profile | F12 toggle, hides when target tab closes | Incognito never inspects via normal profile | 🧪 + **WIN** |
| Settings persistence | Round-trip, corrupt-file fallback, save-failure surfaces (`last_error` + dialogs/toasts) | Invalid homepage rejected with message | No repo `settings.json` migration; fresh = Obsidian Dark; dangerous homepage/bookmarks rejected | ✅ |
| Themes / styles | QSS builds for 4 themes × incognito | Active-pane accent border | — | ✅🧪 |
| Dialogs / toasts | Settings save/validation paths | "Block ads & known trackers" mnemonic fixed (`&&`) | Privacy note corrected (downloads saved where chosen) | 🧪 |
| Context menu | Link/image/editable/selection actions | Shortcuts shown | Open-in-incognito uses isolated window | **WIN** |
| Keyboard shortcuts | Ctrl+T/W/L/K/B/D/F, Alt+R/S, F12, zoom, tab cycling wired | Ctrl+W pane-aware | — | 🧪 (Ctrl+W), **WIN** rest |
| Packaging / launcher | Embeddable Python + stripped Qt; PE32+ GUI x86-64 for launcher/pythonw/QtWebEngineProcess; fresh-unzip verified | Double-click `arkBrowse.exe`, no console, MessageBox on missing files | No `.venv`, no absolute paths, settings in `%APPDATA%`, unsigned (SmartScreen expected) | ✅ here, **WIN** run |

## Package sizes

| | Size |
|---|---|
| Owner's current folder (venv) | ~560 MB |
| Assembled runtime before stripping | 598.5 MB |
| Portable folder after stripping | 361.8 MB (149 files) |
| ZIP download | 156.1 MB |

Floor is Chromium itself (`Qt6WebEngineCore.dll` ≈ 203 MB); see
`packaging/README.md` for what was stripped and why it is safe.

## Logged for later phases (found, not fixed in Phase 1)

- Phase 2 (blocking): allow-list/per-site escape, first/third-party
  distinction, honest "trackers" labelling, live counters.
- Phase 3 (UI polish): white Windows title bars, checkbox tick rendering,
  red-vs-cyan brand identity, bookmarks on the new-tab page, start-page
  search without JavaScript, load-progress/omnibox edge cases.
- Phase 4: README rewrite (single-file claim, degree name, licence),
  release process, signing decision.

## Owner Windows test checklist

1. Extract ZIP (try a path with spaces), double-click `arkBrowse.exe`;
   SmartScreen → More info → Run anyway. Start page appears, Obsidian Dark.
2. Browse a heavy site (YouTube/LinkedIn), new tab, back/forward, reload.
3. Omnibox: `localhost:8000` (or any local server), `192.168.1.1`,
   `example.com:99999` (should search), a normal domain (https).
4. HTTP site: warning appears; Use HTTPS / Continue / Cancel each work.
5. Incognito window: bookmark star shows "not saved" toast; download a
   file there, confirm it does not appear in a normal window's Downloads;
   Ctrl+N from incognito opens a normal window.
6. Split view (Alt+S): click split pane, Ctrl+W closes split only;
   Ctrl+F find works in the focused pane.
7. Permission site (camera/mic/location test page): prompt appears,
   Block is default; Allow once works; choice remembered until restart.
8. Download a file in a normal window; check Downloads sidebar + folder.
9. F12 DevTools opens; reader (Alt+R), screenshot (Ctrl+Shift+S), print.
10. Settings: change theme/homepage, restart, settings persist;
    "Block ads & known trackers" label reads correctly.
11. Close and reopen: history/cookies gone, bookmarks/settings remain.
