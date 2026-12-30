# arkBrowse Phase 3.1 — video evidence, diagnostics crash, UI cleanup

Date: 2026-12-30. Owner retest: Phase 3 did not cure YouTube stops;
clicking diagnostics exited the app; settings labels clipped;
favourite-site blocks on the start page removed by owner direction.

## Root-cause ranking (evidence)

1. **Live profile storage-mode switch (diagnostics exit suspect,
   reproduced).** Settings re-applied profile settings immediately,
   so checking Remember me switched an in-use ephemeral profile to
   persistent storage/cache mid-session. In the combined test suite
   this sequence segfaulted (exit 139) at the diagnostics-button
   test; after making storage mode restart-only in code the same
   sequence passes. Owner screenshot showed Remember me checked.
   Fix: applied mode is fixed at profile first use; saved changes
   wait for restart and Settings/diagnostics say so explicitly.
2. **YouTube embedded-client attestation (SABR / PO token).**
   Phase 3 screenshots show 0 blocked requests with the video
   compatibility exception active, yet playback still buffers/stops,
   while Phase 2 with blocking paused played to 27:58. Current
   research reports YouTube serving an initial media window then
   requiring proof-of-origin attestation for some clients/sessions,
   with generic player errors; codec/Widevine is not the mechanism
   there. Sources:
   https://github.com/shy1132/vacuumtube/issues/189 and
   https://ytdlp.org/guides/fix-403-sabr
   arkBrowse does not forge PO tokens or use adblock-circumvention
   scriptlets. Legitimate options: sign in to YouTube with
   Remember me on (after restart), pause blocking per site, or
   "Open Current Page in Default Browser" (command palette).
3. **Proprietary codecs.** Qt prebuilt WebEngine is built without
   proprietary codecs, so H.264/AAC/Widevine may be absent; YouTube
   normally offers VP9 for ordinary videos, so this alone does not
   explain mid-video stops, but H.264-only/live content can fail.
   Source: https://doc.qt.io/archives/qt-5.11/qtwebengine-features.html
   Diagnostics now reports codecs; Widevine EME is checked only by
   an explicit button (automatic probing on diagnostics open was a
   crash suspect and is removed).
4. **Blocking interactions.** Media-element and service-worker
   requests are now always allowed and counted; never-block and
   video-compatibility allowances are counted for diagnostics.
   Idle-tab discard never touches current, audible-ever, split,
   loading, start-page or video-site tabs.

## Changes

- Diagnostics: Settings button defers past the modal dialog;
  open_diagnostics is exception-guarded; EME manual; report includes
  active-vs-saved restart state, blocked/allowed counters and the
  diagnostic-log tail.
- Opt-in diagnostic log (Settings, off by default): sanitised
  load/console/renderer events to diagnostics.log beside settings;
  URLs reduced to scheme/host/path, e-mails/tokens redacted,
  rotated at ~1 MB, never uploaded.
- Settings: short checkbox labels + wrapped hints, no horizontal
  scroll, wider dialog, restart-pending status, restart notice on
  save when restart-only settings change.
- Start page: favourite-site blocks removed entirely (bookmarks
  remain in sidebar and omnibox suggestions).
- Command palette: Open Current Page in Default Browser.
- Version 2.1.1.

## Gate results (before push)

- Compile: OK.
- Full unit/GUI suite: 75 tests OK (discover).
- Smoke: ALL SMOKE TESTS PASSED.
- Security/quality coverage in suite: diagnostics crash regression
  (real Settings button click), favourites removal, settings
  clipping, video/blocking rules, remember-me/incognito isolation,
  permission defaults, URL/scheme safety, log/diagnostics privacy.

## Owner retest

1. Join parts, run exe; Settings > Open diagnostics must open a tab.
2. Enable Diagnostic log, restart arkBrowse (Remember me also only
   applies after restart), sign in to YouTube if willing.
3. Play a long YouTube video in Strict with blocking resumed.
4. If it still stops: copy the diagnostics report (press Check
   Widevine first) and send it plus the exact error screenshot;
   diagnostics.log tail is included in the report.
5. Confirm start page has no favourite blocks and Settings text
   is not clipped.

Honest limit: if YouTube is attestation-gating this embedded
client/session, no legitimate in-app fix guarantees playback;
sign-in + Remember me, per-site pause, or default-browser handoff
are the remaining options. Only the owner's Windows retest proves
playback, diagnostics stability and captcha frequency.
