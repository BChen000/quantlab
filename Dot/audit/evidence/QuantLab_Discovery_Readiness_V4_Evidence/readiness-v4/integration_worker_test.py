"""Independent signed end-to-end test using a temporary fake operator key and synthetic source metadata.
Never reads or signs with the production key; never runs/prescreens production queue.
"""
from __future__ import annotations
import datetime as dt, hashlib, json, os, pathlib, shutil, subprocess, tempfile, unittest
import discovery_worker as w
REGISTRY_ROOT=w.ROOT
HERE=w.HERE

def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('ascii')
def h(x):return hashlib.sha256(x).hexdigest()
def iso(t):return t.strftime('%Y-%m-%dT%H:%M:%SZ')
def stamp(delta=0):return iso(dt.datetime.now(dt.timezone.utc)+dt.timedelta(seconds=delta))
class SyntheticEndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='signed-fixture-',dir=HERE);self.base=pathlib.Path(self.tmp.name).resolve(); self.root=self.base/'discovery-v4';self.root.mkdir(mode=0o700); self.admin=self.base/'readiness-v4';self.admin.mkdir(mode=0o700)
        for name in ['queue.py','policy.json','registry.json','hypothesis_batch.schema.json','tests/test_queue.py']:
            dst=self.root/name;dst.parent.mkdir(parents=True,exist_ok=True,mode=0o700);shutil.copyfile(REGISTRY_ROOT/name,dst);dst.chmod(0o600)
        state=self.root/'state';state.mkdir(mode=0o700)
        for name in ['.queue.lock','queue-events.jsonl']:(state/name).touch(mode=0o600)
        # This deliberately generated fixture key lives outside the worker. No production signature occurs.
        self.key=self.base/'TEST-ONLY.pem';subprocess.run(['/usr/bin/openssl','genrsa','-out',str(self.key),'2048'],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);self.key.chmod(0o600)
        info=subprocess.check_output(['/usr/bin/openssl','rsa','-in',str(self.key),'-modulus','-noout'],stderr=subprocess.DEVNULL,text=True).strip(); modulus=info.split('=',1)[1].lower().lstrip('0')
        p=json.loads((self.root/'policy.json').read_bytes());p['owner_trust_anchor']={'algorithm':'RSASSA-PKCS1-v1_5-SHA256','n_hex':modulus,'e':65537};p['release_seal_sha256']=h(b'FAKE_TEST_RELEASE');p['deployment_id']=h(b'FAKE_TEST_DEPLOYMENT');(self.root/'policy.json').write_bytes(canon(p)+b'\n')
        shutil.copyfile(HERE/'discovery_worker.py',self.admin/'discovery_worker.py')
        mf={'format':1,'files':{f.relative_to(self.root).as_posix():{'bytes':f.stat().st_size,'sha256':h(f.read_bytes())} for f in self.root.rglob('*') if f.is_file() and f.relative_to(self.root).parts[0]!='state'},'mutable_state_names':['.queue.lock','queue-events.jsonl']}
        (self.admin/'worker-freeze.json').write_bytes(canon(mf));(self.admin/'worker-head.json').write_bytes(canon({'format':1,'head':'0'*64,'event_count':0}));self.before=self.call('verify')
        self.auth={'kind':'activation','authorization_id':'AUTH-'+'1'*32,'nonce':'2'*64,'owner_authorized_at':stamp(-10),'not_before':stamp(-5),'expires_at':stamp(3600),'owner_intent':'owner_explicitly_authorized_metadata_only_discovery','queue_id':self.before['queue_id'],'deployment_id':self.before['deployment_id'],'release_seal_sha256':self.before['release_seal_sha256']}
        for k in ('policy_sha256','scope_sha256','registry_sha256','schema_sha256','source_sha256','test_sha256'):self.auth[k]=self.before[k]
    def tearDown(self):self.tmp.cleanup()
    def call(self,command,raw=b'',rc=0):
        r=subprocess.run([w.PYTHON,'-I','-S','-B',str(self.admin/'discovery_worker.py'),command],input=raw,capture_output=True,timeout=20,env={'PATH':'/usr/bin:/bin','HOME':str(self.base),'LANG':'C'})
        self.assertEqual(r.returncode,rc,(command,r.stdout.decode(errors='replace'),r.stderr.decode(errors='replace')))
        return json.loads(r.stdout)
    def signed(self,record):
        domains={'activation':b'QuantLab.discovery.activation.v1\0','source_review':b'QuantLab.discovery.source-review.v1\0','candidate_admission':b'QuantLab.discovery.candidate-admission.v1\0'}
        sig=subprocess.check_output(['/usr/bin/openssl','dgst','-sha256','-sign',str(self.key)],input=domains[record['kind']]+canon(record));return canon({'record':record,'signature_hex':sig.hex()})
    def screen(self,i,family,kind,scope):
        # Opaque fictional source identifier, no URL is opened or fetched.
        return {'kind':'source_review','authorization_id':self.auth['authorization_id'],'activation_nonce':self.auth['nonce'],'policy_sha256':self.auth['policy_sha256'],'review_id':'RV-'+str(i)*32,'candidate_id':f'DOT-DV4-{i:06d}','reviewed_at':stamp(),'expires_at':stamp(1800),'source':{'kind':'youtube','canonical_url':f'https://www.youtube.com/watch?v=TESTV4{i:05d}','published_at':'2000-01-01','metadata_basis':'publisher_catalogue','redirect_status':'canonical_metadata_no_redirect'},'scope':scope,'family':family,'rule_kind':kind,'evidence':{'metadata_prescreened':True,'all_dependencies_reviewed':True,'mixed_content_excluded':True,'protected_outcomes_accessed':False,'unknown_scope':False,'source_body_opened':False,'redirects_followed':False}}
    def admission(self,screen,receipt,rule):
        return {'kind':'candidate_admission','authorization_id':self.auth['authorization_id'],'activation_nonce':self.auth['nonce'],'policy_sha256':self.auth['policy_sha256'],'candidate_id':screen['candidate_id'],'screen_token':receipt['screen_token'],'reviewed_at':stamp(),'scope':screen['scope'],'family':screen['family'],'rule':rule,'evidence':{'source_review_completed':True,'only_rule_metadata_transcribed':True,'all_dependencies_reviewed':True,'mixed_content_excluded':True,'protected_outcomes_accessed':False,'performance_inspected':False,'market_data_accessed':False,'external_code_executed':False,'parameters_stated_by_source':True}}
    def test_full_signed_fixture_flow(self):
        self.assertEqual(self.before['authorization'],'paused')
        self.assertEqual(self.before['event_count'],0)
        self.call('prescreen',b'UNREAD_FAKE',2)
        self.call('activate',canon({'record':self.auth,'signature_hex':'0'*512}),2)
        self.assertEqual(self.call('verify')['event_count'],0)
        active=self.call('activate',self.signed(self.auth));self.assertEqual(active['authorization'],'active');self.assertEqual(active['event_count'],1)
        scope={'market':'spot_fx','symbol':'EURUSD','venue':'oanda','bar_frequency':'daily','inputs':['native_spot_close','utc_calendar'],'benchmark':{'kind':'same_instrument_hold','symbol':'EURUSD','venue':'oanda'},'additional_markets':[],'proxy_inputs':[],'external_dependencies':[],'mixed_scope':False,'unknown_scope':False}
        p=self.screen(1,'seasonality','utc_weekday',scope);sr=self.call('prescreen',self.signed(p));self.assertEqual(sr['event_count'],2)
        a=self.admission(p,sr,{'kind':'utc_weekday','weekday':2});ad=self.call('admit',self.signed(a));self.assertEqual(ad['event_count'],3)
        # A second truly disjoint typed mechanism passes against the *actual* frozen registry.
        crypto={'market':'spot_crypto','symbol':'ETHUSD','venue':'kraken','bar_frequency':'daily','inputs':['native_spot_close','native_spot_volume'],'benchmark':{'kind':'same_instrument_hold','symbol':'ETHUSD','venue':'kraken'},'additional_markets':[],'proxy_inputs':[],'external_dependencies':[],'mixed_scope':False,'unknown_scope':False}
        p2=self.screen(2,'other','native_volume_availability',crypto);sr2=self.call('prescreen',self.signed(p2));self.assertEqual(sr2['event_count'],4)
        a2=self.admission(p2,sr2,{'kind':'native_volume_availability','lookback_bars':20,'minimum_ratio_bps':8000});ad2=self.call('admit',self.signed(a2));self.assertEqual(ad2['event_count'],5)
        # Run projected candidates through actual frozen schema. No live import.
        project=self.call('project');self.assertEqual(project['total_collected'],40);self.assertEqual(len(project['hypotheses']),2)
        import jsonschema
        jsonschema.validate(project,json.loads((self.root/'hypothesis_batch.schema.json').read_text()))
        # Signed overlapping/proxy-containing record is quarantined, never retained raw.
        b=self.screen(3,'seasonality','utc_weekday',{**scope,'proxy_inputs':['SPY']});r=self.call('prescreen',self.signed(b),2);self.assertEqual(r['status'],'quarantined');self.assertEqual(r['event_count'],6)
        # Already-consumed token cannot create a second idea.
        replay=self.call('admit',self.signed(a),2);self.assertEqual(replay['status'],'quarantined');self.assertEqual(replay['event_count'],7)
        paused=self.call('pause');self.assertEqual(paused['authorization'],'paused');self.assertEqual(paused['event_count'],8)
        self.call('activate',self.signed(self.auth),2)
        frozen=self.call('verify');self.assertEqual(frozen['event_count'],8);self.assertEqual(frozen['admitted_count'],2);self.assertEqual(frozen['quarantine_count'],2)
        log=(self.root/'state'/'queue-events.jsonl'); lines=log.read_bytes().splitlines(keepends=True);self.assertEqual(len(lines),8);self.assertNotIn(b'SPY',b''.join(lines));self.assertNotIn(b'UNREAD_FAKE',b''.join(lines))
        pin=json.loads((self.admin/'worker-head.json').read_text());self.assertEqual(pin['head'],frozen['queue_head_sha256']);self.assertEqual(pin['event_count'],8)
        # Truncating a valid suffix leaves an internally valid chain but fails external anchor.
        log.write_bytes(b''.join(lines[:-1]));self.call('verify',rc=2)
        log.write_bytes(b''.join(lines));self.assertEqual(self.call('verify')['event_count'],8)
        print('SYNTHETIC CLI flow: separate signature, activation, two pre-screens, two admissions, projection, two hash-only quarantines, pause; rollback detected; actual queue untouched')
if __name__=='__main__':unittest.main(verbosity=2)
