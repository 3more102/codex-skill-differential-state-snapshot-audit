#!/usr/bin/env python3
"""Exact read-only transition evidence audit for flat typed snapshots."""
import argparse
import json
import os
import re
import stat
import sys

MAX_BYTES=1<<20
FIELD=re.compile(r"[A-Za-z][A-Za-z0-9_.:-]{0,95}")
CLAIMS=("added_fields","removed_fields","modified_fields","unchanged_fields","changed_fields")
EXIT={"PASS":0,"FAIL":1,"REVIEW":2}


class Invalid(ValueError):
    pass


def fingerprint(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def read_stable(path):
    if os.name!="posix" or not hasattr(os,"O_NOFOLLOW") or not hasattr(os,"O_NONBLOCK"):
        raise Invalid("POSIX no-follow/nonblocking read required")
    before=os.lstat(path)
    if not stat.S_ISREG(before.st_mode) or before.st_size>MAX_BYTES:
        raise Invalid("not a bounded regular file")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        opened=os.fstat(fd)
        if fingerprint(before)!=fingerprint(opened):
            raise Invalid("file changed before open")
        pieces=[]
        remaining=MAX_BYTES+1
        while remaining:
            chunk=os.read(fd,min(remaining,65536))
            if not chunk:
                break
            pieces.append(chunk)
            remaining-=len(chunk)
        raw=b"".join(pieces)
        after=os.fstat(fd)
        final=os.lstat(path)
        if (fingerprint(opened)!=fingerprint(after) or
                fingerprint(after)!=fingerprint(final) or len(raw)!=opened.st_size):
            raise Invalid("file changed during read")
        if len(raw)>MAX_BYTES:
            raise Invalid("oversized input")
        return raw
    finally:
        os.close(fd)


def unique_pairs(pairs):
    result={}
    for k,v in pairs:
        if k in result:
            raise Invalid(f"duplicate key: {k!r}")
        result[k]=v
    return result


def integer(s):
    if len(s.lstrip("-"))>16:
        raise Invalid("oversized integer token")
    return int(s)


def forbidden(s):
    raise Invalid(f"unsupported JSON number: {s[:32]!r}")


def decode(data):
    try:
        return json.loads(data.decode("utf-8"),object_pairs_hook=unique_pairs,
                          parse_int=integer,parse_float=forbidden,parse_constant=forbidden)
    except (UnicodeError,json.JSONDecodeError,RecursionError) as exc:
        raise Invalid("invalid UTF-8/JSON") from exc


def exact(obj,required,optional=()):
    if type(obj) is not dict or not set(required)<=obj.keys()<=set(required)|set(optional):
        raise Invalid("object fields do not match schema")


def field(value):
    if type(value) is not str or not FIELD.fullmatch(value):
        raise Invalid("invalid field identifier")
    return value


def fields(value,limit=2048):
    if type(value) is not list or len(value)>limit:
        raise Invalid("expected bounded identifier array")
    out={field(k) for k in value}
    if len(out)!=len(value):
        raise Invalid("duplicate field in declaration or claim")
    return out


def state(value):
    if type(value) is not dict or len(value)>2048:
        raise Invalid("expected bounded flat state object")
    for k,v in value.items():
        field(k)
        if v is None or type(v) is bool:
            continue
        if type(v) is int and abs(v)<=9_999_999_999_999_999:
            continue
        if type(v) is str and len(v)<=4096 and not any(0xD800<=ord(c)<=0xDFFF for c in v):
            continue
        raise Invalid("invalid bounded scalar state value")
    return value


def equal(a,b):
    return type(a) is type(b) and a==b


def audit(document):
    exact(document,("schema_version","before","after","allowed_changed_fields",
                    "required_changed_fields","invariant_fields"),("claims",))
    if type(document["schema_version"]) is not int or document["schema_version"]!=1:
        raise Invalid("schema_version must be integer 1")
    before=state(document["before"])
    after=state(document["after"])
    allowed=fields(document["allowed_changed_fields"])
    required=fields(document["required_changed_fields"])
    invariants=fields(document["invariant_fields"])
    if not required<=allowed or invariants&allowed:
        raise Invalid("contradictory transition declarations")
    claims=document.get("claims",{})
    exact(claims,(),CLAIMS)
    parsed_claims={k:fields(v,4096) for k,v in claims.items()}
    old,new=set(before),set(after)
    added=new-old
    removed=old-new
    shared=old&new
    modified={k for k in shared if not equal(before[k],after[k])}
    unchanged=shared-modified
    changed=added|removed|modified
    observed=dict(added_fields=added,removed_fields=removed,modified_fields=modified,
                  unchanged_fields=unchanged,changed_fields=changed)
    unauth=sorted(changed-allowed)
    missing_required=sorted(required-changed)
    violations=[]
    for k in sorted(invariants):
        if k not in old and k not in new:
            reason="missing_both"
        elif k not in old:
            reason="missing_before"
        elif k not in new:
            reason="missing_after"
        elif k in modified:
            reason="changed"
        else:
            continue
        violations.append(dict(field=k,reason=reason))
    missing=[k for k in CLAIMS if k not in parsed_claims]
    contradictions=[dict(field=k,claimed=sorted(parsed_claims[k]),observed=sorted(observed[k]))
                    for k in CLAIMS if k in parsed_claims and parsed_claims[k]!=observed[k]]
    status="FAIL" if unauth or missing_required or violations or contradictions else "REVIEW" if missing else "PASS"
    return dict(schema_version=1,status=status,**{k:sorted(v) for k,v in observed.items()},
                unauthorized_changes=unauth,missing_required_changes=missing_required,
                invariant_violations=violations,missing_claims=missing,contradictions=contradictions)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence")
    args=parser.parse_args()
    try:
        out=audit(decode(read_stable(args.evidence)))
    except (Invalid,OSError) as exc:
        print(json.dumps({"status":"INVALID","error":str(exc)},sort_keys=True))
        return 3
    print(json.dumps(out,sort_keys=True,indent=2))
    return EXIT[out["status"]]


if __name__=="__main__":
    sys.exit(main())
