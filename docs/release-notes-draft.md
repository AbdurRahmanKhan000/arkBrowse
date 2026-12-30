# arkBrowse — final release notes (draft)

Suggested version/tag: **v2.2.1** (matches `APP_VERSION`), or bump to
v2.3.0 if the final build adds anything after Phase 4.

## Title

arkBrowse v2.2.1 — privacy-first desktop browser

## Highlights

- Apple-feel interface: red shield brand, filled realistic icons,
  equal-width pill tabs, command palette, split-screen study view,
  grouped-card Settings.
- Privacy blocking: Standard (ads + trackers) and Strict modes,
  per-site pause, live Privacy Shield counts, first-party protection.
- Memory-only profiles by default; opt-in Remember me for persistent
  sign-ins and faster repeat visits; incognito always memory-only.
- HTTPS warnings/upgrades, certificate prompts, default-deny site
  permissions.
- Diagnostics page (`arkbrowse://diagnostics`) with a copyable,
  personal-data-free report.
- Video-site compatibility handling with honest shield notes and
  default-browser handoff.

## Known limitations

- H.264/AAC video is not supported in Qt's prebuilt WebEngine
  (VP9/AV1 are). Facebook/Instagram-style H.264 video may stop or
  buffer; see README and issue #5.
- Memory-only mode means a cold cache each restart and possibly
  more frequent reCAPTCHA. Remember me trades that for persistence.
- The Windows executable is unsigned; SmartScreen may warn
  (More info → Run anyway).

## Download

- `arkBrowse.exe` — single-file Windows build (per-user, no admin;
  first run unpacks to `%LOCALAPPDATA%\arkBrowse-portable`).
- SHA-256: `<fill in after final exe build>`
- Settings live in `%APPDATA%\arkBrowse`; deleting that folder
  removes settings/bookmarks/profile completely.

## Source

Python + PyQt6 + QtWebEngine. Run-from-source steps are in README.
Licensed under MIT; Qt/PyQt components under their own licences.
