import os
import subprocess, pathlib, re
ROOT=pathlib.Path(os.environ.get("ARKBROWSE_PACKAGE_BUILD", pathlib.Path(__file__).resolve().parent.parent/"package-build"))
SP=ROOT/"dist/arkBrowse-portable/runtime/Lib/site-packages"
BIN=SP/"PyQt6/Qt6/bin"
def imports(p):
    out=subprocess.run(["x86_64-w64-mingw32-objdump","-p",str(p)],capture_output=True,text=True).stdout
    return [m.lower() for m in re.findall(r'DLL Name: (\S+)',out)]
# roots: imported pyds + sip + webengine process + kept plugins
roots=[SP/f"PyQt6/{m}.pyd" for m in ["QtCore","QtGui","QtWidgets","QtPrintSupport","QtSvg","QtWebEngineCore","QtWebEngineWidgets","sip.cp312-win_amd64"]]
roots+=[BIN/"QtWebEngineProcess.exe"]
plug=SP/"PyQt6/Qt6/plugins"
for rel in ["platforms/qwindows.dll","iconengines/qsvgicon.dll","styles/qmodernwindowsstyle.dll",
 "imageformats/qgif.dll","imageformats/qico.dll","imageformats/qjpeg.dll","imageformats/qsvg.dll","imageformats/qwebp.dll",
 "tls/qschannelbackend.dll","tls/qcertonlybackend.dll","networkinformation/qnetworklistmanager.dll"]:
    roots.append(plug/rel)
byname={p.name.lower():p for p in BIN.glob("*.dll")}
seen=set(); queue=[]
for r in roots:
    print(r.name,"->",imports(r)); queue+=imports(r)
while queue:
    d=queue.pop()
    if d in seen: continue
    seen.add(d)
    if d in byname: queue+=imports(byname[d])
print("\nKEEP bin DLLs (closure):")
tot=0
for d in sorted(seen):
    if d in byname: tot+=byname[d].stat().st_size; print(f" {byname[d].name} {byname[d].stat().st_size/1e6:.1f}MB")
print(f"closure total {tot/1e6:.1f} MB")
print("\nDROP bin files:")
tot=0
for p in sorted(BIN.iterdir()):
    if p.name.lower() not in seen and p.name!="QtWebEngineProcess.exe":
        tot+=p.stat().st_size; print(f" {p.name} {p.stat().st_size/1e6:.1f}MB")
print(f"drop total {tot/1e6:.1f} MB")
(ROOT/"keep-dlls.txt").write_text("\n".join(sorted(seen)))
