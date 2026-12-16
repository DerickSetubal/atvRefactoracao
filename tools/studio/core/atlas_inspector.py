"""Read-only validator for CHRONOS v2 and generic paired atlas manifests."""
import argparse, hashlib, json, math, sys
from pathlib import Path
from PIL import Image, ImageChops

def sha(path):
    with Path(path).open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else _hash(f)
def _hash(f):
    h=hashlib.sha256()
    for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()

def inspect(path,strict=False):
    path=Path(path).resolve(); raw=json.loads(path.read_text(encoding='utf-8'))
    if isinstance(raw,list):
        if len(raw)!=2 or any(not isinstance(x,dict) for x in raw): raise ValueError('Esperados dois registros albedo/normal')
        records={r.get('mode'):r for r in raw}
    elif isinstance(raw,dict) and isinstance(raw.get('albedo'),dict) and isinstance(raw.get('normal'),dict): records={k:raw[k] for k in ('albedo','normal')}
    else: raise ValueError('Manifesto deve conter os dois passes.')
    if set(records)!= {'albedo','normal'}: raise ValueError('Par de passes incompleto.')
    a,n=records['albedo'],records['normal']; shared=('source','clip','frames','cols','rows','cell','atlas_width','atlas_height','duration','version')
    for k in shared:
        if k not in a or k not in n or a[k]!=n[k]: raise ValueError(f'Contrato divergente: {k}')
    for k in ('frames','cols','rows','cell','atlas_width','atlas_height'):
        if type(a[k]) is not int or a[k]<=0: raise ValueError(f'Dimensão inválida: {k}')
    f,c,r,s,w,h=(a[k] for k in ('frames','cols','rows','cell','atlas_width','atlas_height'))
    if f>c*r or (w,h)!=(c*s,r*s) or w*h>64_000_000 or not isinstance(a['duration'],(int,float)) or not math.isfinite(a['duration']) or a['duration']<=0: raise ValueError('Grade/duração inválida')
    if a.get('color_space')!='srgb' or n.get('color_space')!='linear' or n.get('normal_space')!='view_xyz' or a.get('normal_space') is not None: raise ValueError('Color space/normal space incompatível')
    if strict and ((f,c,r,s,w,h)!=(32,6,6,512,3072,3072) or a['version']!=2 or a['duration']!=1): raise ValueError('AVIS exige v2, 32 frames, 6x6, 512 px, 3072x3072, ciclo 1s.')
    paths={}; imgs={}
    for key,default in [('albedo','atlas.png'),('normal','normal.png')]:
        name=records[key].get('file',default)
        if strict and name!=default: raise ValueError('Nome AVIS obrigatório: '+default)
        p=(path.parent/name).resolve()
        if p.parent!=path.parent or p.suffix.lower()!='.png': raise ValueError('PNG deve estar ao lado do manifesto')
        with Image.open(p) as im:
            if im.format!='PNG' or im.mode!='RGBA' or im.size!=(w,h): raise ValueError(f'PNG RGBA inválido: {p.name}')
            im.verify()
        with Image.open(p) as im: imgs[key]=im.copy()
        paths[key]=p
    aa=imgs['albedo'].getchannel('A'); na=imgs['normal'].getchannel('A')
    if ImageChops.difference(aa,na).getbbox() is not None: raise ValueError('Máscaras alfa divergentes entre passes')
    for i in range(c*r):
        x,y=(i%c)*s,(i//c)*s; box=aa.crop((x,y,x+s,y+s)).getbbox()
        if i<f and not box: raise ValueError(f'Frame vazio: {i+1}')
        if i>=f and box: raise ValueError(f'Célula não utilizada contém pixels: {i+1}')
        if box and (box[0]==0 or box[1]==0 or box[2]==s or box[3]==s): raise ValueError(f'Frame toca borda da célula: {i+1}')
    return {'manifest':str(path),'records':records,'paths':{k:str(v) for k,v in paths.items()},'sha256':{p.name:sha(p) for p in [path,*paths.values()]},'status':'VALIDATED','frames':f,'size':[w,h],'alpha':'identical','strict_avis':strict}

def main():
    p=argparse.ArgumentParser();p.add_argument('manifest');p.add_argument('--strict-avis',action='store_true');a=p.parse_args()
    try: print(json.dumps(inspect(a.manifest,a.strict_avis),ensure_ascii=False,indent=2));print('ATLAS_VALIDATED')
    except Exception as e: print('ERROR:',e,file=sys.stderr);return 1
    return 0
if __name__=='__main__': sys.exit(main())
