import zipfile, os, shutil, pathlib, subprocess, json, collections
ROOT=pathlib.Path(os.environ.get("ARKBROWSE_PACKAGE_BUILD", pathlib.Path(__file__).resolve().parent.parent/"package-build"))
DL=ROOT/"downloads"; DIST=ROOT/"dist/arkBrowse-portable"; RT=DIST/"runtime"
if RT.exists(): shutil.rmtree(RT)
RT.mkdir(parents=True)
with zipfile.ZipFile(DL/"python-3.12.10-embed-amd64.zip") as z: z.extractall(RT)
sp=RT/"Lib/site-packages"; sp.mkdir(parents=True)
for whl in sorted(DL.glob("*.whl")):
    print("extract",whl.name)
    with zipfile.ZipFile(whl) as z: z.extractall(sp)
def size(p): return sum(f.stat().st_size for f in pathlib.Path(p).rglob("*") if f.is_file())
print("BEFORE_BYTES",size(DIST), "runtime",size(RT))
# top components before
for p in sorted(RT.rglob("*"), key=lambda x: -size(x) if x.is_dir() else -x.stat().st_size)[:5]: pass
qt=sp/"PyQt6/Qt6"
print("Qt6 subdirs:")
for p in sorted(qt.iterdir()): print(f"  {p.name} {size(p)/1e6:.1f} MB")
print("PyQt6 top:")
for p in sorted((sp/"PyQt6").iterdir()): print(f"  {p.name} {(size(p) if p.is_dir() else p.stat().st_size)/1e6:.2f} MB")
