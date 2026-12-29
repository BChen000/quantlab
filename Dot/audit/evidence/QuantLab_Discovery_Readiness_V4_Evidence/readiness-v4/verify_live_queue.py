"""Verify the real queue is empty, sealed and paused; no real activation, input or admission."""
import json,pathlib,subprocess,hashlib
import discovery_worker as w

def verify():
    def request(cmd):
        return subprocess.run([w.PYTHON,'-B',str(w.HERE/'discovery_worker.py'),cmd],capture_output=True,input=b'',timeout=15)
    def status(cmd):
        r=request(cmd);assert r.returncode==0,(cmd,r.stdout,r.stderr);return json.loads(r.stdout)
    a,b=status('status'),status('verify');assert a==b
    assert a['authorization']=='paused' and a['authorization_record_present'] is False and a['trust_anchor_provisioned'] is True
    assert a['queue_head_sha256']=='0'*64 and all(a[k]==0 for k in ('event_count','screened_count','admitted_count','quarantine_count'))
    assert a['historical_ideas_count']==39 and a['historical_dot_ids_count']==38
    assert all(a[k] is False for k in ('real_data_access','network_access','execution_access','canonical_import','scouting_performed_by_queue'))
    blocked=[]
    # Keep the pipe open, write nothing. A paused command that attempts to read stdin would hang.
    for cmd in ('prescreen','admit','project','run','scout','register','fetch','trade','import','execute','sync'):
        p=subprocess.Popen([w.PYTHON,'-B',str(w.HERE/'discovery_worker.py'),cmd],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            assert p.wait(timeout=6)==2,(cmd,'not refused'); data=json.loads(p.stdout.read());assert data['valid'] is False;blocked.append(cmd)
        finally:
            if p.poll() is None:p.kill();p.wait()
            p.stdin.close();p.stdout.close();p.stderr.close()
    assert status('verify')==a
    assert (w.ROOT/'state'/'queue-events.jsonl').stat().st_size==0
    pin=json.loads(w.HEAD.read_text());assert pin=={'format':1,'head':'0'*64,'event_count':0}
    return {'actual_paused_worker_verified':True,'status':a,'blocked_before_input':blocked,'real_queue_events_bytes':0,'actual_activation_attempted':False,'state_head_external_pin':pin,'input_or_candidate_read':False}
if __name__=='__main__':print(json.dumps(verify(),indent=2))
