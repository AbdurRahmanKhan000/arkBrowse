import os
import pathlib, shutil, json
ROOT=pathlib.Path(os.environ.get("ARKBROWSE_PACKAGE_BUILD", pathlib.Path(__file__).resolve().parent.parent/"package-build"))
DIST=ROOT/"dist/arkBrowse-portable"; RT=DIST/"runtime"; SP=RT/"Lib/site-packages"; PQ=SP/"PyQt6"; QT=PQ/"Qt6"
def sz(p): return p.stat().st_size if p.is_file() else sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
log=[]
def rm(p, why):
    p=pathlib.Path(p)
    if not p.exists(): return
    s=sz(p); log.append((str(p.relative_to(DIST)),s,why))
    shutil.rmtree(p) if p.is_dir() else p.unlink()
before=sz(DIST)
# 1 bin DLLs not in closure, except dynamic-load keeps
keep=set((ROOT/"keep-dlls.txt").read_text().split()) | {"qtwebengineprocess.exe","qt.conf",
 "opengl32sw.dll","d3dcompiler_47.dll","avcodec-61.dll","avformat-61.dll","avutil-59.dll","swresample-5.dll","swscale-8.dll"}
for p in list((QT/"bin").iterdir()):
    if p.name.lower() not in keep: rm(p,"DLL not in import closure of imported modules/plugins/WebEngineProcess")
# 2 qml, qsci
rm(QT/"qml","QML files unused (app is Widgets; Qt6Qml/Quick DLLs kept - in WebEngine closure)")
rm(QT/"qsci","QScintilla API files unused")
rm(QT/"lib","empty/.lib dir")
# 3 resources debug
for p in list((QT/"resources").glob("*.debug.*")): rm(p,"debug resource pak, release paks kept")
# 4 translations except en + en-US locale
for p in list((QT/"translations").iterdir()):
    if p.is_dir():
        for f in list(p.iterdir()):
            if f.name!="en-US.pak": rm(f,"non-en-US WebEngine locale")
    elif "_en.qm" not in p.name: rm(p,"non-English Qt translation")
# 5 plugins keep-list
keep_plug={"platforms/qwindows.dll","iconengines/qsvgicon.dll","styles/qmodernwindowsstyle.dll",
 "imageformats/qgif.dll","imageformats/qico.dll","imageformats/qjpeg.dll","imageformats/qsvg.dll","imageformats/qwebp.dll",
 "tls/qschannelbackend.dll","tls/qcertonlybackend.dll","networkinformation/qnetworklistmanager.dll"}
for p in list((QT/"plugins").rglob("*")):
    if p.is_file() and str(p.relative_to(QT/"plugins")) not in keep_plug: rm(p,"plugin for unused Qt module / non-Windows platform")
for p in sorted((QT/"plugins").rglob("*"),reverse=True):
    if p.is_dir() and not any(p.iterdir()): p.rmdir()
# 6 PyQt6 pyds/pyi/bindings/uic/lupdate
keep_pyd={"QtCore","QtGui","QtWidgets","QtPrintSupport","QtSvg","QtWebEngineCore","QtWebEngineWidgets",
 "QtNetwork","QtWebChannel","QtPositioning","QtOpenGL","QtQml","QtQuick","sip.cp312-win_amd64"}
for p in list(PQ.iterdir()):
    if p.suffix==".pyd" and p.stem not in keep_pyd: rm(p,"PyQt module not imported by arkBrowse (grep)")
    elif p.suffix==".pyi": rm(p,"type stub, runtime-unused")
for d in ["bindings","uic","lupdate"]: rm(PQ/d,"build/dev tooling, runtime-unused")
# 7 pycache/tests anywhere
for p in list(DIST.rglob("__pycache__")): rm(p,"bytecode cache")
print(f"BEFORE {before} AFTER {sz(DIST)} SAVED {before-sz(DIST)}")
from collections import defaultdict
agg=defaultdict(int)
for path,s,why in log: agg[why]+=s
for k,v in sorted(agg.items(),key=lambda x:-x[1]): print(f"{v/1e6:8.1f} MB  {k}")
(ROOT/"strip-log.json").write_text(json.dumps(log,indent=1))
