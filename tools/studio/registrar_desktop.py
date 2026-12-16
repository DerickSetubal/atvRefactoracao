"""Register a user-local desktop launcher; no system files or motor touched."""
from pathlib import Path
import os
root=Path(__file__).resolve().parent
exe=str(root/'POLIGLOTA-STUDIO')
# desktop Exec uses double quoted argument; percent is escaped separately.
def quote(s):return '"'+s.replace('\\','\\\\\\\\').replace('"','\\"').replace('`','\\`').replace('$','\\$').replace('%','%%')+'"'
apps=Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))/'applications';apps.mkdir(parents=True,exist_ok=True)
path=apps/'poliglota-studio.desktop';path.write_text('[Desktop Entry]\nType=Application\nName=POLIGLOTA Studio\nComment=CHRONOS pipeline e preview nativo\nExec='+quote(exe)+'\nIcon=applications-development\nTerminal=false\nCategories=Development;Graphics;\n',encoding='utf-8');print('DESKTOP_OK',path)
