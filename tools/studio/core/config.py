"""Configuration only: no shell expansion or implicit command execution."""
import json, os, string, sys, tempfile
from pathlib import Path
STUDIO = Path(__file__).resolve().parents[1]
DEFAULT = STUDIO / 'studio_config.json'
FIELDS = {'project','studio','python','glb','output','manifest','cell','cols','rows','frames','clip','vendor','backup_dir','release_dir'}
COMMANDS = ('play','bake','validate','backup','build','export','promote')

def load(path=DEFAULT):
    data=json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(data,dict) or not isinstance(data.get('commands'),dict): raise ValueError('Configuração sem commands.')
    for key in COMMANDS:
        cmd=data['commands'].get(key)
        if not isinstance(cmd,dict) or not isinstance(cmd.get('program'),str) or not isinstance(cmd.get('args'),list) or not all(isinstance(x,str) for x in cmd['args']): raise ValueError(f'Comando inválido: {key}')
        for value in [cmd['program'],cmd.get('cwd','{project}'),*cmd['args']]:
            if not isinstance(value,str): raise ValueError('cwd deve ser texto')
            for _,field,spec,conv in string.Formatter().parse(value):
                if field is not None and (field not in FIELDS or spec or conv): raise ValueError(f'Placeholder inválido: {field}')
    return data

def save(data,path=DEFAULT):
    path=Path(path); fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='.config-',suffix='.tmp')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f: json.dump(data,f,indent=2,ensure_ascii=False); f.write('\n')
        load(tmp); os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def context(project,config,**extra):
    p=Path(project).resolve(); values={k:'' for k in FIELDS}
    values.update(project=str(p),studio=str(STUDIO),python=sys.executable,cell='512',cols='6',rows='6',frames='32',clip='Bird|air_fly_A0')
    values['vendor']=str(Path(config.get('three_vendor','{studio}/vendor/node_modules/three').format_map(values)).expanduser().resolve())
    values['backup_dir']=str(Path(config.get('backup_dir','{project}/backups').format_map(values)).expanduser().resolve())
    values.update({k:str(v) for k,v in extra.items()}); return values

def command(config,key,values):
    c=config['commands'][key]; expand=lambda s:s.format_map(values)
    program=expand(c['program']); args=[expand(a) for a in c['args']]; cwd=Path(expand(c.get('cwd','{project}'))).resolve()
    if not program or not cwd.is_dir(): raise ValueError(f'Comando {key} desabilitado ou diretório inválido: {cwd}')
    return program,args,str(cwd)
