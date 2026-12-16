import json, os, shutil, subprocess, sys, tempfile, unittest, zipfile, hashlib, urllib.request, urllib.error
from pathlib import Path
from PIL import Image
from core.config import load,context,command,save
from core.atlas_inspector import inspect
from core.backup import snapshot
from core.promote import promote
from core.release import export,guard_release
STUDIO=Path(__file__).resolve().parents[1]
REAL=os.environ.get('STUDIO_TEST_PROJECT')
def atlas(folder,strict=False):
    folder.mkdir(parents=True,exist_ok=True);s=512 if strict else 64;c=r=6 if strict else 2;f=32 if strict else 3
    for mode,name in [('albedo','atlas.png'),('normal','normal.png')]:
        im=Image.new('RGBA',(s*c,s*r));color=(150,90,50,255) if mode=='albedo' else (128,128,255,255)
        for i in range(f):x=i%c*s;y=i//c*s;im.paste(color,(x+2,y+2,x+s-2,y+s-2))
        im.save(folder/name)
    data=[{'source':'robin.glb','clip':'Bird|air_fly_A0','frames':f,'cols':c,'rows':r,'cell':s,'atlas_width':s*c,'atlas_height':s*r,'duration':1,'version':2,'mode':m,'color_space':'srgb' if m=='albedo' else 'linear','normal_space':None if m=='albedo' else 'view_xyz'} for m in ('albedo','normal')];(folder/'manifest.json').write_text(json.dumps(data));return folder/'manifest.json'
class Core(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def test_config_paths_and_unknown(self):
        d=load();v=context(self.root,d,glb=self.root/'a b.glb',output=self.root/'out',manifest=self.root/'out/manifest.json');p,a,cwd=command(d,'bake',v);self.assertIn(str(self.root/'a b.glb'),a);self.assertEqual(cwd,str(self.root));d['commands']['play']['args']=['{bad}'];with_error=self.root/'bad.json';with_error.write_text(json.dumps(d));self.assertRaises(ValueError,load,with_error)
    def test_atlas_pair(self):
        m=atlas(self.root/'atlas');self.assertEqual(inspect(m)['frames'],3);self.assertRaises(ValueError,inspect,m,True)
    def test_mismatched_alpha(self):
        m=atlas(self.root/'atlas');p=m.parent/'normal.png';im=Image.open(p).copy();im.putpixel((10,10),(0,0,0,0));im.save(p);self.assertRaisesRegex(ValueError,'alfa',inspect,m)
    def test_empty_frame(self):
        m=atlas(self.root/'atlas');
        for n in ('normal.png','atlas.png'):
            p=m.parent/n;im=Image.open(p).copy();im.paste((0,0,0,0),(0,0,64,64));im.save(p)
        self.assertRaisesRegex(ValueError,'vazio',inspect,m)
    def test_path_escape(self):
        m=atlas(self.root/'atlas');d=json.loads(m.read_text());d[0]['file']='../atlas.png';m.write_text(json.dumps(d));self.assertRaises(ValueError,inspect,m)
    def test_backup(self):
        p=self.root/'project';p.mkdir();(p/'src.go').write_text('hello');(p/'target').mkdir();(p/'target/x').write_text('ignored')
        try:(p/'link').symlink_to(p/'src.go')
        except (OSError,NotImplementedError):pass
        dest=p/'backups';z=snapshot(p,dest);z2=snapshot(p,dest);self.assertEqual(z,z2)
        with zipfile.ZipFile(z) as a:
            self.assertEqual(set(a.namelist()),{'project/src.go','SNAPSHOT_MANIFEST.json'});self.assertEqual(json.loads(a.read('SNAPSHOT_MANIFEST.json'))['files']['src.go']['sha256'],hashlib.sha256(b'hello').hexdigest())
    def test_promote_backup(self):
        root=self.root/'project';m=atlas(root/'assets/avis',True);candidate=atlas(self.root/'candidate',True);old=m.read_bytes();d=json.loads(candidate.read_text());d[0]['source']=d[1]['source']='new.glb';candidate.write_text(json.dumps(d));backup=promote(root,candidate);self.assertEqual((backup/'manifest.json').read_bytes(),old);self.assertEqual(m.read_bytes(),candidate.read_bytes());self.assertIsNone(promote(root,candidate));self.assertRaises(ValueError,promote,root,m)
    def test_release_allowlist(self):
        root=self.root/'project';atlas(root/'assets/avis',True);(root/'host_renderer/target/release').mkdir(parents=True);(root/'host_renderer/target/release/host_renderer').write_bytes(b'mock binary');(root/'build').mkdir();(root/'build/libsimcore.so').write_bytes(b'mock lib');(root/'secret.glb').write_bytes(b'not included');out=self.root/'release';export(root,out);guard_release(out);self.assertFalse((out/'secret.glb').exists());self.assertTrue((out/'Jogar.sh').is_file());export(root,out);(out/'bad.blend').write_text('bad');self.assertRaises(ValueError,guard_release,out)
    def test_baker_http_staging(self):
        src=self.root/'bird.glb';src.write_bytes(b'mock input only');m=atlas(self.root/'fixture');out=self.root/'candidate'
        def run():
            proc=subprocess.Popen([sys.executable,str(STUDIO/'baker/server.py'),'--glb',str(src),'--output',str(out),'--vendor',str(self.root/'none'),'--allow-cdn','--no-browser','--cell','64','--cols','2','--rows','2','--frames','3'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
            try:
                line=proc.stdout.readline();self.assertTrue(line.startswith('CHRONOS_URL '),line);url=line.split()[1];self.assertEqual(urllib.request.urlopen(url+'config',timeout=3).status,200)
                def post(n,b):return urllib.request.urlopen(urllib.request.Request(url+n,data=b,method='POST'),timeout=10).read()
                for n in ('atlas.png','normal.png','manifest.json'):post(n,(m.parent/n).read_bytes())
                post('report.json',b'{}');post('commit',b'');self.assertEqual(proc.wait(timeout=10),0)
            finally:
                if proc.poll() is None:proc.terminate();proc.wait(timeout=5)
                proc.stdout.close()
        run();self.assertEqual(inspect(out/'manifest.json')['frames'],3)
        run();self.assertEqual(inspect(out/'manifest.json')['frames'],3)
    @unittest.skipUnless(REAL,'STUDIO_TEST_PROJECT não configurado')
    def test_original_asset(self):self.assertEqual(inspect(Path(REAL)/'assets/avis/manifest.json',True)['size'],[3072,3072])
if __name__=='__main__':unittest.main()
