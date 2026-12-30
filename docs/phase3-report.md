# arkBrowse Phase 3 — speed, video, captcha reduction

Date: 2026-12-30. Owner symptoms: websites load slow; YouTube/other
videos play 10–15 s then stop with an on-screen error; frequent
reCAPTCHA. Exact error screenshot not yet provided, so this round
isolates variables and ships diagnostics instead of guessing.

## Diagnosis evidence

- Engine: QtWebEngine 6.11.2 / Chromium 140.0.7339.225 (checked via
  `qWebEngineChromiumVersion()`). The spoofed UA already claimed
  Chrome/140 on Windows, so major-version mismatch was NOT the cause;
  UA is now built from the real engine major + real OS.
- `PluginsEnabled` was False. In Chromium that gates internal media
  plugins (Widevine CDM, PDF); now True.
- `--enable-accelerated-video-decode` was forced on in the UI round,
  after which video stops were reported. Now a Settings toggle,
  safe default OFF (software decode), restart to apply.
- Blocking never touched googlevideo/ytimg/recaptcha/gstatic by
  rule, but there was no guarantee. Now an explicit never-block
  list (YouTube/video + reCAPTCHA/Google verification) wins over
  any filter rule, with tests.
- Local diagnostics run (Linux): VP9/AV1 supported, H.264/AAC and
  Widevine EME not available in this Linux wheel. Windows wheel may
  differ — `arkbrowse://diagnostics` on the owner's PC is the proof.
  YouTube can serve VP9, so missing H.264 alone does not explain
  stops; ad-rule interaction and GPU decode remain candidates his
  test isolates (pause blocking on youtube.com; toggle hardware
  video acceleration).
- Captcha: memory-only cookies/cache + fresh identity every restart
  is the main trigger. No bypass/solving; consistency + opt-in
  Remember-me are the legitimate reducers. Captchas cannot be
  eliminated.

Owner screenshot evidence (2026-12-30, YouTube VUoa94WUtWA, not
signed in): player error "Something went wrong. Refresh or try
again later. Learn more"; shield showed Strict mode, 4 blocked on
page (googleads.g.doubleclick.net x2, tpc.googlesyndication.com
x2). Fix: video-site compatibility — those ad endpoints are
allowed on video sites only (shield panel says so honestly),
still blocked everywhere else in Standard and Strict, with tests.
Not claimed fixed until he retests the same video on Windows.
White Windows title bar also addressed: DWM immersive dark (attrs
20+19) + Win11 caption/text colours, re-applied in showEvent after
the native window exists; his Windows run verifies.

## Changes

- Video: plugins on, hardware-decode toggle (default off),
  never-block video/captcha hosts, UA aligned to engine/OS,
  diagnostics page (codecs, EME, flags, modes; copyable, no
  personal data) via Settings, command palette, or typing
  `arkbrowse://diagnostics`.
- Remember-me (opt-in, default off): persistent cookies + disk
  cache in `%APPDATA%\arkBrowse\profile`, named profile, restart to
  apply; incognito always memory-only. Clear cookies/cache button.
- Speed/interaction: omnibox suggestions (bookmarks + session
  history, memory-only), preconnect only to the typed host/search
  engine, idle background tabs discarded after 15 min (never
  current/audible/loading/start-page), tab search already in the
  command palette.

## Benchmark (local synthetic, headless Linux, noisy shared CPU)

Before: raw median 43 ms, arkBrowse 52 ms, warm 51 ms, window
291 ms, 5 tabs 101 ms. After: raw 27 ms, arkBrowse 47 ms, warm
46 ms, window 161 ms, 5 tabs 97 ms. Within noise; the real speed
win available is Remember-me disk cache across restarts, which
local synthetic loads cannot show. Owner Windows feel is proof.

## Tests

63 tests OK (53 previous + 10 Phase 3), smoke ALL PASSED.
Diagnostics page rendered headlessly and codec rows filled by the
engine. Only his Windows run proves YouTube long playback, captcha
frequency, GPU decode behaviour and SmartScreen.
