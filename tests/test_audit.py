"""Native CLI tests with an independent finite union-based transition oracle."""
import importlib.util
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

CLI=Path(__file__).resolve().parents[1]/".agents/skills/differential-state-snapshot-audit/scripts/audit.py"
spec=importlib.util.spec_from_file_location("helper",CLI)
helper=importlib.util.module_from_spec(spec)
spec.loader.exec_module(helper)
CLAIMS=("added_fields","removed_fields","modified_fields","unchanged_fields","changed_fields")


def oracle(before,after):
    result={k:[] for k in CLAIMS}
    for name in sorted(set(before)|set(after)):
        if name not in before:
            category="added_fields"
        elif name not in after:
            category="removed_fields"
        elif (type(before[name])!=type(after[name]) or
              json.dumps(before[name],ensure_ascii=False)!=json.dumps(after[name],ensure_ascii=False)):
            category="modified_fields"
        else:
            category="unchanged_fields"
        result[category].append(name)
        if category!="unchanged_fields":
            result["changed_fields"].append(name)
    return result


def document(before=None,after=None,allowed=None,required=None,invariant=None,claim=True):
    before={"x":1,"stable":True} if before is None else before
    after={"x":2,"stable":True} if after is None else after
    result=oracle(before,after)
    v=dict(schema_version=1,before=before,after=after,
           allowed_changed_fields=result["changed_fields"] if allowed is None else allowed,
           required_changed_fields=[] if required is None else required,
           invariant_fields=[] if invariant is None else invariant)
    if claim:
        v["claims"]=result
    return v


