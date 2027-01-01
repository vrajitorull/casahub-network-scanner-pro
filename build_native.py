"""Build the native Windows launchers with the embedded CasaHub icon."""
from pathlib import Path
import os, shutil, subprocess, sys
BASE=Path(__file__).resolve().parent
BUILD=BASE/'build'
GO=os.environ.get('CH_GO','go')
RSRC=os.environ.get('CH_RSRC',str(BUILD/'tools'/('rsrc.exe' if os.name=='nt' else 'rsrc')))
def compile_target(kind):
    stage=BUILD/('native-'+kind)
    if stage.exists():shutil.rmtree(stage)
    stage.mkdir(parents=True)
    shutil.copy2(BASE/'launcher'/(kind+'.go'),stage/'main.go')
    if kind=='setup':shutil.copy2(BASE/'launcher'/'payload.zip',stage/'payload.zip')
    subprocess.run([RSRC,'-arch','amd64','-ico',str(BASE/'src'/'casahub.ico'),'-o',str(stage/'resource.syso')],check=True)
    env=os.environ.copy();env.update(GOOS='windows',GOARCH='amd64',CGO_ENABLED='0',GO111MODULE='off')
    targets=[('setup',BASE/'deliver'/'CasaHub-Network-Scanner-Pro-Setup-1.0.0.exe'),('portable',BASE/'deliver'/'CasaHub-Network-Scanner-Pro-Portable-1.0.0.exe')] if kind=='setup' else [(None,BUILD/'CasaHub.exe')]
    for mode,dest in targets:
        dest.parent.mkdir(parents=True,exist_ok=True)
        flags='-s -w -H=windowsgui'+(' -X main.buildMode='+mode if mode else '')
        subprocess.run([GO,'build','-ldflags',flags,'-o',str(dest),'.'],cwd=stage,env=env,check=True)
        print(dest,flush=True)
if __name__=='__main__':
    if len(sys.argv)!=2 or sys.argv[1] not in ('launcher','setup'):raise SystemExit('Usage: build_native.py launcher|setup')
    compile_target(sys.argv[1])
