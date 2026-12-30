# arkBrowse Phase 3.2 — realistic icons, landing/speed, video honesty

Date: 2026-12-30. Owner reports: Strict + resumed blocking still
stops videos after some time on YouTube, Facebook, Instagram and
many other sites; page landing/speed not pro enough; icons should
be more realistic. No exe until final push (owner direction).
Screenshots first for approval; push only after approval.

## Video root cause — confirmed by owner diagnostics

Owner diagnostics (2.1.1, Windows 10, QtWebEngine 6.11.2 /
Chromium 140, Remember me active, Standard, diagnostic logging
off): **h264 NOT supported, aac NOT supported**, vp9/av1 supported,
service_worker not supported, timezone Asia/Karachi.

Qt's prebuilt WebEngine (the PyPI PyQt6-WebEngine wheel arkBrowse
ships) is built without proprietary codecs. Qt documents MP4/H.264
support only when built with `-webengine-proprietary-codecs`, and
warns distributors must acquire codec licences:
https://doc.qt.io/qtwebengine/qtwebengine-features.html
No pip wheel variant with codecs exists; FFmpeg is linked into the
engine at build time, so no codec pack can be dropped in.
Facebook/Instagram reels are H.264/AAC-heavy, so they start then
stop. YouTube ordinary videos offer VP9 (playable), but some
sessions/formats still fail; blocking paused was proven to play
(27:58, Phase 2), resumed Strict/Standard stops.

Legitimate routes to real H.264/AAC, ranked:
1. **Default-browser handoff** (implemented, Ctrl+K): Edge/Chrome
   carry the codecs under their own licences. Zero cost.
2. **WebView2 engine option** (future, owner decision): Microsoft
   Edge WebView2 uses Windows Media Foundation for H.264/AAC.
   Earlier owner direction was stay on PyQt and slim it, so this
   is a decision for him, not a silent switch.
3. **Build Qt WebEngine from source** with
   `-webengine-proprietary-codecs`: Chromium-scale build (hours,
   ~100 GB class), maintained per Qt release, and H.264/AAC patent
   licensing falls on the distributor. Not feasible/zero-cost.

In-code mitigations implemented (never claim video fixed):
- Recognised video sites (now incl. facebook.com, instagram.com,
  tiktok.com, netflix/primevideo/hotstar, geo/hum/ary) auto-pause
  blocking by default — the only state proven to play — with an
  honest shield note and one-tap "Block trackers anyway" override.
- Settings: "Video compatibility (recommended)" toggle; Strict
  mode shows a warning that it can break video/chat/consent.
- Shield codec-limit notice on H.264-heavy sites + handoff hint.
- Diagnostics page explains codec rows and the ceiling.
- Standard remains the recommended default mode.

## Icons — realistic filled set

Thin line icons replaced with rich filled glyphs drawn as original
vector paths in `core/styles.py`: vertical gradient from the theme
colour, top highlight, soft offset shadow, consistent optical
size, pre-rendered Normal/Active/Selected/Disabled states (no SVG
render on hover). Red shield brand unchanged. Screenshots:
`ui-preview/10-window-realistic-icons.png`,
`11-toolbar-icons-closeup.png`, `12-sidebar-video-compat.png`,
`13-settings-phase32.png` (in the owner's preview folder).

## Landing / speed

- Smooth honest progress: bar eases toward the engine-reported
  percentage, never ahead of it; no fake jump; fills then hides.
- Preconnect debounced 180 ms (typing stays instant, host warmed
  once typing pauses, typed intent only).
- Omnibox suggestions: contains-filter, max 8, styled popup.
- Benchmark (local synthetic, headless, noisy; method in
  `tools/benchmark_pageload.py`): before raw 25 ms / arkBrowse
  41 ms / warm 31 ms / window 195 ms / 5 tabs 89 ms; after raw
  28 / arkBrowse 37 / warm 31 / window 198 / 5 tabs 58 ms.
  Within noise except tab creation; real landing feel is the
  owner's Windows/network proof. Remember-me disk cache remains
  the structural repeat-visit gain.

## Gate (before any push)

- Compile: OK. Full suite: **84 tests OK** (75 + 9 Phase 3.2).
- Smoke: ALL SMOKE TESTS PASSED. Secret grep: clean.
- Coverage: icon fill/states, video auto-pause + override,
  expanded video sites, setting validation, shield note/button,
  progress never exceeds reported, preconnect debounce, settings
  toggle + Strict warning.

## Ready to push (after screenshot approval)

Version 2.2.0. Changed: core/styles.py (icons), core/window.py
(progress/preconnect/shield), core/blocking.py (video sites,
auto-pause, H.264-heavy list), core/network.py (interceptor
auto-pause + counters), core/config.py, core/settings.py,
core/dialogs.py (toggle + Strict warning), core/diagnostics.py
(codec explanation), tests/test_phase32.py,
tests/test_gui_phase32.py, docs/phase3-2-report.md.
No exe. Owner releases final himself.
