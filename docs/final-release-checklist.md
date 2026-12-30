# arkBrowse — final release checklist

Order matters: final code push first, executable second, release last.

## 1. Final code push

- [ ] Full security + quality gate green (compile, full test suite,
      smoke tests, secret grep) before pushing.
- [ ] Push to `main` and read back the head commit on GitHub.
- [ ] Upload README screenshots to `docs/screenshots/` (see
      `docs/screenshots/README.md` for exact filenames) and confirm
      they render in the README on GitHub.
- [ ] Confirm README version, features and limitations match the
      final build.

## 2. Executable (only when requested)

- [ ] Build single-file `arkBrowse.exe` from the pushed final code,
      with a fresh version marker so it re-extracts over older copies.
- [ ] Record file size and SHA-256; verify a fresh extraction.
- [ ] Test on Windows: first run, start page, tabs/close button,
      Settings scroll, DevTools F12 close, YouTube/Facebook video
      behaviour, diagnostics page opens.

## 3. GitHub release (created manually)

- [ ] Tag: `v2.2.1` (or the bumped final version).
- [ ] Title: `arkBrowse v2.2.1 — privacy-first desktop browser`.
- [ ] Body: use `docs/release-notes-draft.md`, filling in the exe
      SHA-256.
- [ ] Attach `arkBrowse.exe`.
- [ ] Publish, then download from the release page once and confirm
      the file hash matches the notes.
- [ ] Close or update issue #5 wording if the engine decision
      changes; close the Phase 4 issue if still open.

## 4. After release

- [ ] Update README Download section with the release link.
- [ ] Announce (LinkedIn/WhatsApp) with the release link and one
      screenshot; no personal data in images.
