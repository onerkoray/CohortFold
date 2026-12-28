"""Evidence producer: fresh release/analysis replay, then signed private commitment."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from .protocol import *
from .merkle import describe,artifact_root,proof
from .verify_cli import open_private,descriptor,verify_private

def new_dir(path):
    p=Path(path)
    require(not p.exists() and not p.is_symlink() and p.parent.is_dir(),"destination_exists_or_parent_missing")
    return p
def exclusive(path,data,mode=0o600):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,mode)
    with os.fdopen(fd,"wb") as f:f.write(data)
def keygen(path):
    dest=new_dir(path)
    key=Ed25519PrivateKey.generate();pub=key.public_key().public_bytes_raw()
    with tempfile.TemporaryDirectory(prefix=".zl-signing-",dir=dest.parent) as tmp:
        stage=Path(tmp)/"keys";stage.mkdir(mode=0o700)
        exclusive(stage/"signing.key",key.private_bytes_raw())
        exclusive(stage/"signing.pub",pub,0o644)
        new_dir(dest);stage.rename(dest)
    return {"status":"signing_key_created","signer_id":sha(KEY_DOMAIN+pub).hex()}
def evidence_paths(c,a):
    ext={"arrow":".arrow","parquet":".parquet"}
    out=[("contract",None,Path(a.contract)),("policy",None,Path(a.policy)),("planner",None,Path(a.planner)),("release_manifest",None,Path(a.destination)/"private-manifest.json")]
    if a.spec is not None:out.append(("spec",None,Path(a.spec)))
    for t in sorted(c["tables"]):
        token(t);out.append(("source",t,Path(a.source)/(t+ext[a.input_format])))
        out.append(("output",t,Path(a.destination)/(t+ext[a.output_format])))
    return out
def inventory(paths):
    require(len(paths)<=MAX_ARTIFACTS,"artifact_count")
    require(sum(safe_file(p).stat().st_size for _,_,p in paths)<=MAX_TOTAL,"total_file_limit")
    return sorted((describe(p,role,t) for role,t,p in paths),key=lambda d:d["id"])
def encode_report(r):
    from zeroleak_analysis.engine import json_value
    b=json.dumps(r,default=json_value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
    require(len(b)<=MAX_JSON,"report_limit")
    return b
def replay_reports(a):
    from zeroleak_release.__main__ import run as release_run
    from zeroleak_analysis.engine import run as analysis_run
    base=dict(planner=a.planner,contract=a.contract,policy=a.policy,key=a.key,source=a.source,destination=a.destination,input_format=a.input_format,output_format=a.output_format)
    release=release_run(argparse.Namespace(command="verify",**base))
    analysis=analysis_run(argparse.Namespace(command="evaluate",spec=a.spec,**base)) if a.spec is not None else None
    return release,analysis
def bind_reports(before,release,analysis):
    ds={d["id"]:d for d in before}
    for side,label in (("source","private_input_sha256"),("output","private_output_sha256")):
        expected={d["table"]:d["sha256"] for d in before if d["role"]==side}
        require(release[label]==expected,"replay_digest_binding")
        if analysis is not None:require(analysis[label]==expected,"analysis_digest_binding")
    if analysis is not None:
        require(analysis["mode"]=="evaluate" and analysis["private_spec_sha256"]==ds["spec"]["sha256"],"analysis_spec_binding")
        require(analysis["contract_digest"]==release["contract_digest"] and analysis["base_policy_digest"]==release["policy_digest"],"analysis_policy_binding")
def runtime_manifest():
    """Observed local source/runtime inventory, not a remote-attestation claim."""
    import importlib.util
    import platform
    import cryptography
    import pyarrow
    from cryptography.hazmat.backends.openssl.backend import backend
    files={}
    for name in ("zeroleak_release","zeroleak_analysis","zeroleak_evidence"):
        root=Path(next(iter(importlib.util.find_spec(name).submodule_search_locations)))
        for path in sorted(root.glob("*.py")):
            files[name+"/"+path.name]=sha(safe_file(path,MAX_JSON).read_bytes()).hex()
    return {"protocol":PROTOCOL,"python":platform.python_version(),"pyarrow":pyarrow.__version__,
            "cryptography":cryptography.__version__,"openssl":backend.openssl_version_text(),
            "first_party_python_sha256":files}
def create(a):
    from zeroleak_release.control import validated,read_key
    dest=new_dir(a.bundle);resolved=dest.resolve()
    for d in (Path(a.source).resolve(),Path(a.destination).resolve()):
        require(resolved!=d and d not in resolved.parents and resolved not in d.parents,"bundle_overlap")
    signing=read_key(a.signing_key)
    require(not hmac_compare(signing,read_key(a.key)),"key_role_reuse")
    key=Ed25519PrivateKey.from_private_bytes(signing);pub=key.public_key().public_bytes_raw()
    c,p,plan=validated(a.planner,a.contract,a.policy)
    paths=evidence_paths(c,a);before=inventory(paths);runtime=canonical(runtime_manifest())
    release,analysis=replay_reports(a);bind_reports(before,release,analysis)
    require(release["contract_digest"]==plan["contract_digest"] and release["policy_digest"]==plan["policy_digest"],"planner_binding")
    require(before==inventory(paths),"artifact_changed")
    require(runtime==canonical(runtime_manifest()),"runtime_changed")
    require(hmac_compare(signing,read_key(a.signing_key)),"signing_key_changed")
    scope="release_and_analysis_replayed" if analysis is not None else "release_replayed"
    evidence_id=os.urandom(32).hex()
    with tempfile.TemporaryDirectory(prefix=".zl-evidence-",dir=dest.parent) as tmp:
        stage=Path(tmp)/"bundle";stage.mkdir(mode=0o700)
        exclusive(stage/"release-report.json",encode_report(release))
        exclusive(stage/"runtime-manifest.json",runtime)
        reports=[("release_report",None,stage/"release-report.json"),("runtime_manifest",None,stage/"runtime-manifest.json")]
        if analysis is not None:
            exclusive(stage/"analysis-report.json",encode_report(analysis));reports.append(("analysis_report",None,stage/"analysis-report.json"))
        ds=sorted(before+inventory(reports),key=lambda d:d["id"])
        m={"protocol":PROTOCOL,"version":VERSION,"evidence_id":evidence_id,"opening_nonce":os.urandom(32).hex(),
           "scope":scope,"planner_version":plan["engine_version"],"analysis_version":analysis["engine_version"] if analysis else None,
           "input_format":a.input_format,"output_format":a.output_format,"chunk_bytes":CHUNK,"artifacts":ds,"artifact_root":artifact_root(ds)}
        validate_private(m);private=canonical(m)
        b={"protocol":PROTOCOL,"version":VERSION,"purpose":"integrity_evidence_not_release_approval","evidence_id":evidence_id,
           "signer_id":sha(KEY_DOMAIN+pub).hex(),"private_commitment":sha(COMMIT_DOMAIN+private).hex(),"scope":scope}
        envelope={"body":b,"signature":key.sign(SIG_DOMAIN+canonical(b)).hex()};validate_public(envelope)
        exclusive(stage/"private-manifest.json",private)
        exclusive(stage/"public-envelope.json",canonical(envelope))
        # Self-check with independent verifier before commit; key is outside the bundle.
        trusted=Path(tmp)/"selfcheck.pub";exclusive(trusted,pub)
        verify_private(stage,trusted,a.contract,a.policy,a.planner,a.source,a.destination,a.spec,evidence_id)
        new_dir(dest);stage.rename(dest)
    return {"status":"signed_evidence_created_not_release_approval","evidence_id":evidence_id,"scope":scope}
def hmac_compare(a,b):
    import hmac
    return hmac.compare_digest(a,b)

def prove(a):
    body,m=open_private(a.bundle,a.trusted_key,a.expected_id);d=descriptor(m,a.artifact_id)
    integer(a.index,0,d["chunk_count"]-1)
    actual,leaves=describe(a.file,d["role"],d["table"],retain=True)
    require(actual==d,"artifact_digest_mismatch")
    return {"protocol":PROTOCOL,"evidence_id":body["evidence_id"],"artifact_id":d["id"],"index":a.index,"siblings":proof(leaves,a.index)}
def replay(a):
    body,m=verify_private(a.bundle,a.trusted_key,a.contract,a.policy,a.planner,a.source,a.destination,a.spec,a.expected_id)
    a.input_format=m["input_format"];a.output_format=m["output_format"]
    require(canonical(runtime_manifest())==safe_file(Path(a.bundle)/"runtime-manifest.json",MAX_JSON).read_bytes(),"runtime_manifest_mismatch")
    release,analysis=replay_reports(a)
    bind_reports(m["artifacts"],release,analysis)
    require(encode_report(release)==safe_file(Path(a.bundle)/"release-report.json",MAX_JSON).read_bytes(),"release_replay_mismatch")
    if analysis is not None:require(encode_report(analysis)==safe_file(Path(a.bundle)/"analysis-report.json",MAX_JSON).read_bytes(),"analysis_replay_mismatch")
    verify_private(a.bundle,a.trusted_key,a.contract,a.policy,a.planner,a.source,a.destination,a.spec,a.expected_id)
    return {"status":"semantic_replay_completed_not_release_approval","evidence_id":body["evidence_id"],"scope":body["scope"]}
def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    k=sub.add_parser("keygen");k.add_argument("--key-dir",required=True)
    for cmd in ("create","replay"):
        x=sub.add_parser(cmd)
        for n in ("bundle","planner","contract","policy","key","source","destination"):x.add_argument("--"+n,required=True)
        x.add_argument("--spec")
        if cmd=="create":
            x.add_argument("--signing-key",required=True)
            x.add_argument("--input-format",choices=("arrow","parquet"),required=True);x.add_argument("--output-format",choices=("arrow","parquet"),required=True)
        else:x.add_argument("--trusted-key",required=True);x.add_argument("--expected-id")
    x=sub.add_parser("prove-chunk")
    for n in ("bundle","trusted-key","artifact-id","file"):x.add_argument("--"+n,required=True)
    x.add_argument("--index",type=int,required=True);x.add_argument("--expected-id")
    a=p.parse_args()
    try:
        r=keygen(a.key_dir) if a.command=="keygen" else create(a) if a.command=="create" else replay(a) if a.command=="replay" else prove(a)
        # Proof stdout is exact canonical wire bytes, no newline. Redirect privately.
        if a.command=="prove-chunk":sys.stdout.buffer.write(canonical(r))
        else:print(json.dumps(r,sort_keys=True))
        return 0
    except Rejected as e:print(json.dumps({"error":str(e)}),file=sys.stderr)
    except Exception:print('{"error":"evidence_operation_failed"}',file=sys.stderr)
    return 2
if __name__=="__main__":raise SystemExit(main())
