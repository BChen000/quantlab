"""Trusted local orchestrator for the isolated QuantLab queue; no discovery or market network.
The queue itself is run inside macOS Seatbelt. This launcher is not an identity verifier.
A trusted operator must separately obtain explicit owner authorization before signing anything.
"""
from __future__ import annotations
import hashlib, json, os, pathlib, stat, subprocess, sys, fcntl, tempfile
from typing import Iterable
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parent/'discovery-v4'
PYTHON='/opt/anaconda3/bin/python3.14'
SANDBOX='/usr/bin/sandbox-exec'
FREEZE=HERE/'worker-freeze.json'
COMMANDS=frozenset({'status','verify','activate','prescreen','admit','project','pause'})
MAX_STDIN=65536
HEAD=HERE/'worker-head.json'
HEAD_LOCK=HERE/'worker-head.lock'
class BoundaryError(RuntimeError):pass

def sha(p:pathlib.Path)->str:
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1<<20),b''):h.update(b)
    return h.hexdigest()

def check_tree(root:pathlib.Path)->None:
    # No links, special nodes or unexpected devices; protects a source path allowlist
    # from pre-planted symlink/hardlink aliases. Same-owner malicious races are outside threat model.
    st=root.lstat()
    if not stat.S_ISDIR(st.st_mode) or root.resolve()!=root or (st.st_mode & 0o077):
        raise BoundaryError('queue root must be private, plain directory')
    for p in root.rglob('*'):
        s=p.lstat()
        if stat.S_ISDIR(s.st_mode):
            if s.st_dev!=st.st_dev or (s.st_mode&0o022):raise BoundaryError('untrusted queue directory')
        elif not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or s.st_dev!=st.st_dev or (s.st_mode&0o022):
            raise BoundaryError('non-regular, linked or writable-by-others queue object')

def check_frozen(root:pathlib.Path, manifest:dict)->None:
    check_tree(root)
    if manifest.get('format')!=1 or not isinstance(manifest.get('files'),dict):raise BoundaryError('bad freeze format')
    actual={p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file() and 'state' not in p.relative_to(root).parts[:1]}
    if actual!=set(manifest['files']):raise BoundaryError('immutable source inventory changed')
    for rel,spec in manifest['files'].items():
        p=root/rel
        if p.resolve().parent!=p.parent.resolve() or not p.is_file() or p.stat().st_size!=spec['bytes'] or sha(p)!=spec['sha256']:
            raise BoundaryError('immutable source digest changed')
    if not (root/'state').is_dir():raise BoundaryError('state directory missing')
    # State must not contain executable source, nested objects or hidden arbitrary files.
    allowed=set(manifest.get('mutable_state_names',[]))
    if not allowed:raise BoundaryError('no mutable state contract')
    if any(not p.is_file() or p.name not in allowed for p in (root/'state').iterdir()):raise BoundaryError('unexpected mutable state object')

def profile(root:pathlib.Path,state:pathlib.Path)->str:
    # Tested on this M3: minimal system runtime allowlist. No user home, browser profile,
    # original project, audit working copy, admin key or mounted volume can be read.
    if root.resolve()!=root or state.resolve()!=state or state.parent!=root:raise BoundaryError('unsafe sandbox path')
    def lit(p):return '(literal '+json.dumps(str(p))+')'
    def sub(p):return '(subpath '+json.dumps(str(p))+')'
    system=[sub('/System/Library'),sub('/usr/lib'),sub('/opt/anaconda3/lib'),lit('/opt/anaconda3'),lit('/opt/anaconda3/bin'),lit(PYTHON),sub('/private/var/db'),sub('/private/etc'),sub('/Library/Apple'),lit('/dev/null'),lit('/dev/urandom'),lit('/dev/random'),lit('/'),lit('/opt'),lit('/private'),lit('/private/var'),lit('/Library')]
    return '(version 1) (allow default) (deny network*) (deny process-fork) (deny process-exec) (allow process-exec '+lit(PYTHON)+') (deny file-read*) (allow file-read* '+' '.join(system+[sub(root)])+') (deny file-write*) (allow file-write* '+sub(state)+')'

def run_isolated(root:pathlib.Path, script:str,args:Iterable[str],input_bytes:bytes|None=None,timeout:int=30)->subprocess.CompletedProcess:
    state=root/'state'
    if pathlib.PurePath(script).name!=script:raise BoundaryError('script must be basename')
    env={'HOME':str(state),'TMPDIR':str(state),'PATH':'/usr/bin:/bin','LANG':'C'}
    argv=[SANDBOX,'-p',profile(root,state),PYTHON,'-I','-S','-B',str(root/script),*args]
    # Always explicitly close inherited stdin and scrub environment. No inherited descriptors.
    return subprocess.run(argv,cwd=root,env=env,input=input_bytes if input_bytes is not None else b'',capture_output=True,timeout=timeout,close_fds=True)

