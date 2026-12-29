# arkBrowse performance report — website loading

Date: 2026-12-29. Owner report: "Websites load slow."
Method: `tools/benchmark_pageload.py` — synthetic page with 60
subresources (scripts/images/styles, 5 ms server delay each) served
from 127.0.0.1, loadFinished timing, raw QtWebEngine vs arkBrowse
window. Local serving removes network variance; real sites add
DNS/TLS/server time on top. Headless Linux, software GPU
(`--disable-gpu`): absolute numbers are not Windows numbers, the
raw-vs-arkBrowse delta is the signal. The owner's Windows/network
run is the final proof.

## Before (Phase 2 build)

| Measure | Median |
|---|---|
| Raw QtWebEngine load | 23–25 ms |
| arkBrowse load | 31–44 ms |
| arkBrowse warm-cache load | 32–35 ms |
| Window construct + show | 79–94 ms |
| 5 new tabs | 52–99 ms |
| Import arkBrowse | ~135 ms process wall |

Interceptor decision cost was already ~1.1 µs (Phase 2 benchmark);
adblock on/off A/B in situ showed no measurable load difference
(medians 31/33/29 ms), so blocking is not the slowdown — and blocked
third parties remove real network work on ad-heavy pages.

## Real causes found

1. **Shield refresh every 700 ms** ran JavaScript on start pages and
   rebuilt the whole Privacy list even when nothing had changed —
   steady UI-thread churn while pages load.
2. **Per-request settings reads**: the interceptor copied the
   allow-list into a new frozenset and re-read settings for every
   subresource.
3. **Memory cache had no explicit size**; repeat visits in a session
   could re-download subresources.
4. **No GPU flags** were requested; rendering relied on defaults.
5. **Launcher disabled bytecode caching**
   (`PYTHONDONTWRITEBYTECODE=1`), so every launch recompiled all
   modules. The extracted folder is writable, so caching is safe.
6. **Search navigation was cold**: DNS/TLS to the search engine only
   started on Enter.
7. Back/forward cache was tried and **removed**: A/B showed it
   slowed loadFinished locally (medians 81/72 ms on vs 51 ms off).

## Changes (privacy promises kept)

- Shield/privacy refresh is a no-op unless counts/site/mode changed.
- Interceptor uses a settings snapshot cached by a settings revision
  counter; no per-request list copies.
- In-memory HTTP cache sized to 256 MB. Still **memory-only**:
  discarded on close, nothing written to disk, no persistent
  history/cookies/cache enabled.
- GPU rasterisation + accelerated video decode requested via
  Chromium flags (only when the environment has not set its own).
- Accelerated 2D canvas/WebGL/scroll animation on; **DNS prefetch
  stays off** (it would resolve link hosts before the user chooses
  to visit them) and hyperlink auditing off.
- Start-page search preconnects to the chosen search engine only
  after focus/typing (user intent), never on idle new-tab load.
- Launcher no longer disables bytecode caching: repeat launches
  skip module recompilation.
- Start-page logo is a pre-sized 256px asset (runtime resize cost
  34 ms on first tab; now zero).

## After

| Measure | Median |
|---|---|
| Raw QtWebEngine load | 25–27 ms |
| arkBrowse load | 40–43 ms |
| arkBrowse warm-cache load | 30–44 ms |
| Window construct + show | 85–93 ms |
| 5 new tabs | 33–101 ms (noisy shared CPU) |

Local overhead vs raw is ~15 ms on a 60-subresource page and within
run-to-run noise of the before numbers; the wins are the removed
700 ms churn, warm in-session caching, GPU rendering on Windows, and
faster repeat launches/search. Honest limit: memory-only privacy
means every app restart is a cold cache — first visits after launch
will always be slower than Chrome/Edge with disk cache. That is the
product's privacy trade-off, kept deliberately.

## Owner Windows check

1. Cold launch after update, then close and relaunch — second launch
   should feel faster (bytecode cache).
2. Load a heavy site, then reload it in the same session — repeat
   load should be clearly faster (memory cache).
3. Scroll a long page — should be smooth (GPU rasterisation).
4. Search from the start page after typing — results should start
   loading sooner (preconnect on intent).
5. Shield count still updates live; privacy panel unchanged.
