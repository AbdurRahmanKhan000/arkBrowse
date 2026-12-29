; arkBrowse single-file launcher (NSIS)
;
; Produces ONE arkBrowse.exe the user can put anywhere and double-click.
; First run extracts the portable payload (app\ + runtime\ + launcher)
; to %LOCALAPPDATA%\arkBrowse-portable with a version marker, then
; launches it. Later runs see the marker and launch immediately.
; No admin rights, does not touch any source checkout or .venv.
; Settings stay in %APPDATA%\arkBrowse (shared with a source run).
;
; Build (payload = assembled portable folder, see packaging/README.md):
;   makensis -DPAYLOAD_DIR=<path-to>\arkBrowse-portable ^
;            -DOUT_FILE=<path-to>\arkBrowse.exe ^
;            packaging\arkbrowse-single.nsi
;
; Unsigned: Windows SmartScreen may show "More info" -> "Run anyway".

Unicode True
Target amd64-unicode
RequestExecutionLevel user
; Non-solid LZMA: solid mode crashes makensis on the ~200 MB
; Qt6WebEngineCore.dll in the Linux cross-build environment.
SetCompressor lzma
SetCompressorDictSize 8
ShowInstDetails show
AutoCloseWindow True

!ifndef PAYLOAD_DIR
  !define PAYLOAD_DIR "..\package-build\dist\arkBrowse-portable"
!endif
!ifndef OUT_FILE
  !define OUT_FILE "arkBrowse.exe"
!endif
!ifndef APP_VERSION
  !define APP_VERSION "phase2"
!endif
!define MARKER ".arkbrowse-version"

Name "arkBrowse"
OutFile "${OUT_FILE}"
!ifndef ICON_FILE
  !define ICON_FILE "../icon.ico"
!endif
Icon "${ICON_FILE}"
InstallDir "$LOCALAPPDATA\arkBrowse-portable"
VIProductVersion "0.2.0.0"
VIAddVersionKey "FileVersion" "0.2.0.0"
VIAddVersionKey "ProductName" "arkBrowse"
VIAddVersionKey "FileDescription" "arkBrowse - privacy-first desktop browser (single-file)"
VIAddVersionKey "CompanyName" "ARK Ecosystem"
VIAddVersionKey "LegalCopyright" "Abdur Rahman Khan"

Page instfiles

Var MarkerValue

Function .onInit
  ; Fast path: payload already extracted for this version -> silent launch.
  IfFileExists "$INSTDIR\arkBrowse.exe" 0 done
  IfFileExists "$INSTDIR\${MARKER}" 0 done
  FileOpen $0 "$INSTDIR\${MARKER}" r
  FileRead $0 $MarkerValue
  FileClose $0
  StrCmp $MarkerValue "${APP_VERSION}" 0 done
  SetSilent silent
  done:
FunctionEnd

Section "arkBrowse"
  StrCmp $MarkerValue "${APP_VERSION}" launch
  DetailPrint "Preparing arkBrowse (first run only)..."
  SetOutPath "$INSTDIR"
  File /r "${PAYLOAD_DIR}/*"
  FileOpen $0 "$INSTDIR\${MARKER}" w
  FileWrite $0 "${APP_VERSION}"
  FileClose $0
  DetailPrint "Starting arkBrowse..."
  launch:
  Exec '"$INSTDIR\arkBrowse.exe"'
SectionEnd
