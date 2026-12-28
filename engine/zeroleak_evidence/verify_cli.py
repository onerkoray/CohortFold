"""Independent public/private verifier: stdlib + cryptography, no PyArrow or planner."""
import argparse
import hmac
import json
from pathlib import Path
import sys
from cryptography.exceptions import InvalidSignature
from .protocol import *
from .audit_merkle import bundle_root,file_check,inclusion

def verify_public(envelope,trusted_key,expected_id=None):
    v,_=load_wire(envelope,8192);validate_public(v);body=v["body"]
    key,kid=public_key(trusted_key)
    require(hmac.compare_digest(kid,body["signer_id"]),"untrusted_signer")
    if expected_id is not None:
        hexstr(expected_id,32);require(hmac.compare_digest(body["evidence_id"],expected_id),"unexpected_evidence_id")
    try:key.verify(hexstr(v["signature"],64),SIG_DOMAIN+canonical(body))
    except InvalidSignature:raise Rejected("invalid_signature")
    return body

def open_private(bundle,trusted_key,expected_id=None):
    bundle=Path(bundle)
    require(bundle.is_dir() and not bundle.is_symlink(),"invalid_bundle")
    body=verify_public(bundle/"public-envelope.json",trusted_key,expected_id)
    m,b=load_wire(bundle/"private-manifest.json");validate_private(m)
    require(m["evidence_id"]==body["evidence_id"] and m["scope"]==body["scope"],"manifest_binding")
    require(hmac.compare_digest(sha(COMMIT_DOMAIN+b).hex(),body["private_commitment"]),"commitment_mismatch")
    require(hmac.compare_digest(bundle_root(m["artifacts"]),m["artifact_root"]),"artifact_root_mismatch")
    expected={"public-envelope.json","private-manifest.json","release-report.json","runtime-manifest.json"}
    if m["analysis_version"] is not None:expected.add("analysis-report.json")
    require({x.name for x in bundle.iterdir()}==expected,"unexpected_bundle_files")
    return body,m

def artifact_paths(m,bundle,contract,policy,planner,source,destination,spec=None):
    bundle=Path(bundle);src=Path(source);dst=Path(destination)
    require(src.is_dir() and dst.is_dir() and src.resolve()!=dst.resolve(),"input_output_overlap")
    require((spec is not None)==(m["analysis_version"] is not None),"spec_required_or_unexpected")
    base={"contract":Path(contract),"policy":Path(policy),"planner":Path(planner),
          "release_report":bundle/"release-report.json","runtime_manifest":bundle/"runtime-manifest.json","release_manifest":dst/"private-manifest.json"}
    if spec is not None:base.update(spec=Path(spec),analysis_report=bundle/"analysis-report.json")
    paths={}
    ext={"arrow":".arrow","parquet":".parquet"}
    for d in m["artifacts"]:
        if d["role"]=="source":paths[d["id"]]=src/(d["table"]+ext[m["input_format"]])
        elif d["role"]=="output":paths[d["id"]]=dst/(d["table"]+ext[m["output_format"]])
        else:paths[d["id"]]=base[d["role"]]
    expected={p.name for d,p in ((d,paths[d["id"]]) for d in m["artifacts"]) if d["role"]=="output"}|{"private-manifest.json"}
    require({x.name for x in dst.iterdir()}==expected,"unexpected_output_files")
    return paths

def verify_private(bundle,trusted_key,contract,policy,planner,source,destination,spec=None,expected_id=None):
    body,m=open_private(bundle,trusted_key,expected_id)
    paths=artifact_paths(m,bundle,contract,policy,planner,source,destination,spec)
    for d in m["artifacts"]:file_check(paths[d["id"]],d)
    # Independently check table coverage in the committed contract, not merely signed counts.
    path=safe_file(contract,MAX_JSON)
    c=json.loads(path.read_bytes(),object_pairs_hook=strict_pairs)
    tables=c["tables"];require(type(tables) is dict,"contract_tables")
    require(set(tables)=={d["table"] for d in m["artifacts"] if d["role"]=="source"},"contract_table_coverage")
    require(sha(path.read_bytes()).hex()==next(d["sha256"] for d in m["artifacts"] if d["role"]=="contract"),"contract_changed")
    return body,m

def descriptor(m,ident):
    matches=[d for d in m["artifacts"] if d["id"]==ident]
    require(len(matches)==1,"artifact_not_found");return matches[0]
def verify_chunk(bundle,trusted_key,proof_path,chunk_path,expected_id=None):
    b,m=open_private(bundle,trusted_key,expected_id)
    p,_=load_wire(proof_path,8192)
    keys(p,["protocol","evidence_id","artifact_id","index","siblings"])
    require(p["protocol"]==PROTOCOL and p["evidence_id"]==b["evidence_id"],"proof_binding")
    d=descriptor(m,p["artifact_id"]);integer(p["index"],0,d["chunk_count"]-1)
    require(type(p["siblings"]) is list and len(p["siblings"])<=14,"proof_length")
    sib=[hexstr(x,32) for x in p["siblings"]]
    n=min(CHUNK,d["bytes"]-p["index"]*CHUNK)
    data=safe_file(chunk_path,CHUNK).read_bytes();require(len(data)==n,"chunk_size")
    require(hmac.compare_digest(inclusion(data,p["index"],d["chunk_count"],sib),d["merkle_root"]),"chunk_merkle_mismatch")
    return {"status":"private_chunk_membership_verified_not_release_approval","evidence_id":b["evidence_id"]}

def parser():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    for cmd in ("public","private","chunk"):
        a=sub.add_parser(cmd);a.add_argument("--trusted-key",required=True);a.add_argument("--expected-id");a.add_argument("--required-scope",choices=("release_replayed","release_and_analysis_replayed"))
        if cmd=="public":a.add_argument("--envelope",required=True)
        else:a.add_argument("--bundle",required=True)
        if cmd=="private":
            for name in ("contract","policy","planner","source","destination"):a.add_argument("--"+name,required=True)
            a.add_argument("--spec")
        if cmd=="chunk":a.add_argument("--proof",required=True);a.add_argument("--chunk",required=True)
    return p
def main():
    a=parser().parse_args()
    try:
        if a.required_scope:
            ep=a.envelope if a.command=="public" else Path(a.bundle)/"public-envelope.json"
            require(verify_public(ep,a.trusted_key,a.expected_id)["scope"]==a.required_scope,"unexpected_scope")
        if a.command=="public":
            b=verify_public(a.envelope,a.trusted_key,a.expected_id)
            result={"status":"trusted_signature_verified_commitment_unopened","evidence_id":b["evidence_id"],"scope":b["scope"]}
        elif a.command=="private":
            b,_=verify_private(a.bundle,a.trusted_key,a.contract,a.policy,a.planner,a.source,a.destination,a.spec,a.expected_id)
            result={"status":"private_artifact_integrity_verified_not_semantic_replay","evidence_id":b["evidence_id"]}
        else:result=verify_chunk(a.bundle,a.trusted_key,a.proof,a.chunk,a.expected_id)
        print(json.dumps(result,sort_keys=True));return 0
    except Rejected as e:print(json.dumps({"error":str(e)}),file=sys.stderr)
    except Exception:print('{"error":"evidence_verification_failed"}',file=sys.stderr)
    return 2
if __name__=="__main__":raise SystemExit(main())
