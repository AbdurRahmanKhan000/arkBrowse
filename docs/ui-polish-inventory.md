# arkBrowse UI polish — inventory & options (awaiting owner direction)

Owner direction so far (2026-12-29): Phase 2 also includes a much better
interface; the red shield logo in the repo is the ACTUAL logo/brand.
Major visual choices are NOT finalised until his full direction arrives.
This file is preparation only — no redesign has been applied yet.

## Current brand surfaces (inconsistent: red vs cyan)

| Surface | Current state |
|---|---|
| `icon.ico` / exe icon | Red shield (actual logo) ✅ |
| `icon_512.png` | Red shield ✅ |
| `logo.png` (window icon) | Wide 489×187 image, used as window icon |
| Start page brand mark | Cyan SVG shield + cyan "Browse" wordmark |
| Obsidian Dark accent | Cyan `#00E5FF` (toolbar shield icon, highlights) |
| Other themes | Dark Slate blue, Cyberpunk pink, Classic Light blue |
| Incognito accent | Purple `#8B5CF6` |
| Settings / About | No logo shown; no About dialog exists |

## Known polish issues (from Phase 1 audit, logged for Phase 3)

- White Windows title bars over the dark UI (titlebar theming exists in
  styles.py; needs Windows verification).
- Checkbox tick rendering in Settings.
- Settings dialog title bar not themed; fixed minimum width, no scroll.
- Start page: bookmarks passed but never rendered; pills now live
  (Phase 2) but layout is the old design.
- Two brand identities (red logo vs cyan UI) — unify on red per owner.

## Options to decide with owner

1. Accent: red as the single brand accent in Obsidian Dark (keep other
   themes as alternatives), or red reserved for logo/shield only.
2. Start page: real red logo image vs redrawn red SVG mark; wordmark
   colour; bookmarks row on new tab.
3. Toolbar: shield icon red always, or theme accent with red badge count.
4. Window/taskbar icon: square red shield (`icon_512.png`) instead of
   the wide `logo.png`.
5. Settings: logo header + About section (version, ARK Ecosystem).
6. Density/spacing pass: toolbar, tabs, sidebar, dialogs — professional
   alignment, consistent radii and font sizes.

## Safe work that needs no decision

- Keep exe/NSIS icon red (already).
- Honest labels and live counters (done in Phase 2 blocking).
- Accessibility basics: tooltips, focus states, contrast checks.
