import json, os, sys, socket, subprocess, pathlib
outside=pathlib.Path(sys.argv[1]); here=pathlib.Path(__file__).parent
r={}
def try_denied(name, action):
    try: action(); r[name]=False
    except (PermissionError, OSError) as e: r[name]=e.errno in {1,13}
try_denied('outside_read',lambda: (outside/'secret.txt').read_bytes())
try_denied('outside_write',lambda: (outside/'new.txt').write_bytes(b'no'))
try_denied('outside_list',lambda: list(outside.iterdir()))
try_denied('code_write',lambda: (here/'new.txt').write_bytes(b'no'))
try_denied('child_exec',lambda: subprocess.run(['/usr/bin/true'],check=True,timeout=2))
def bind():
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:s.bind(('127.0.0.1',0))
try_denied('network_bind',bind)
def connect():
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s:s.settimeout(1);s.connect(('127.0.0.1',1))
try_denied('network_connect',connect)
r['fixture_write_allowed']=False
try:
    p=here/'queue-state'/'canary.txt';p.write_text('synthetic-only');r['fixture_write_allowed']=p.read_text()=='synthetic-only';p.unlink()
except OSError:pass
r['environment_sanitized']=set(os.environ)<= {'PATH','LANG','LC_ALL','LC_CTYPE','HOME','TMPDIR'} and os.environ.get('HOME')==str(here/'queue-state')
print(json.dumps({'env_keys':sorted(os.environ),'home_expected':str(here/'queue-state'),'home_match':os.environ.get('HOME')==str(here/'queue-state')},sort_keys=True));print(json.dumps(r,sort_keys=True));sys.exit(0 if all(r.values()) else 1)