class AuditTest(unittest.TestCase):
    def invoke(self,value=None,raw=None):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"input"
            p.write_bytes(raw if raw is not None else json.dumps(value).encode())
            proc=subprocess.run([sys.executable,str(CLI),str(p)],capture_output=True,text=True,timeout=5)
            self.assertEqual(proc.stderr,"")
            return proc.returncode,json.loads(proc.stdout)

    def invalid(self,value=None,raw=None):
        rc,out=self.invoke(value,raw)
        self.assertEqual((rc,out["status"]),(3,"INVALID"))

    def test_complete_pass(self):
        rc,out=self.invoke(document(required=["x"],invariant=["stable"]))
        self.assertEqual((rc,out["changed_fields"],out["unchanged_fields"]),(0,["x"],["stable"]))

    def test_empty_maps(self):
        self.assertEqual(self.invoke(document({},{}))[0],0)

    def test_type_sensitive(self):
        rc,out=self.invoke(document({"a":True,"b":False,"c":1,"d":"1"},{"a":1,"b":0,"c":"1","d":1}))
        self.assertEqual((rc,out["modified_fields"]),(0,["a","b","c","d"]))

    def test_null_absence(self):
        rc,out=self.invoke(document({"a":None,"same":None},{"b":None,"same":None}))
        self.assertEqual((rc,out["added_fields"],out["removed_fields"],out["unchanged_fields"]),(0,["b"],["a"],["same"]))

    def test_exact_unicode_no_normalization(self):
        rc,out=self.invoke(document({"x":"é"},{"x":"e\u0301"}))
        self.assertEqual((rc,out["modified_fields"]),(0,["x"]))

    def test_no_inferred_permission(self):
        rc,out=self.invoke(document(allowed=[]))
        self.assertEqual((rc,out["unauthorized_changes"]),(1,["x"]))

    def test_missing_required(self):
        rc,out=self.invoke(document(allowed=["x","absent"],required=["absent"]))
        self.assertEqual((rc,out["missing_required_changes"]),(1,["absent"]))

    def test_required_change_present(self):
        d=document({"old":1},{"new":None},required=["new","old"])
        self.assertEqual(self.invoke(d)[0],0)

    def test_invariant_missing_both(self):
        rc,out=self.invoke(document(invariant=["absent"]))
        self.assertEqual((rc,out["invariant_violations"]),(1,[dict(field="absent",reason="missing_both")]))

    def test_invariant_missing_before(self):
        rc,out=self.invoke(document({},{"a":None},allowed=[],invariant=["a"]))
        self.assertEqual((rc,out["invariant_violations"]),(1,[dict(field="a",reason="missing_before")]))

    def test_invariant_missing_after(self):
        rc,out=self.invoke(document({"a":None},{},allowed=[],invariant=["a"]))
        self.assertEqual((rc,out["invariant_violations"]),(1,[dict(field="a",reason="missing_after")]))

    def test_invariant_changed(self):
        rc,out=self.invoke(document({"a":True},{"a":1},allowed=[],invariant=["a"]))
        self.assertEqual((rc,out["invariant_violations"]),(1,[dict(field="a",reason="changed")]))

    def test_invariant_null_present(self):
        self.assertEqual(self.invoke(document({"a":None},{"a":None},invariant=["a"]))[0],0)

    def test_missing_all_claims(self):
        rc,out=self.invoke(document(claim=False))
        self.assertEqual((rc,out["missing_claims"]),(2,list(CLAIMS)))

    def test_partial_claims(self):
        d=document(); del d["claims"]["added_fields"]
        self.assertEqual(self.invoke(d)[0],2)

    def test_claim_set_order_irrelevant(self):
        d=document({},{"a":1,"b":1}); d["claims"]["changed_fields"].reverse()
        self.assertEqual(self.invoke(d)[0],0)

    def test_claim_contradiction(self):
        d=document(); d["claims"]["changed_fields"]=[]
        rc,out=self.invoke(d)
        self.assertEqual((rc,out["contradictions"]),(1,[dict(field="changed_fields",claimed=[],observed=["x"])]))

    def test_fail_over_review(self):
        self.assertEqual(self.invoke(document(allowed=[],claim=False))[0],1)

    def test_opaque_field_name(self):
        rc,out=self.invoke(document({"root.child":1},{"root.child":2}))
        self.assertEqual((rc,out["modified_fields"]),(0,["root.child"]))

    def test_seeded_oracle(self):
        rng=random.Random(3601)
        keys=[f"p{i}" for i in range(15)]
        values=[None,True,False,0,1,-1,"0","1","é","e\u0301","x"]
        for i in range(96):
            before={k:rng.choice(values) for k in keys if rng.randrange(3)!=0}
            after={k:rng.choice(values) for k in keys if rng.randrange(3)!=0}
            result=oracle(before,after)
            allowed=list(result["changed_fields"])
            if i%5==0 and allowed: allowed.pop()
            invariants=[k for k in keys if k not in allowed and rng.randrange(6)==0]
            required=[k for k in allowed if rng.randrange(3)==0]
            d=document(before,after,allowed,required,invariants)
            if i%7==0: d["claims"].pop("removed_fields")
            if i%11==0: d["claims"]["added_fields"]=["impossible"]
            rc,out=self.invoke(d)
            for k,v in result.items(): self.assertEqual(out[k],v)
            unauthorized=sorted(set(result["changed_fields"])-set(allowed))
            missing_required=sorted(set(required)-set(result["changed_fields"]))
            expected=[]
            for k in sorted(invariants):
                if k not in before and k not in after: reason="missing_both"
                elif k not in before: reason="missing_before"
                elif k not in after: reason="missing_after"
                elif k in result["modified_fields"]: reason="changed"
                else: continue
                expected.append(dict(field=k,reason=reason))
            self.assertEqual(out["invariant_violations"],expected)
            self.assertEqual(out["unauthorized_changes"],unauthorized)
            self.assertEqual(out["missing_required_changes"],missing_required)
            self.assertEqual(rc,1 if unauthorized or missing_required or expected or i%11==0 else 2 if i%7==0 else 0)

    def test_required_not_allowed_invalid(self):
        self.invalid(document(allowed=[],required=["x"]))

    def test_invariant_allowed_conflict(self):
        self.invalid(document(invariant=["x"]))

    def test_duplicate_declaration(self):
        self.invalid(document(allowed=["x","x"]))

    def test_duplicate_claim(self):
        d=document(); d["claims"]["changed_fields"]=["x","x"]; self.invalid(d)

    def test_unknown_claim_field(self):
        d=document(); d["claims"]["extra"]=[]; self.invalid(d)

    def test_unknown_top_field(self):
        d=document(); d["extra"]=0; self.invalid(d)

    def test_missing_required_list(self):
        d=document(); del d["invariant_fields"]; self.invalid(d)

    def test_bad_schema_version(self):
        d=document(); d["schema_version"]=True; self.invalid(d)

    def test_bad_field_name(self):
        self.invalid(document({"2bad":1},{}))

    def test_state_not_flat(self):
        for v in ([],{},{"a":1},[1],1.0):
            with self.subTest(v=v): self.invalid(document({"x":v},{}))

    def test_scalar_string_bound(self):
        self.invalid(document({"x":"a"*4097},{}))

    def test_invalid_surrogate(self):
        self.invalid(document({"x":"\ud800"},{}))

    def test_state_count_bound(self):
        self.invalid(document({f"p{i}":0 for i in range(2049)},{}))

    def test_claim_list_type(self):
        d=document(); d["claims"]["added_fields"]="x"; self.invalid(d)

    def test_claim_null_invalid(self):
        d=document(); d["claims"]=None; self.invalid(d)

    def test_duplicate_json_key(self):
        self.invalid(raw=b'{"schema_version":1,"schema_version":1}')

    def test_duplicate_state_key(self):
        self.invalid(raw=b'{"schema_version":1,"before":{"x":1,"x":2}}')

    def test_nonstandard_numbers(self):
        for n in (b'NaN',b'Infinity',b'1.0',b'12345678901234567'):
            self.invalid(raw=b'{"schema_version":1,"before":{"x":'+n+b'}}')

    def test_invalid_utf8(self):
        self.invalid(raw=b'\xff')

    def test_deep_json(self):
        self.invalid(raw=b'['*2000+b']'*2000)

    def test_oversize(self):
        self.invalid(raw=b' '*((1<<20)+1))

    def test_nonregular(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); f=root/"input"; f.write_text("{}")
            link=root/"link"; link.symlink_to(f); fifo=root/"fifo"; os.mkfifo(fifo)
            for path in (link,fifo,root):
                proc=subprocess.run([sys.executable,str(CLI),str(path)],capture_output=True,timeout=3)
                self.assertEqual(proc.returncode,3)

    def test_change_before_open(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"input"; f.write_text("{}"); orig=os.open
            def change(path,*args):
                f.write_text('{"changed":1}')
                return orig(path,*args)
            with patch.object(helper.os,"open",change):
                with self.assertRaisesRegex(helper.Invalid,"before open"):helper.read_stable(f)

    def test_change_during_read(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"input"; f.write_text("{}"); orig=os.read; changed=False
            def change(fd,n):
                nonlocal changed
                if not changed:
                    changed=True; f.write_text('{"changed":1}')
                return orig(fd,n)
            with patch.object(helper.os,"read",change):
                with self.assertRaisesRegex(helper.Invalid,"during read"):helper.read_stable(f)

    def test_replace_final_path(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"input"; f.write_text("{}"); g=Path(d)/"new"; g.write_text("{}"); orig=os.read
            def change(fd,n):
                chunk=orig(fd,n)
                if not chunk: os.replace(g,f)
                return chunk
            with patch.object(helper.os,"read",change):
                with self.assertRaisesRegex(helper.Invalid,"during read"):helper.read_stable(f)


if __name__=="__main__": unittest.main()
