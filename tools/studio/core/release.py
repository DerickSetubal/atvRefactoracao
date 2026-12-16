"""Allowlist exporter for the audited Linux layout. No master assets."""
import argparse, json, os, shutil, sys, tempfile
from pathlib import Path
try:
    from .atlas_inspector import inspect,sha
except ImportError:
    from atlas_inspector import inspect,sha

def export(project,output):
    root=Path(project).resolve(); output_path=Path(output).expanduser().absolute()
    if output_path.is_symlink():raise ValueError('Saída de release não pode ser symlink')
    out=output_path.resolve()
    if out==root or out in root.parents: raise ValueError('Pasta de release deve ser distinta do projeto')
    inspect(root/'assets/avis/manifest.json',True)
    allow=['host_renderer/target/release/host_renderer','build/libsimcore.so','assets/avis/atlas.png','assets/avis/normal.png','assets/avis/manifest.json']
    for rel in allow:
        p=root/rel
        if not p.is_file() or p.resolve()!=p or root not in p.resolve().parents: raise ValueError('Artefato ausente/symlink: '+rel)
    out.parent.mkdir(parents=True,exist_ok=True); stage=Path(tempfile.mkdtemp(dir=out.parent,prefix='.release-'))
    try:
        for rel in allow:
            src=root/rel; dst=stage/(Path(rel).name if rel.startswith('host_renderer/') else rel);dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
        launch=stage/'Jogar.sh'; launch.write_text('#!/usr/bin/env bash\nset -euo pipefail\ncd "$(dirname "$(readlink -f "$0")")"\nexport PRIMA_CAUSA=1\nexport LD_LIBRARY_PATH="$PWD/build${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"\nexec ./host_renderer "$@"\n');launch.chmod(0o755)
        (stage/'LEIA.txt').write_text('Linux x64. Requer drivers Vulkan e bibliotecas de sistema compatíveis. Sem IDE/servidor. Atribuição declarada: Eurasian Robin, Nestaeric, Sketchfab, CC BY 4.0; confira licença e origem antes de distribuir. https://sketchfab.com/3d-models/eurasian-robin-free-download-1fe1c2ba2c854eaca7703cce3c296b57\nhttps://creativecommons.org/licenses/by/4.0/\nBake adaptado do modelo original.\n')
        (stage/'SHA256.json').write_text(json.dumps({p.relative_to(stage).as_posix():sha(p) for p in sorted(stage.rglob('*')) if p.is_file()},indent=2))
        if out.exists():
            if not out.is_dir() or out.is_symlink():raise FileExistsError(out)
            entries=list(out.rglob('*'))
            if any(p.is_symlink() for p in entries):raise ValueError('Saída existente contém symlink')
            staged={p.relative_to(stage).as_posix():sha(p) for p in stage.rglob('*') if p.is_file()}
            existing={p.relative_to(out).as_posix():sha(p) for p in entries if p.is_file()}
            if staged==existing:
                print('RELEASE_UNCHANGED',out,flush=True);return
            raise FileExistsError(out)
        stage.rename(out);print('RELEASE_OK',out,flush=True)
    finally:
        if stage.exists():shutil.rmtree(stage)

def guard_release(path):
    p=Path(path)
    if not p.is_dir():raise ValueError('Comando não gerou a pasta de release')
    for x in p.rglob('*'):
        if x.is_symlink() or x.suffix.lower() in {'.blend','.glb','.gltf','.fbx','.obj','.psd','.kra','.blend1'}: raise ValueError('Artefato proibido no release: '+str(x))
    if not any(x.is_file() for x in p.rglob('*')):raise ValueError('Release vazio')
if __name__=='__main__':
    import signal
    def _stop(_sig,_frame):raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,_stop)
    ap=argparse.ArgumentParser();ap.add_argument('--project',required=True);ap.add_argument('--output',required=True);a=ap.parse_args()
    try:export(a.project,a.output);guard_release(a.output)
    except Exception as e:print('ERROR:',e,file=sys.stderr);sys.exit(1)
