"""Independent Node verification of a native snapshot with 20,000 synthetic IDs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from zeroleak_vault import Vault,commit,MAX_MAP
from zeroleak_release.transform import pseudonym

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--report",type=Path)
    args=ap.parse_args()
    phrase="test only 🔒 secret phrase"
    key=os.urandom(32)
    checks=[]
    def check(name,ok):
        assert ok,name
        checks.append(name)
    with tempfile.TemporaryDirectory() as d:
        base=Path(d)
        def write(name,data):
            path=base/name
            commit(path,data)
            return path
        def verify(path,p,k=None,ok=True):
            r=subprocess.run(["node","scripts/verify-vault.mjs",path,p]+([k] if k else []),
                             capture_output=True,timeout=30)
            assert (r.returncode==0)==ok
            assert all(s not in r.stdout+r.stderr for s in (phrase.encode(),key,b"Z8-CANARY"))
            if ok:return json.loads(r.stdout)
            return r.stdout==b"" and json.loads(r.stderr)=={"status":"rejected"}
        c=Path("examples/contract.json").read_text()
        s=Path("examples/policy.json").read_text()
        data=Vault(c,s,[],None)
        for i in range(MAX_MAP):
            value="Z8-CANARY-東京-"+str(i)
            t=pseudonym(key,"synthetic_orders","synthetic_release_a","customer",value)
            data.rows.append(["customer",t,value])
        b=data.save(phrase,"target/release/zeroleak")
        vault=write("sample",b);p=write("pass",phrase.encode());k=write("key",key)
        result=verify(vault,p,k)
        check("all token values recomputed",result["token_values_checked"]==MAX_MAP)
        check("matching SHA-256",result["snapshot_sha256"]==hashlib.sha256(b).hexdigest())
        check("unkeyed envelope only",verify(vault,p)["token_values_checked"]==0)
        check("wrong token key",verify(vault,p,write("bad-key",os.urandom(32)),False))
        check("wrong passphrase",verify(vault,write("bad-pass",b"invalid credentials example"),ok=False))
        check("truncated file",verify(write("short",b[:-1]),p,ok=False))
        check("changed body",verify(write("changed",b[:190]+bytes([b[190]^1])+b[191:]),p,ok=False))
        data.rows[0][2]="Z8-CANARY-changed"
        mismatch=write("mismatch",data.save(phrase,"target/release/zeroleak"))
        check("authenticated semantic mismatch rejected with key",verify(mismatch,p,k,False))
        check("envelope-only verification boundary explicit",verify(mismatch,p)["token_values_checked"]==0)
    report=dict(checks=len(checks),passed=checks,synthetic_entries=MAX_MAP,bytes=len(b))
    print(json.dumps(report,indent=2))
    if args.report:args.report.write_text(json.dumps(report,indent=2)+"\n")
if __name__=="__main__":main()