def verify_head(pin:dict,status:dict)->None:
    if (status.get('valid') is not True or status.get('queue_head_sha256')!=pin.get('head') or
        type(status.get('event_count')) is not int or status['event_count']!=pin.get('event_count')):
        raise BoundaryError('external queue-head anchor mismatch; stop for independent review')

def next_pin(pin:dict,receipt:dict,verified:dict)->dict:
    new=receipt.get('queue_head_sha256')
    if (receipt.get('previous_queue_head_sha256')!=pin['head'] or type(new) is not str or
        len(new)!=64 or any(c not in '0123456789abcdef' for c in new) or new==pin['head'] or
        type(receipt.get('event_count')) is not int or receipt['event_count']!=pin['event_count']+1):
        raise BoundaryError('invalid append transition; stop for independent review')
    candidate={'format':1,'head':new,'event_count':receipt['event_count']}
    verify_head(candidate,verified)
    return candidate

def read_status(head:str)->dict:
    out=run_isolated(ROOT,'queue.py',['verify','--expect-head',head])
    if out.returncode!=0:raise BoundaryError('queue verification refused')
    value=json.loads(out.stdout)
    if type(value) is not dict or value.get('valid') is not True:raise BoundaryError('queue verification invalid')
    return value

def pin_head(new:dict)->None:
    # External anchor is not writable by the worker. Commit only after full replay.
    fd,path=tempfile.mkstemp(prefix='.head-',dir=HERE)
    try:
        with os.fdopen(fd,'w') as f:
            json.dump(new,f,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
        os.replace(path,HEAD)
        dirfd=os.open(HERE,os.O_RDONLY);os.fsync(dirfd);os.close(dirfd)
    except BaseException:
        try:os.unlink(path)
        except FileNotFoundError:pass
        raise

def main()->int:
    if len(sys.argv)!=2 or sys.argv[1] not in COMMANDS:
        print(json.dumps({'valid':False,'error':'command not in queue-only allowlist'}));return 2
    command=sys.argv[1]
    try:
        fd=os.open(HEAD_LOCK,os.O_RDWR|os.O_CREAT|getattr(os,'O_NOFOLLOW',0),0o600)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode) or os.fstat(fd).st_nlink!=1:raise BoundaryError('invalid anchor lock')
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
            mf=json.loads(FREEZE.read_text())
            check_frozen(ROOT,mf)
            pin=json.loads(HEAD.read_text())
            if (set(pin)!={'format','head','event_count'} or pin['format']!=1 or type(pin['event_count']) is not int or pin['event_count']<0 or type(pin['head']) is not str or len(pin['head'])!=64):raise BoundaryError('invalid external anchor')
            status=read_status(pin['head']);verify_head(pin,status)
            if command in {'status','verify'}:
                print(json.dumps(status,sort_keys=True,separators=(',',':')));return 0
            # Paused guard before stdin for operations other than activation/pause.
            if command in {'prescreen','admit','project'} and status.get('authorization')!='active':
                raise BoundaryError('discovery paused; input not consumed')
            if command in {'pause','project'}:raw=b''
            else:raw=sys.stdin.buffer.read(MAX_STDIN+1)
            out=run_isolated(ROOT,'queue.py',[command,'--expect-head',pin['head']],raw)
            if out.returncode<0:raise BoundaryError('isolated worker exited by signal; no automatic anchor repair')
            v=json.loads(out.stdout)
            if type(v) is not dict:raise BoundaryError('worker response malformed')
            # Successful or quarantined appends carry authenticated chain-transition receipt;
            # an ordinary status response or refused request leaves head unchanged.
            if 'previous_queue_head_sha256' in v:
                after=read_status(v.get('queue_head_sha256',''))
                new=next_pin(pin,v,after);pin_head(new)
            else:verify_head(pin,read_status(pin['head']))
            sys.stdout.buffer.write(out.stdout)
            return out.returncode if 0<=out.returncode<=125 else 2
        finally:os.close(fd)
    except (BoundaryError,OSError,ValueError,KeyError,TypeError,subprocess.SubprocessError):
        print(json.dumps({'valid':False,'error':'discovery boundary refused request; if anchor mismatch stop for audit'}));return 2
if __name__=='__main__':raise SystemExit(main())
