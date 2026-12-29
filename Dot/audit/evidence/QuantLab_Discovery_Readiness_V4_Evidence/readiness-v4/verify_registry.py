"""Verify only metadata projection; do not output source URLs/results or other crosswalk columns."""
import csv, hashlib, json, pathlib, re
from urllib.parse import urlsplit
HERE=pathlib.Path(__file__).resolve().parent; base=HERE.parent

def sha_bytes(b):return hashlib.sha256(b).hexdigest()
def source_identity(url):
    u=urlsplit(url); host=u.netloc.lower(); parts=u.path.strip('/').split('/')
    if host=='www.youtube.com': return 'youtube:'+u.query.removeprefix('v=')
    if host=='www.instagram.com' and len(parts)>=2:return 'instagram:'+parts[1]
    if host=='x.com' and 'status' in parts:return 'x:'+parts[parts.index('status')+1]
    if host=='www.reddit.com' and 'comments' in parts:return 'reddit:'+parts[parts.index('comments')+1]
    if host=='www.linkedin.com':
        m=re.search(r'activity[-:]([0-9]+)',u.path)
        if m:return 'linkedin:'+m[1]
    if host=='arxiv.org' and len(parts)>=2 and parts[0] in ('abs','pdf'):return 'arxiv:'+re.sub(r'v\d+$','','/'.join(parts[1:]))
    return host+u.path.rstrip('/')+('?' +u.query if u.query else '')
def verify():
    crosswalk=base/'metadata-crosswalk.csv'; actual=json.loads((base/'discovery-v4/registry.json').read_text()); claims={}
    with crosswalk.open(newline='') as f:
        for row in csv.DictReader(f):
            eid=row['external_id']; hid=row['hypothesis']; fam=row['family']
            a=claims.setdefault(eid,{'external_id':eid,'hypothesis_id':hid,'family':fam,'markets':set(),'strategy_keys':set(),'source_url_sha256':set(),'source_identity_sha256':set(),'source_ids':set()})
            assert a['hypothesis_id']==hid and a['family']==fam
            if row['market']:a['markets'].add(row['market'])
            if row['strategy']:a['strategy_keys'].add(row['strategy'])
            for x in json.loads(row['sources'] or '[]'):
                a['source_ids'].add(x['source_id'])
                if x.get('url'):
                    a['source_url_sha256'].add(sha_bytes(x['url'].encode('utf-8')))
                    a['source_identity_sha256'].add(sha_bytes(source_identity(x['url']).encode('utf-8')))
    for a in claims.values():
        if not a['markets']:a['markets'].add('unknown')
        for k,v in a.items():
            if isinstance(v,set):a[k]=sorted(v)
    records={r['external_id']:r for r in actual['records']}
    assert len(claims)==len(records)==len(actual['records'])==39
    assert sum(x.startswith('DOT-') for x in claims)==38 and claims['QL-0001-ma12-timing']['hypothesis_id']=='H-0001'
    # ordering of all set-valued record metadata is not evidence; compare canonical sorted contents.
    for eid,a in claims.items():
        b=records[eid];assert set(a)==set(b),('keys',eid)
        for k,v in a.items():assert (sorted(b[k]) if isinstance(v,list) else b[k])==v,('mismatch',eid,k)
    assert actual['origin_sha256']==sha_bytes(crosswalk.read_bytes())
    schema=base/'working-copy/src/quantlab/schemas/hypothesis_batch.schema.json'; projection=base/'discovery-v4/hypothesis_batch.schema.json'
    assert schema.read_bytes()==projection.read_bytes()
    return {'verified':True,'historical_count':39,'dot_count':38,'built_in_count':1,'metadata_crosswalk_sha256':actual['origin_sha256'],'registry_sha256':sha_bytes((base/'discovery-v4/registry.json').read_bytes()),'schema_sha256':sha_bytes(projection.read_bytes()),'metadata_fields_verified':['hypothesis_id','external_id','family','markets','strategy_keys','source_ids','source_url_sha256','source_identity_sha256'],'market_return_values_read':False}
if __name__=='__main__':print(json.dumps(verify(),indent=2))
