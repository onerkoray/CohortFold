"""Strict shared wire contract; no import of producer, release or analysis."""
import hashlib
import json
import os
import re
import stat
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

VERSION="0.5.0-preview.1"
PROTOCOL="zeroleak-evidence-v1"
CHUNK=1024*1024
MAX_FILE=8*1024**3
MAX_TOTAL=64*1024**3
MAX_ARTIFACTS=270
MAX_JSON=4*1024**2
SIG_DOMAIN=b"ZeroLeak/evidence/v1/signature\x00"
COMMIT_DOMAIN=b"ZeroLeak/evidence/v1/private-commitment\x00"
KEY_DOMAIN=b"ZeroLeak/evidence/v1/signer-id\x00"
CHUNK_DOMAIN=b"ZeroLeak/evidence/v1/chunk\x00"
FILE_NODE=b"ZeroLeak/evidence/v1/file-node\x00"
FILE_EMPTY=b"ZeroLeak/evidence/v1/file-empty\x00"
ARTIFACT_DOMAIN=b"ZeroLeak/evidence/v1/artifact\x00"
BUNDLE_NODE=b"ZeroLeak/evidence/v1/bundle-node\x00"
BUNDLE_EMPTY=b"ZeroLeak/evidence/v1/bundle-empty\x00"

class Rejected(Exception):pass
def require(cond,code):
    if not cond:raise Rejected(code)
def sha(b):return hashlib.sha256(b).digest()
def u64(n):return n.to_bytes(8,"big")
def hexstr(s,n):
    require(type(s) is str and len(s)==n*2 and re.fullmatch("[0-9a-f]+",s) is not None,"invalid_hex")
    return bytes.fromhex(s)
def keys(v,ks):
    require(type(v) is dict and set(v)==set(ks),"invalid_fields")
def integer(x,lo,hi):
    require(type(x) is int and lo<=x<=hi,"integer_range")
def token(x):
    require(type(x) is str and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}",x) is not None,"invalid_identifier")
def safe_file(path,cap=MAX_FILE):
    p=Path(path)
    require(not p.is_symlink() and stat.S_ISREG(p.stat().st_mode),"not_regular_file")
    require(p.stat().st_size<=cap,"file_limit")
    return p
def read_exact(path,n):
    p=safe_file(path,n);v=p.read_bytes();require(len(v)==n,"invalid_key_length");return v
def strict_pairs(pairs):
    d={}
    for k,v in pairs:
        require(k not in d,"duplicate_json_key");d[k]=v
    return d
def no_number(_):raise Rejected("noninteger_wire_number")
def canonical(v):
    """ZeroLeak ASCII JSON subset, not a claim of RFC 8785 compatibility."""
    def walk(x,depth=0):
        require(depth<=32,"json_depth")
        if type(x) is dict:
            for k,a in x.items():
                require(type(k) is str and k.isascii(),"nonascii_wire");walk(a,depth+1)
        elif type(x) is list:
            for a in x:walk(a,depth+1)
        elif type(x) is str:require(x.isascii(),"nonascii_wire")
        elif type(x) is int:integer(x,0,2**53-1)
        else:require(x is None or type(x) is bool,"invalid_wire_type")
    walk(v)
    return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def load_wire(path,cap=MAX_JSON):
    p=safe_file(path,cap);b=p.read_bytes();require(len(b)<=cap,"json_limit")
    try:
        v=json.loads(b.decode("ascii"),object_pairs_hook=strict_pairs,parse_float=no_number,parse_constant=no_number)
        require(canonical(v)==b,"noncanonical_wire")
    except (ValueError,UnicodeError,RecursionError):
        raise Rejected("invalid_json")
    return v,b
def public_key(path):
    b=read_exact(path,32)
    return Ed25519PublicKey.from_public_bytes(b),sha(KEY_DOMAIN+b).hex()
def role_id(role,table=None):
    return role if table is None else role+":"+table
def validate_descriptor(d):
    keys(d,["id","role","table","bytes","sha256","chunk_count","merkle_root"])
    role=d["role"];tab=d["table"]
    require(role in ("contract","policy","planner","spec","source","output","release_report","analysis_report","release_manifest","runtime_manifest"),"artifact_role")
    if role in ("source","output"):token(tab)
    else:require(tab is None,"unexpected_table")
    require(d["id"]==role_id(role,tab),"artifact_id")
    integer(d["bytes"],0,MAX_FILE);integer(d["chunk_count"],0,MAX_FILE//CHUNK)
    require(d["chunk_count"]==(d["bytes"]+CHUNK-1)//CHUNK,"chunk_count")
    hexstr(d["sha256"],32);hexstr(d["merkle_root"],32)
def validate_public(v):
    keys(v,["body","signature"])
    b=v["body"]
    keys(b,["protocol","version","purpose","evidence_id","signer_id","private_commitment","scope"])
    require(b["protocol"]==PROTOCOL and b["version"]==VERSION and b["purpose"]=="integrity_evidence_not_release_approval","protocol")
    require(b["scope"] in ("release_replayed","release_and_analysis_replayed"),"scope")
    for k in ("evidence_id","signer_id","private_commitment"):hexstr(b[k],32)
    hexstr(v["signature"],64)
def validate_private(v):
    keys(v,["protocol","version","evidence_id","opening_nonce","scope","planner_version","analysis_version","input_format","output_format","chunk_bytes","artifacts","artifact_root"])
    require(v["protocol"]==PROTOCOL and v["version"]==VERSION and v["planner_version"]=="0.3.0-preview.1","protocol")
    hexstr(v["evidence_id"],32);hexstr(v["opening_nonce"],32);hexstr(v["artifact_root"],32)
    require(v["input_format"] in ("arrow","parquet") and v["output_format"] in ("arrow","parquet") and v["chunk_bytes"]==CHUNK,"format")
    require(v["scope"] in ("release_replayed","release_and_analysis_replayed"),"scope")
    analysis=v["scope"]=="release_and_analysis_replayed"
    require(v["analysis_version"]==("0.4.0-preview.1" if analysis else None),"analysis_version")
    ds=v["artifacts"];require(type(ds) is list and 8<=len(ds)<=MAX_ARTIFACTS,"artifact_count")
    for d in ds:validate_descriptor(d)
    ids=[d["id"] for d in ds];require(ids==sorted(set(ids)),"artifact_order_or_duplicate")
    required={"contract","policy","planner","release_report","release_manifest","runtime_manifest"}
    if analysis:required|={"spec","analysis_report"}
    require({d["role"] for d in ds if d["table"] is None}==required,"artifact_roles")
    src={d["table"] for d in ds if d["role"]=="source"};out={d["table"] for d in ds if d["role"]=="output"}
    require(src and src==out,"artifact_table_set")
    require(sum(d["bytes"] for d in ds)<=MAX_TOTAL,"total_file_limit")
def private_permissions(path):
    if os.name=="posix":require(stat.S_IMODE(Path(path).stat().st_mode)&0o077==0,"key_permissions")
