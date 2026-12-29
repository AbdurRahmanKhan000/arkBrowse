// arkBrowse portable launcher — native Win32, GUI subsystem, no console.
// Layout (all relative to this exe):
//   arkBrowse.exe          <- this launcher (ZIP root)
//   app\arkbrowse.py       <- application entry point (+ core\, assets)
//   runtime\pythonw.exe    <- embeddable Python 3.12
//   runtime\Lib\site-packages\PyQt6\...
// Sets PYTHONHOME/PATH/QT_PLUGIN_PATH/QTWEBENGINEPROCESS_PATH, forwards
// args, waits, propagates exit code, MessageBox on launch failure.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>
#include <wchar.h>
#include <stdlib.h>

static void fail(const wchar_t *what, DWORD err) {
    wchar_t msg[1024];
    wsprintfW(msg, L"arkBrowse could not start.\n\n%s\n(Windows error %lu)\n\n"
                   L"Keep arkBrowse.exe together with the app\\ and runtime\\ folders.",
              what, (unsigned long)err);
    MessageBoxW(NULL, msg, L"arkBrowse", MB_OK | MB_ICONERROR);
}

static BOOL exists(const wchar_t *p) {
    DWORD a = GetFileAttributesW(p);
    return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY);
}

int WINAPI wWinMain(HINSTANCE hInst, HINSTANCE hPrev, LPWSTR cmdLine, int show) {
    (void)hInst; (void)hPrev; (void)show;
    wchar_t exeDir[MAX_PATH];
    DWORD n = GetModuleFileNameW(NULL, exeDir, MAX_PATH);
    if (!n || n >= MAX_PATH) { fail(L"Could not locate arkBrowse.exe.", GetLastError()); return 1; }
    wchar_t *slash = wcsrchr(exeDir, L'\\');
    if (slash) *slash = L'\0';

    wchar_t pythonw[MAX_PATH], entry[MAX_PATH], runtime[MAX_PATH];
    wsprintfW(runtime, L"%s\\runtime", exeDir);
    wsprintfW(pythonw, L"%s\\runtime\\pythonw.exe", exeDir);
    wsprintfW(entry,   L"%s\\app\\arkbrowse.py", exeDir);
    if (!exists(pythonw)) { fail(L"Missing runtime\\pythonw.exe", ERROR_FILE_NOT_FOUND); return 2; }
    if (!exists(entry))   { fail(L"Missing app\\arkbrowse.py", ERROR_FILE_NOT_FOUND); return 2; }

    // Environment for the child (inherited). Relative-derived, absolute at runtime only.
    wchar_t buf[8192], oldPath[4096];
    SetEnvironmentVariableW(L"PYTHONHOME", runtime);
    SetEnvironmentVariableW(L"PYTHONNOUSERSITE", L"1");
    // Bytecode caching stays ON: the extracted folder is writable
    // (%LOCALAPPDATA%), so repeat launches skip recompiling modules.
    wsprintfW(buf, L"%s\\Lib\\site-packages\\PyQt6\\Qt6\\plugins", runtime);
    SetEnvironmentVariableW(L"QT_PLUGIN_PATH", buf);
    wsprintfW(buf, L"%s\\Lib\\site-packages\\PyQt6\\Qt6\\bin\\QtWebEngineProcess.exe", runtime);
    SetEnvironmentVariableW(L"QTWEBENGINEPROCESS_PATH", buf);
    wsprintfW(buf, L"%s\\Lib\\site-packages\\PyQt6\\Qt6", runtime);
    SetEnvironmentVariableW(L"QT_QPA_PLATFORM_PLUGIN_PATH", NULL); // let qt.conf decide
    DWORD plen = GetEnvironmentVariableW(L"PATH", oldPath, 4096);
    if (plen && plen < 4096)
        wsprintfW(buf, L"%s;%s\\Lib\\site-packages\\PyQt6\\Qt6\\bin;%s", runtime, runtime, oldPath);
    else
        wsprintfW(buf, L"%s;%s\\Lib\\site-packages\\PyQt6\\Qt6\\bin", runtime, runtime);
    SetEnvironmentVariableW(L"PATH", buf);

    // Command line: "pythonw.exe" "app\arkbrowse.py" <forwarded args verbatim>
    size_t cap = wcslen(pythonw) + wcslen(entry) + wcslen(cmdLine) + 16;
    wchar_t *cmd = (wchar_t*)malloc(cap * sizeof(wchar_t));
    if (!cmd) { fail(L"Out of memory.", ERROR_NOT_ENOUGH_MEMORY); return 1; }
    wsprintfW(cmd, L"\"%s\" \"%s\"", pythonw, entry);
    if (cmdLine && *cmdLine) { wcscat(cmd, L" "); wcscat(cmd, cmdLine); }

    STARTUPINFOW si; PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof(si)); si.cb = sizeof(si);
    ZeroMemory(&pi, sizeof(pi));
    // Working dir = app\ so relative asset/settings paths behave as in repo.
    wchar_t appDir[MAX_PATH]; wsprintfW(appDir, L"%s\\app", exeDir);
    BOOL ok = CreateProcessW(pythonw, cmd, NULL, NULL, FALSE, 0, NULL, appDir, &si, &pi);
    free(cmd);
    if (!ok) { fail(L"Failed to launch the embedded Python runtime.", GetLastError()); return 3; }
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD code = 0; GetExitCodeProcess(pi.hProcess, &code);
    CloseHandle(pi.hThread); CloseHandle(pi.hProcess);
    return (int)code;
}
