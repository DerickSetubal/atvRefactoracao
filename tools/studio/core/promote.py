"""Explicit, offline promotion only. No motor source or schema changes."""
import argparse,os,shutil,sys,tempfile,uuid
from datetime import datetime
from pathlib import Path
try:from .atlas_inspector import inspect
except ImportError:from atlas_inspector import inspect

def promote(project,manifest):
    root=Path(project).resolve();source=Path(manifest).resolve();target=root/'assets/avis'
    if not target.is_dir() or target.resolve()!=target or target==source.parent:raise ValueError('Destino AVIS ausente, symlink ou igual à origem')
    inspect(source,True);inspect(target/'manifest.json',True)
    if all((source.parent/name).read_bytes()==(target/name).read_bytes() for name in ('atlas.png','normal.png','manifest.json')):
        print('PROMOTE_UNCHANGED',target,flush=True);return None
    backup_dir=root/'.studio/atlas-backups';backup_dir.mkdir(parents=True,exist_ok=True)
    if backup_dir.resolve()!=backup_dir:raise ValueError("Diretório de backup não pode ser symlink")
    backup=backup_dir/('avis_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:8]);stage=Path(tempfile.mkdtemp(dir=target.parent,prefix='.avis-candidate-'))
    try:
        shutil.copytree(target,stage,dirs_exist_ok=True,symlinks=True)
        for f in ('atlas.png','normal.png','manifest.json'):
            dst=stage/f
            if dst.is_symlink():raise ValueError('Destino symlink: '+f)
            shutil.copy2(source.parent/f,dst)
        inspect(stage/'manifest.json',True)
        try:
            target.rename(backup);stage.rename(target)
        except BaseException:
            if not target.exists() and backup.exists():backup.rename(target)
            raise
        print('PROMOTE_OK',target,'BACKUP',backup,flush=True);return backup
    finally:
        if stage.exists():shutil.rmtree(stage)
if __name__=='__main__':
    import signal
    def _stop(_sig,_frame):raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,_stop)
    ap=argparse.ArgumentParser();ap.add_argument('--project',required=True);ap.add_argument('--manifest',required=True);ap.add_argument('--confirm',action='store_true');a=ap.parse_args()
    if not a.confirm:ap.error('Requer --confirm após encerrar o jogo e aprovar visualmente')
    try:promote(a.project,a.manifest)
    except Exception as e:print('ERROR:',e,file=sys.stderr);sys.exit(1)
