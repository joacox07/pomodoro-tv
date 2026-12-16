#!/bin/sh
set -eu
cd "$(dirname "$0")"
/usr/bin/python3 -m venv --system-site-packages venv
venv/bin/python -m pip install 'catt==0.13.3' 'av>=17'
/usr/bin/python3 -m venv venv-portable
venv-portable/bin/python -m pip install 'Flask==3.1.3' 'PyChromecast==14.1.1' 'av>=17'
mkdir -p "$HOME/.local/share/applications"
/usr/bin/python3 - <<'PY'
import os
from pathlib import Path
base=Path.cwd()
def escape(value):
    return str(value).replace('\\','\\\\').replace('"','\\"').replace('%','%%')
entry=('[Desktop Entry]\nType=Application\nVersion=1.0\nName=Timer TV\n'
       'Comment=Cuenta regresiva para Chromecast\nExec="'+escape(base/'venv/bin/python')+'" "'+escape(base/'timer_tv.py')+'"\n'
       'Icon='+str(base/'icon.svg')+'\nTerminal=false\nCategories=Utility;AudioVideo;\n')
(Path.home()/'.local/share/applications/timer-tv.desktop').write_text(entry,encoding='utf-8')
PY
printf '\nInstalación completa. Abrí Timer TV desde el menú de aplicaciones.\nGTK: venv/bin/python timer_tv.py\nVentana alternativa: venv-portable/bin/python portable_app.py\n'
