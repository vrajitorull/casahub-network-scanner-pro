"""Start the bundled application, with early diagnostics even before Qt loads."""
from __future__ import annotations
import os, sys, traceback, faulthandler
from pathlib import Path
from datetime import datetime

def configure_runtime(root):
    root=Path(root).resolve()
    if os.name=='nt':
        # The installer also runs Qt from a temporary directory. Never reuse
        # its plugin paths when starting the installed copy.
        for key in ('QT_PLUGIN_PATH','QT_QPA_PLATFORM_PLUGIN_PATH','QT_QPA_PLATFORM','QML2_IMPORT_PATH','QML_IMPORT_PATH','PYTHONHOME','PYTHONPATH'):
            os.environ.pop(key,None)
        os.environ['QT_PLUGIN_PATH']=str(root/'PySide6'/'plugins')
        os.environ['QT_QPA_PLATFORM_PLUGIN_PATH']=str(root/'PySide6'/'plugins'/'platforms')
        os.environ['QT_QPA_PLATFORM']='windows'
        os.environ['PATH']=os.pathsep.join([str(root),str(root/'PySide6'),str(root/'shiboken6'),os.environ.get('PATH','')])
        return [os.add_dll_directory(str(p)) for p in (root,root/'PySide6',root/'shiboken6') if p.is_dir()]
    return []

def run():
    root=Path(__file__).resolve().parent
    print(f'{datetime.now().isoformat()} | CasaHub 1.0.0 | runtime={sys.executable} | cwd={Path.cwd()}',flush=True)
    handles=configure_runtime(root)
    faulthandler.enable()
    try:
        from PySide6.QtCore import qInstallMessageHandler
        def qt_log(kind,context,message):
            print(f'Qt {kind}: {message}',file=sys.stderr,flush=True)
        qInstallMessageHandler(qt_log)
        from main import main
        print('Qt loaded; opening window',flush=True)
        return main()
    except Exception:
        traceback.print_exc()
        return 2
if __name__=='__main__':sys.exit(run())
