# arkBrowse Phase 2 — blocking test report

Date: 2026-12-29. Scope: blocking redesign (per-site pause, first/third
party, categorised rules, live honest counters, privacy panel, modes).
UI polish inventory prepared separately (`docs/ui-polish-inventory.md`);
major visual choices await the owner's full direction — the red shield
is the actual brand.

## What changed

- `core/blocking.py` (new, pure Python): categorised engine, registrable
  domain approximation (curated multi-part suffix subset, documented
  limits), per-page/session stats store.
- `filters.txt`: 204 categorised rules — ads 100, trackers 66, social
  12, strict 26. Broad functional domains removed (snapchat.com,
  adobe.io, oraclecloud.com, unity3d.com; unityads subdomain kept).
  Chat/consent/marketing/functional domains moved to Strict-only.
  Bundled and offline; no runtime list downloads.
- Interceptor: never blocks main-frame or first-party; Standard blocks
  ads+trackers, Strict adds social+strict; per-site pause via shield
  panel (remembered in settings for normal windows; incognito pauses
  are session-only and the persisted list is never read in incognito).
- Shield shows current-page blocked count (live, 700 ms refresh +
  navigation/tab hooks); tooltip adds session total. Start-page pills
  update live via JS and say "blocked requests", not "trackers".
- Privacy panel: this-page total, category breakdown, session total,
  mode/paused state, blocked domains with counts and categories, and a
  Pause/Resume button for the current site (reloads the page).
- Settings: blocking mode selector + allow-list manager (view/remove).
  Command palette: "Pause / Resume Blocking on This Site".

## Benchmark

`tools/benchmark_blocking.py`, 200,000 decisions over 5 representative
cases: ~0.21 s total, ~1.1 µs per decision (~946k decisions/sec) with
warm registrable-domain cache (real pages repeat hosts). Cold distinct
hosts measured ~13 µs per decision before caching. Either way the
interceptor is not a browsing bottleneck.

## Tests

| Suite | Result |
|---|---|
| `tests/test_phase2.py` (engine/categories/allowlist/stats) | 11 OK |
| `tests/test_gui_phase2.py` (interceptor, incognito pause, dialog) | 4 OK |
| Phase 1 suites (24 unit + 7 GUI) | OK, unchanged |
| Total `unittest discover -s tests` | 46 OK |
| `test_smoke.py` offscreen | 24 checks, ALL PASSED |

Headless note: this Linux box needs software-GL flags
(`QTWEBENGINE_CHROMIUM_FLAGS="--no-sandbox --disable-gpu"`); without
them Chromium's EGL init aborts the GUI suite. Environment issue, not
app code — the same suite passes with the flags.

## Owner Windows checklist (Phase 2)

1. Run the new single exe: first run re-extracts (new version marker),
   then arkBrowse opens; settings/bookmarks from Phase 1 remain.
2. Open a news/ad-heavy site: shield count rises as the page loads;
   click shield — panel lists blocked domains with categories.
3. Pause blocking on that site from the panel: page reloads, ads may
   appear, shield stays 0 there; restart arkBrowse — pause remembered.
4. Settings: the paused site is listed; remove it, save, revisit —
   blocking is back. Switch Strict mode: social/chat/consent widgets
   get blocked too; switch back to Standard.
5. Directly open a previously blocked domain (e.g. snapchat.com or
   doubleclick.net): page itself loads (main-frame never blocked).
6. Incognito: pause blocking on a site, close incognito, reopen —
   pause is gone; normal-window pauses do not apply in incognito.
7. New tab pills show live "blocked requests" and HTTPS upgrades.
8. A site that broke before (chat widget, comments, consent banner)
   works in Standard mode.

## Logged for later

- Phase 2 UI polish: awaiting owner direction (red brand unification).
- Phase 3: title bars, checkbox ticks, start-page bookmarks.
- Phase 4: README/licence/release process. Pre-release v0.1.0-phase1
  still unpublished (GitHub 2FA); not attempted in this phase.
- Registrable-domain list is a curated subset, not the full Public
  Suffix List (documented in `core/blocking.py`).
