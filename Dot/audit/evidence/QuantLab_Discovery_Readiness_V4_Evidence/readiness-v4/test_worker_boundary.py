"""Independent synthetic OS-boundary and frozen-source tests. No project data read."""
import json, os, tempfile, pathlib, stat, shutil, sys, unittest
import discovery_worker as w
class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='boundary-',dir=w.HERE)
        self.base=pathlib.Path(self.tmp.name).resolve()
        self.root=self.base/'queue';self.root.mkdir(mode=0o700);(self.root/'state').mkdir(mode=0o700)
        self.outside=self.base/'outside';self.outside.mkdir(mode=0o700);(self.outside/'secret.txt').write_text('SYNTHETIC_CANARY_ONLY')
        (self.root/'fake.py').write_text('print("fixture")')
        self.manifest={'format':1,'files':{'fake.py':{'bytes':(self.root/'fake.py').stat().st_size,'sha256':w.sha(self.root/'fake.py')}},'mutable_state_names':['events.jsonl']}
    def tearDown(self):self.tmp.cleanup()
    def test_valid_frozen_inventory(self):w.check_frozen(self.root,self.manifest)
    def test_changed_code(self):
        (self.root/'fake.py').write_text('x');self.assertRaises(w.BoundaryError,w.check_frozen,self.root,self.manifest)
    def test_extra_source(self):
        (self.root/'extra.txt').write_text('x');self.assertRaises(w.BoundaryError,w.check_frozen,self.root,self.manifest)
    def test_state_link(self):
        (self.root/'state'/'events.jsonl').symlink_to(self.outside/'secret.txt');self.assertRaises(w.BoundaryError,w.check_frozen,self.root,self.manifest)
    def test_source_link(self):
        (self.root/'fake.py').unlink();(self.root/'fake.py').symlink_to(self.outside/'secret.txt');self.assertRaises(w.BoundaryError,w.check_frozen,self.root,self.manifest)
    def test_hardlink(self):
        os.link(self.outside/'secret.txt',self.root/'state'/'events.jsonl');self.assertRaises(w.BoundaryError,w.check_frozen,self.root,self.manifest)
    def test_directory_link(self):
        (self.root/'nested').symlink_to(self.outside,target_is_directory=True);self.assertRaises(w.BoundaryError,w.check_frozen,self.root,self.manifest)
    def test_unexpected_state(self):
        (self.root/'state'/'extra').write_text('x');self.assertRaises(w.BoundaryError,w.check_frozen,self.root,self.manifest)
    def test_fifo(self):
        os.mkfifo(self.root/'state'/'events.jsonl');self.assertRaises(w.BoundaryError,w.check_frozen,self.root,self.manifest)
    def test_group_writable(self):
        (self.root/'fake.py').chmod(0o666);self.assertRaises(w.BoundaryError,w.check_frozen,self.root,self.manifest)
    def test_root_permissions(self):
        self.root.chmod(0o755);self.assertRaises(w.BoundaryError,w.check_frozen,self.root,self.manifest)
    def test_worker_os_isolation(self):
        code=(w.HERE/'os-fixture'/'probe.py').read_text().replace("here/'queue-state'","here/'state'")
        code=code.replace("try_denied('outside_write'", "try_denied('volume_alias_read',lambda: pathlib.Path('/System/Volumes/Data'+str(outside/'secret.txt')).read_bytes())\ntry_denied('symlink_read',lambda: (here/'state'/'alias').read_bytes())\ntry_denied('outside_write'")
        (self.root/'probe.py').write_text(code)
        (self.root/'state'/'alias').symlink_to(self.outside/'secret.txt')
        # The launcher normally refuses any pre-planted link; this low-level probe independently checks OS traversal.
        os.environ['FAKE_BROKER_SECRET']='SYNTHETIC_DO_NOT_INHERIT'
        try: result=w.run_isolated(self.root,'probe.py',[str(self.outside)])
        finally: os.environ.pop('FAKE_BROKER_SECRET',None)
        self.assertEqual(result.returncode,0,result.stdout.decode()+' / '+result.stderr.decode())
        report=json.loads(result.stdout.decode().splitlines()[-1]);self.assertTrue(all(report.values()),report)
        self.assertEqual((self.outside/'secret.txt').read_text(),'SYNTHETIC_CANARY_ONLY')
        self.assertFalse((self.outside/'new.txt').exists());self.assertFalse((self.root/'new.txt').exists())
        print('actual_OS_probe='+json.dumps(report,sort_keys=True))
    def test_script_traversal(self):self.assertRaises(w.BoundaryError,w.run_isolated,self.root,'../outside/secret.txt',[])
    def test_external_head_transition(self):
        a={'format':1,'head':'0'*64,'event_count':0}
        v={'valid':True,'queue_head_sha256':'0'*64,'event_count':0}
        w.verify_head(a,v)
        receipt={'previous_queue_head_sha256':'0'*64,'queue_head_sha256':'1'*64,'event_count':1}
        b={'valid':True,'queue_head_sha256':'1'*64,'event_count':1}
        self.assertEqual(w.next_pin(a,receipt,b),{'format':1,'head':'1'*64,'event_count':1})
        self.assertRaises(w.BoundaryError,w.verify_head,a,b)
        self.assertRaises(w.BoundaryError,w.next_pin,a,dict(receipt,event_count=2),b)
        self.assertRaises(w.BoundaryError,w.next_pin,a,dict(receipt,previous_queue_head_sha256='2'*64),b)
        self.assertRaises(w.BoundaryError,w.next_pin,a,receipt,v)
    def test_unsafe_commands(self):
        import subprocess
        for cmd in ['run','register','fetch','sync','trade','execute','scout','import','shell','../../working-copy']:
            r=subprocess.run([w.PYTHON,'-B',str(w.HERE/'discovery_worker.py'),cmd],capture_output=True,input=b'not read',timeout=5)
            self.assertEqual(r.returncode,2);self.assertIn(b'not in queue-only allowlist',r.stdout)
if __name__=='__main__':unittest.main(verbosity=2)
