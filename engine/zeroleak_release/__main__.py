"""Local transactional directory release and independently replayable verification."""
import argparse
import json
import os
from pathlib import Path
import tempfile
import sys
from .control import validated, read_key, create_key, read_json, same_json
from .formats import reader, writer, table_path, require, Rejected, EXT
from .transform import output_schema, apply
from .verify import verify, hashes

def report(plan, counts, inp, out, in_fmt, out_fmt):
    return {"schema_version":1,"engine_version":plan["engine_version"],
            "status":"transformed_and_verified_not_release_approval",
            "contract_digest":plan["contract_digest"],"policy_digest":plan["policy_digest"],
            "input_format":in_fmt,"output_format":out_fmt,"rows":counts,
            "private_input_sha256":inp,"private_output_sha256":out,
            "limitations":["Private report; counts and digests can be sensitive.",
                           "Pseudonymization is not anonymization; no privacy risk or utility decision.",
                           "Verification uses keyed-digest relational indexes and independent value replay."]}

def run(a):
    if a.command=="keygen":
        create_key(a.key);return {"status":"key_created"}
    # Parent directory and inputs must be trusted; not a hostile-filesystem sandbox.
    c,p,plan=validated(a.planner,a.contract,a.policy)
    key=read_key(a.key)
    require(not any(Path(x).is_symlink() for x in (a.source,a.destination)), "directory_link")
    src=Path(a.source).resolve(); dst=Path(a.destination).resolve()
    require(src.is_dir() and src!=dst and src not in dst.parents and dst not in src.parents,"input_output_overlap")
    before=hashes(c,src,a.input_format)
    if a.command=="verify":
        require(dst.is_dir(),"missing_output")
        expected_names={t+EXT[a.output_format] for t in c["tables"]}|{"private-manifest.json"}
        require({f.name for f in dst.iterdir()}==expected_names,"unexpected_output_files")
        initial_output=hashes(c,dst,a.output_format)
        with tempfile.TemporaryDirectory(prefix="zeroleak-index-") as tmp:
            counts=verify(c,p,key,src,dst,a.input_format,a.output_format,Path(tmp)/"audit.sqlite")
        after=hashes(c,dst,a.output_format)
        require(initial_output==after,"output_changed")
        result=report(plan,counts,before,after,a.input_format,a.output_format)
        require(same_json(read_json(dst/"private-manifest.json"),result),"manifest_mismatch")
        require(before==hashes(c,src,a.input_format) and after==hashes(c,dst,a.output_format),"files_changed")
        require(read_key(a.key)==key,"key_changed")
        return result
    require(not dst.exists() and not dst.is_symlink() and dst.parent.is_dir(),"destination_exists_or_parent_missing")
    # Staging and output share the same filesystem. No successful report until rename.
    with tempfile.TemporaryDirectory(prefix=".zeroleak-stage-",dir=dst.parent) as tmp:
        stage=Path(tmp)/"release";stage.mkdir(mode=0o700)
        for table,t in sorted(c["tables"].items()):
            with reader(table_path(src,table,a.input_format),a.input_format,t["columns"]) as (schema,batches):
                schema=output_schema(schema,table,p["rules"])
                with writer(table_path(stage,table,a.output_format),a.output_format,schema) as write:
                    for b in batches:
                        out=apply(b,schema,table,c,p,key)
                        write(out)
        counts=verify(c,p,key,src,stage,a.input_format,a.output_format,Path(tmp)/"audit.sqlite")
        require(before==hashes(c,src,a.input_format),"input_changed")
        result=report(plan,counts,before,hashes(c,stage,a.output_format),a.input_format,a.output_format)
        (stage/"private-manifest.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
        require(not dst.exists() and not dst.is_symlink(),"destination_exists")
        require(read_key(a.key)==key,"key_changed")
        stage.rename(dst)
    return result

def main():
    ap=argparse.ArgumentParser(description="ZeroLeak local release adapter; private outputs")
    sub=ap.add_subparsers(dest="command",required=True)
    k=sub.add_parser("keygen");k.add_argument("key")
    for cmd in ("transform","verify"):
        x=sub.add_parser(cmd)
        for param in ("planner","contract","policy","key","source","destination"):
            x.add_argument("--"+param,required=True)
        x.add_argument("--input-format",choices=EXT,required=True)
        x.add_argument("--output-format",choices=EXT,required=True)
    a=ap.parse_args()
    try:
        result=run(a)
        print(json.dumps(result,sort_keys=True))
    except Rejected as e:
        print(json.dumps({"error":str(e)}),file=sys.stderr);return 2
    except Exception:
        # PyArrow/OS/SQL diagnostic text can contain private values or names.
        print('{"error":"release_operation_failed"}',file=sys.stderr);return 2
    return 0
if __name__=="__main__":
    raise SystemExit(main())
