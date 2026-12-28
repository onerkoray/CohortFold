"""End-to-end synthetic demonstration; ephemeral keys and files, no publication."""
import json
from pathlib import Path
import tempfile
import subprocess
import sys
import shutil
ROOT=Path(__file__).resolve().parents[1]
def call(module,cmd,args):
    return subprocess.run([sys.executable,"-m",module,cmd]+args,cwd=ROOT,check=True,capture_output=True).stdout
def main():
    planner=ROOT/"target"/"release"/("zeroleak.exe" if sys.platform=="win32" else "zeroleak")
    with tempfile.TemporaryDirectory() as tmp:
        b=Path(tmp);src=b/"source";dst=b/"output";key=b/"token.key";sign=b/"sign";e=b/"bundle"
        subprocess.run([sys.executable,str(ROOT/"scripts/generate_release_demo.py"),str(src),"--format","parquet"],check=True,capture_output=True)
        common=["--planner",str(planner),"--contract",str(ROOT/"examples/contract.json"),"--policy",str(ROOT/"examples/policy.json"),"--source",str(src),"--destination",str(dst)]
        secret=["--key",str(key)];fmt=["--input-format","parquet","--output-format","arrow"];spec=["--spec",str(ROOT/"examples/analysis-spec.json")]
        call("zeroleak_release","keygen",[str(key)]);call("zeroleak_release","transform",common+secret+fmt)
        call("zeroleak_evidence","keygen",["--key-dir",str(sign)])
        call("zeroleak_evidence","create",common+secret+fmt+spec+["--signing-key",str(sign/"signing.key"),"--bundle",str(e)])
        pin=["--trusted-key",str(sign/"signing.pub")];bundle=["--bundle",str(e)]
        pub=call("zeroleak_evidence.verify_cli","public",pin+["--envelope",str(e/"public-envelope.json")])
        priv=call("zeroleak_evidence.verify_cli","private",pin+bundle+common+spec)
        sem=call("zeroleak_evidence","replay",pin+bundle+common+secret+spec)
        p=call("zeroleak_evidence","prove-chunk",pin+bundle+["--artifact-id","planner","--file",str(planner),"--index","0"])
        (b/"proof").write_bytes(p)
        with planner.open("rb") as f:(b/"chunk").write_bytes(f.read(1048576))
        chunk=call("zeroleak_evidence.verify_cli","chunk",pin+bundle+["--proof",str(b/"proof"),"--chunk",str(b/"chunk")])
        for report in (pub,priv,sem,chunk):print(json.loads(report)["status"])
        if shutil.which("node"):
            subprocess.run(["node",str(ROOT/"scripts/verify-evidence.mjs"),"private"]+pin+bundle+common+spec,check=True,capture_output=True)
            print("PASS: independent Node.js private verifier")
        try:import jsonschema
        except ImportError:print("SKIP: optional jsonschema unavailable")
        else:
            for s,f in (("public",e/"public-envelope.json"),("private",e/"private-manifest.json"),("proof",b/"proof")):
                schema=json.loads((ROOT/f"schemas/evidence-{s}-v1.schema.json").read_text())
                jsonschema.Draft202012Validator.check_schema(schema);jsonschema.validate(json.loads(f.read_bytes()),schema)
                print("PASS: schema",s)
if __name__=="__main__":main()
