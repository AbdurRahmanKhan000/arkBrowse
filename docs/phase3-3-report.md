# Phase 3.3 — DevTools close, Settings scroll, Classic Light removal, refactor

Version 2.2.1. Owner direction 2026-12-30 22:08 PKT. No exe (final push
only, when he asks); owner releases the final version himself.

## Owner-reported fixes

1. **DevTools X did nothing.** The X inside the Chromium DevTools
   frontend asks the host to close the window; QtWebEngine provides no
   such host action, so it was dead. DevTools now sits in a panel with
   arkBrowse's own header bar and a real close ✕ (plus F12 /
   Ctrl+Shift+I toggle). One `close_devtools()` path serves header X,
   F12 and tab-close. Regression test clicks the actual button.
2. **Settings wheel trap.** Scrolling with the cursor over a card
   changed the combo under the cursor. Combos and the allowlist now
   forward wheel events to the Settings scroll area (explicit
   forwarding with viewport-coordinate rebuild; the list's viewport
   child is filtered too). Keyboard arrows still work when focused.
   Test: wheel over every combo + allowlist scrolls the page, values
   unchanged.
3. **Classic Light removed** — palette, option and titlebar branches
   gone. A saved `Classic Light` setting fails validation and migrates
   to Obsidian Dark. Other themes unchanged.

## Refactor: logic faults found and fixed (whole-codebase audit)

- Incognito sidebar listed **normal-window downloads** (wrong list);
  incognito downloads now show in incognito only and are cleared when
  the last incognito window closes.
- Diagnostics "safe to share" report embedded the diagnostic-log tail
  (visited hosts). Tail excluded from the shareable report.
- Omnibox preconnect injected a `<link>` into the current web page,
  leaking the typed destination to page scripts. Start-page only now.
- Settings/quick toggles mutated shared state before save; failed save
  never rolled back. Snapshot/restore rollback added.
- Pausing blocking on localhost/intranet reported success but did
  nothing (validation required a dot; `set()` result ignored). Fixed
  and tested; invalid hosts still rejected.
- Remember-me off now **erases** the persistent profile directory at
  next startup instead of resurrecting old cookies on re-enable.
- WebSocket (`ws`/`wss`) subresources bypassed blocking; now checked.
- Incognito can no longer mutate persisted allowlist/Remember-me or
  quick-toggle theme/adblock into settings.json.
- Single-instance lock (`QLockFile`): second launch no longer
  clobbers settings or shares the profile directory.
- Permission prompt: "Allow once" was session-remembered — relabelled
  "Allow for this session", shows full origin (scheme/host/port),
  cleared by Clear browsing data.
- Certificate prompt now names the host being trusted.
- `window.open`/OAuth popups get `about:blank`, not the start page.
- Idle-tab discard: audible exemption was add-only; tab activity now
  noted on selection; per-tab dicts cleaned on close; closed-tab
  history bounded (25) and cleared with browsing data.
- Internal-page flags (`_ark_diagnostics`) cleared on navigation;
  theme change no longer clobbers an open diagnostics tab and now
  refreshes the split start page too.
- Shield refresh signature includes video-compat state.
- Clear browsing data / screenshot save report failure honestly.
- Block stats: case-sensitive paths, capped at 200 pages.
- URL validation rejects port 0; IPv6 origins bracketed in
  permission keys.
- Reader mode list HTML built from escaped text, not raw `innerHTML`.
- Settings `get`/`set` deepcopy containers (no mutation past
  validation/revision); allowlist deduped.
- Dead code removed: `DEFAULT_USER_AGENT`, write-only
  `_download_incognito`.

Not changed (documented limits): H.264/AAC codec ceiling, YouTube
attestation, interceptor counter semantics, settings forward-compat
unknown keys.

## Gate

Compile OK; **101 tests OK** (89 + 12 new Phase 3.3); smoke ALL
PASSED; secret grep clean. Security + quality suites green before push.
