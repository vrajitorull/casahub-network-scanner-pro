from pathlib import Path
import zipfile, shutil, subprocess, sys, os
base=Path(__file__).resolve().parent
b=base/'build';p=b/'payload'
if p.exists():shutil.rmtree(p)
p.mkdir(parents=True)
with zipfile.ZipFile(b/'python.zip') as z:z.extractall(p)
for wheel in (b/'wheels').glob('*.whl'):
    with zipfile.ZipFile(wheel) as z:z.extractall(p)
# Embedded distribution searches its own directory, including bundled wheels.
(p/'python312._pth').write_text('python312.zip\n.\nimport site\n',encoding='utf-8')
for f in (base/'src').iterdir():
    if f.suffix in ('.py','.ico'):shutil.copy2(f,p/f.name)
shutil.copy2(b/'CasaHub.exe',p/'CasaHub.exe')
shutil.copy2(b/'CasaHub.exe',p/'Uninstall.exe')
assert (p/'PySide6'/'plugins'/'platforms'/'qwindows.dll').is_file()
assert (p/'PySide6'/'QtWidgets.pyd').is_file()
# Don't write bytecode into installed tree or include generated caches.
(p/'sitecustomize.py').write_text('import sys\nsys.dont_write_bytecode=True\n')
with zipfile.ZipFile(base/'launcher'/'payload.zip','w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
    for f in p.rglob('*'):
        if f.is_file():z.write(f,f.relative_to(p).as_posix())
print('Payload files:',sum(x.is_file() for x in p.rglob('*')))
