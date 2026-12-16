"""One-shot localhost baker bridge. Writes a validated candidate, never live assets."""
import argparse, json, os, secrets, shutil, sys, tempfile, threading, webbrowser, signal
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'core'))
from atlas_inspector import inspect,sha

def atomic_write(path,data):
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix='.'+path.name+'-')
    try:
        with os.fdopen(fd,'wb') as stream:
            stream.write(data);stream.flush();os.fsync(stream.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)

def main():
    p=argparse.ArgumentParser();p.add_argument('--glb',required=True);p.add_argument('--output',required=True);p.add_argument('--vendor',required=True);p.add_argument('--cell',type=int,default=512);p.add_argument('--cols',type=int,default=6);p.add_argument('--rows',type=int,default=6);p.add_argument('--frames',type=int,default=32);p.add_argument('--clip',default='Bird|air_fly_A0');p.add_argument('--allow-cdn',action='store_true');p.add_argument('--no-browser',action='store_true');a=p.parse_args()
    glb=Path(a.glb).resolve();output_path=Path(a.output).expanduser().absolute();vendor=Path(a.vendor).resolve();here=Path(__file__).resolve().parent
    if output_path.is_symlink():raise ValueError('Saída do bake não pode ser symlink')
    out=output_path.resolve()
    if not glb.is_file() or glb.suffix.lower()!='.glb':raise ValueError('GLB ausente ou inválido')
    if not (1<=a.frames<=a.cols*a.rows<=256 and 64<=a.cell<=1024 and max(a.cols,a.rows)*a.cell<=8192 and a.cols*a.rows*a.cell*a.cell<=64_000_000):raise ValueError('Grade fora dos limites')
    local=(vendor/'build/three.module.js').is_file() and (vendor/'examples/jsm/loaders/GLTFLoader.js').is_file()
    if not local and not a.allow_cdn:raise ValueError('Three.js r170 ausente. Instale vendor conforme README ou configure --allow-cdn explicitamente.')
    out.parent.mkdir(parents=True,exist_ok=True);stage=Path(tempfile.mkdtemp(dir=out.parent,prefix='.cook-'));token=secrets.token_urlsafe(24);prefix='/'+token+'/';result={'done':False,'code':1}
    cfg={'source':glb.name,'frames':a.frames,'cols':a.cols,'rows':a.rows,'cell':a.cell,'clip':a.clip,'source_sha256':sha(glb)}
    mapping={'three':'./vendor/build/three.module.js','three/addons/':'./vendor/examples/jsm/'} if local else {'three':'https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js','three/addons/':'https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/'}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,fmt,*args):print('WEB',fmt%args,flush=True)
        def send(self,data,kind='application/json',status=200):
            if isinstance(data,dict):data=json.dumps(data).encode()
            self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(data)
        def route(self):
            path=unquote(urlsplit(self.path).path)
            return path[len(prefix):] if path.startswith(prefix) else None
        def do_GET(self):
            route=self.route()
            if route=='':
                html=(here/'index.html').read_text().replace('__IMPORTMAP__',json.dumps({'imports':mapping}));return self.send(html.encode(),'text/html; charset=utf-8')
            if route=='config':return self.send(cfg)
            if route=='model.glb':return self.send(glb.read_bytes(),'model/gltf-binary')
            if route in ('baker.mjs','repair.mjs'):return self.send((here/route).read_bytes(),'text/javascript')
            if route and route.startswith('vendor/') and local:
                f=(vendor/route.removeprefix('vendor/')).resolve()
                if vendor in f.parents and f.is_file() and f.suffix in ('.js','.mjs'):return self.send(f.read_bytes(),'text/javascript')
            return self.send({'error':'not found'},status=404)
        def do_POST(self):
            route=self.route()
            if route not in ('atlas.png','normal.png','manifest.json','report.json','commit','cancel'):return self.send({'error':'not found'},status=404)
            if self.headers.get('Origin') not in (None,f'http://127.0.0.1:{self.server.server_port}'):return self.send({'error':'origin'},status=403)
            try:
                n=int(self.headers.get('Content-Length','0'))
                if not 0<=n<=128*1024*1024:raise ValueError('Tamanho inválido')
                data=self.rfile.read(n)
                if len(data)!=n:raise ValueError('Upload incompleto')
                if route=='cancel':result.update(done=True,code=2);return self.send({'ok':True})
                if route=='commit':
                    info=inspect(stage/'manifest.json',False)
                    if info['frames']!=a.frames or info['size']!=[a.cols*a.cell,a.rows*a.cell] or info['records']['albedo']['clip']!=a.clip:raise ValueError('Manifesto não corresponde ao job')
                    if not (stage/'report.json').is_file():raise ValueError('Relatório ausente')
                    if out.exists():
                        names=('atlas.png','normal.png','manifest.json','report.json')
                        if out.is_dir() and not out.is_symlink() and all((stage/name).is_file() and (out/name).is_file() and (stage/name).read_bytes()==(out/name).read_bytes() for name in names) and sorted(p.name for p in out.iterdir())==sorted(names):
                            result.update(done=True,code=0);print('BAKE_UNCHANGED',out,flush=True);return self.send({'ok':True,'output':str(out)})
                        raise FileExistsError(out)
                    stage.rename(out);result.update(done=True,code=0);print('BAKE_OK',out,flush=True);return self.send({'ok':True,'output':str(out)})
                atomic_write(stage/route,data);print('STAGED',route,n,flush=True);return self.send({'ok':True})
            except Exception as e:print('ERROR',e,flush=True);return self.send({'error':str(e)},status=400)
    def stop(_signum,_frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM,stop)
    try:
        with HTTPServer(('127.0.0.1',0),Handler) as server:
            server.timeout=.5;url=f'http://127.0.0.1:{server.server_port}{prefix}';print('CHRONOS_URL',url,flush=True)
            if not a.no_browser:threading.Thread(target=lambda:webbrowser.open(url),daemon=True).start()
            while not result['done']:server.handle_request()
        return result['code']
    finally:
        if stage.exists():shutil.rmtree(stage)
if __name__=='__main__':
    try:sys.exit(main())
    except KeyboardInterrupt:print('CANCELLED',flush=True);sys.exit(130)
    except Exception as e:print('ERROR:',e,file=sys.stderr);sys.exit(1)
