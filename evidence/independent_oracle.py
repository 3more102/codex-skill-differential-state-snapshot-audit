"""Independent synthetic transition accounting: exact presence/type/value."""
import json, tempfile, subprocess, sys, pathlib, random, collections
helper=pathlib.Path(sys.argv[1]).resolve();counts=collections.Counter(); records=[]
def snapshot(seed,kind):
    rng=random.Random(seed)
    # Force presence/null distinction, numeric/bool type change, whitespace in literal string value.
    before={'toggle':True,'drop':None,'stable':f'value {seed} ','magnitude':seed-20,'equal_int':1,'empty':''}
    after={'toggle':1,'add':None,'stable':before['stable'],'magnitude':rng.randrange(100,999),'equal_int':1,'empty':''}
    if seed%3==0: after['magnitude']=before['magnitude']
    union=set(before)|set(after)
    added={k for k in union if k not in before}
    removed={k for k in union if k not in after}
    modified={k for k in union-added-removed if type(before[k]) is not type(after[k]) or before[k]!=after[k]}
    changed=added|removed|modified
    unchanged=union-changed
    claim_sets={'changed_fields':changed,'added_fields':added,'removed_fields':removed,'modified_fields':modified,'unchanged_fields':unchanged}
    allowed=changed.copy(); required=changed.copy(); invariants=unchanged.copy()
    claims={k:sorted(v) for k,v in claim_sets.items()}
    if kind==1: allowed.remove('add'); required.remove('add')
    if kind==2: required.add('missing');allowed.add('missing')
    if kind==3: invariants.add('missing')
    if kind==4: claims['added_fields']=['drop']
    if kind==5: del claims['removed_fields']
    payload={'schema_version':1,'before':before,'after':after,'allowed_changed_fields':sorted(allowed),'required_changed_fields':sorted(required),'invariant_fields':sorted(invariants),'claims':claims}
    expected={k:sorted(v) for k,v in claim_sets.items()}
    expected.update(unauthorized_changes=sorted(changed-allowed),missing_required_changes=sorted(required-changed),invariant_violations=[{'field':k,'reason':'missing_both' if k not in before and k not in after else 'missing_before' if k not in before else 'missing_after' if k not in after else 'changed'} for k in sorted(invariants-unchanged)],missing_claims=sorted(set(claim_sets)-set(claims)))
    status='PASS' if kind==0 else 'REVIEW' if kind==5 else 'FAIL'
    expected['status']=status
    return payload,expected,claims
with tempfile.TemporaryDirectory() as d:
    p=pathlib.Path(d)/'state.json'
    for seed in range(40):
        for kind in range(6):
            obj,expected,claims=snapshot(seed,kind);p.write_text(json.dumps(obj))
            def run():
                r=subprocess.run([sys.executable,str(helper),str(p)],capture_output=True,check=False,text=True)
                return r.returncode,r.stdout,r.stderr
            a=run();b=run();assert a==b,(seed,kind,a,b)
            rc,out,err=a; actual=json.loads(out)
            assert rc=={'PASS':0,'FAIL':1,'REVIEW':2}[expected['status']],(seed,kind,a)
            for k,v in expected.items():assert actual[k]==v,(seed,kind,k,actual[k],v)
            assert actual['contradictions']==[{'field':k,'claimed':claims[k],'observed':expected[k]} for k in ['added_fields','removed_fields','modified_fields','unchanged_fields','changed_fields'] if k in claims and claims[k]!=expected[k]]
            counts[actual['status']]+=1;records.append([seed,kind,actual])
print(json.dumps({'cases':len(records),'repeat_calls':len(records),'counts':counts},sort_keys=True))
