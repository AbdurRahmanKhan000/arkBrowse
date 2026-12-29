# arkBrowse portable Windows package

Goal: extract the ZIP, double-click `arkBrowse.exe`, run — no Python,
no virtual environment, no pip installs.

## Layout

```
arkBrowse-portable\
  arkBrowse.exe     native launcher (double-click this)
  README.txt
  app\              arkbrowse.py, core\, filters.txt, logo/icons
                  (icon_512.png, icon_256.png, assets\check-white.png required)
  runtime\          embeddable Python 3.12 + stripped PyQt6/QtWebEngine
```

Settings are stored per-user in `%APPDATA%\arkBrowse\settings.json`,
never inside the package folder.

## How it is built (Linux cross-packaging)

1. Download embeddable Python 3.12.10 amd64 from python.org and the
   `win_amd64` wheels for `PyQt6==6.11.0` / `PyQt6-WebEngine==6.11.0`
   (exact pins from `requirements.txt`) into `package-build/downloads/`.
2. `python3 packaging/assemble.py` — unpack runtime + wheels.
3. `python3 packaging/closure.py` — transitive DLL import closure via
   `objdump`, so only Qt DLLs something kept actually imports survive.
4. `python3 packaging/strip.py` — remove debug `.pak`s, non-English
   locales/translations, QML files, unused plugins/modules, `.pyi`
   stubs and dev tooling. QtWebEngine essentials are always kept:
   `QtWebEngineProcess.exe`, `icudtl.dat`, release `.pak`s, `qt.conf`,
   `qwindows` platform plugin. No UPX (Defender/corruption risk).
5. Compile the launcher with the normal mingw driver (never rust-lld):

   ```
   x86_64-w64-mingw32-windres packaging/launcher.rc -O coff -o launcher_res.o
   x86_64-w64-mingw32-gcc -O2 -mwindows -municode -static \
       -o arkBrowse.exe packaging/launcher.c launcher_res.o
   ```

   The launcher finds its own folder, sets `PYTHONHOME`, `PATH`,
   `QT_PLUGIN_PATH` and `QTWEBENGINEPROCESS_PATH` relative to it,
   launches `runtime\pythonw.exe app\arkbrowse.py`, forwards arguments,
   waits, and propagates the exit code. No console window.
6. Copy the app into `app\`, add `README.txt`, zip the folder.

`ARKBROWSE_PACKAGE_BUILD` overrides the build directory
(default: `package-build/` in the repo root, git-ignored).

## Size honesty

QtWebEngine bundles Chromium: `Qt6WebEngineCore.dll` alone is ~203 MB.
Stripping brings the ~560 MB venv folder to ~362 MB extracted /
~156 MB ZIP. It cannot go dramatically lower while staying on
PyQt6/QtWebEngine — that is the accepted trade-off of this stack.
