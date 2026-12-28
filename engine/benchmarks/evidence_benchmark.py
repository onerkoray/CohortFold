"""Deterministic byte-tree scaling and full signed-evidence integration benchmarks."""
import argparse
import json
import os
import platform
import random
import subprocess
import tempfile
import time
from pathlib import Path
from statistics import median
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from zeroleak_evidence.protocol import CHUNK,canonical
from zeroleak_evidence.merkle import describe,proof
from zeroleak_evidence.audit_merkle import file_check,inclusion

ROOT=Path(__file__).resolve().parents[1]
EXE=ROOT/"target/release/zeroleak"
def trial(cmd):
    with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
        start=time.perf_counter();p=subprocess.Popen(cmd,stdout=out,stderr=err)
        _,status,u=os.wait4(p.pid,0);p.returncode=os.waitstatus_to_exitcode(status);elapsed=time.perf_counter()-start
        if p.returncode:err.seek(0);raise RuntimeError(err.read().decode())
        out.seek(0);return out.read(),{"seconds":round(elapsed,5),"cpu_seconds":round(u.ru_utime+u.ru_stime,5),"peak_rss_kib":u.ru_maxrss}
def worker(a):
    p=Path(a.file)
    if a.worker=="produce":print(json.dumps(describe(p,"planner"),sort_keys=True))
    elif a.worker=="verify":
        d=json.loads(Path(a.descriptor).read_text());file_check(p,d);print("PASS")
    else:
        d,leaves=describe(p,"planner",retain=True)
        info=[]
        for index in (0,len(leaves)-1):
            s=proof(leaves,index)
            with p.open("rb") as f:f.seek(index*CHUNK);block=f.read(CHUNK)
            assert inclusion(block,index,len(leaves),[bytes.fromhex(x) for x in s])==d["merkle_root"]
            info.append({"index":index,"proof_nodes":len(s),"block_bytes":len(block)})
        print(json.dumps({"chunk_count":len(leaves),"paths":info}))
def main():
    p=argparse.ArgumentParser();p.add_argument("--worker",choices=("produce","verify","proof"));p.add_argument("--file");p.add_argument("--descriptor");p.add_argument("--sizes",nargs="+",type=int,default=[1,64,512]);p.add_argument("--repeats",type=int,default=3);p.add_argument("--output",default="benchmarks/evidence-results.json")
    a=p.parse_args()
    if a.worker:return worker(a)
    assert platform.system()=="Linux" and all(1<=x<=1024 for x in a.sizes) and 1<=a.repeats<=5
    result={"protocol":"evidence-benchmark-v1","version":"0.5.0-preview.1","platform":{"os":platform.system(),"arch":platform.machine(),"cpus":os.cpu_count()},"method":"per-operation fresh Python subprocess, generation excluded; wait4 RSS; cache not flushed; full file byte hashing + Merkle, independent recursive verify; proof generation rereads whole file and verifies first and final chunks; process RSS can include parent pre-exec watermark; concurrent local tests/cache affect time; synthetic data only.","files":[],"integration":[]}
    cmd=[os.sys.executable,"-m","benchmarks.evidence_benchmark"]
    for n in a.sizes:
        with tempfile.TemporaryDirectory() as t:
            base=Path(t);f=base/"data";d=base/"descriptor.json"
            pattern=random.Random(3405).randbytes(CHUNK)
            with f.open("wb") as out:
                for i in range(n):out.write(i.to_bytes(8,"big")+pattern[8:])
                out.write(b"partial")
            produces=[];verifies=[];proofs=[];desc=None;proof_info=None
            for _ in range(a.repeats):
                b,x=trial(cmd+["--worker","produce","--file",str(f)]);value=json.loads(b);produces.append(x)
                assert desc is None or desc==value;desc=value;d.write_text(json.dumps(desc))
                b,x=trial(cmd+["--worker","verify","--file",str(f),"--descriptor",str(d)]);assert b.strip()==b"PASS";verifies.append(x)
                b,x=trial(cmd+["--worker","proof","--file",str(f)]);proof_info=json.loads(b);proofs.append(x)
            s={"mib_plus_partial":n,"bytes":desc["bytes"],"chunk_count":desc["chunk_count"],"root":desc["merkle_root"],"produce":produces,"verify":verifies,"proof_generation_and_membership":proofs,"proof_info":proof_info,
               "producer_median_mib_s":n/median(x["seconds"] for x in produces),"verifier_median_mib_s":n/median(x["seconds"] for x in verifies)}
            result["files"].append(s);Path(a.output).write_text(json.dumps(result,indent=2)+"\n");print(n,s["producer_median_mib_s"],s["verifier_median_mib_s"],flush=True)
    # RFC-compliant library microbenchmark excludes key generation; no secret retained.
    key=Ed25519PrivateKey.generate();pub=key.public_key();message=b"synthetic evidence signature benchmark";loops=1000
    s=time.perf_counter();sigs=[key.sign(message) for _ in range(loops)];sign=time.perf_counter()-s
    s=time.perf_counter()
    for sig in sigs:pub.verify(sig,message)
    verify=time.perf_counter()-s
    result["ed25519"]={"iterations":loops,"sign_per_second":loops/sign,"verify_per_second":loops/verify}
    from benchmarks.privacy_utility_benchmark import fixture
    for n in (100,2000):
        with tempfile.TemporaryDirectory() as t:
            base=Path(t);_,c,p,s,k,src=fixture(base,n,101);dst=base/"release";bundle=base/"evidence";sign=base/"sign"
            common=["--planner",str(EXE),"--contract",str(c),"--policy",str(p),"--source",str(src),"--destination",str(dst)]
            secret=["--key",str(k)];formats=["--input-format","parquet","--output-format","arrow"];spec=["--spec",str(s)]
            _,rt=trial([os.sys.executable,"-m","zeroleak_release","transform"]+common+secret+formats)
            trial([os.sys.executable,"-m","zeroleak_evidence","keygen","--key-dir",str(sign)])
            _,ct=trial([os.sys.executable,"-m","zeroleak_evidence","create","--bundle",str(bundle),"--signing-key",str(sign/"signing.key")]+common+secret+formats+spec)
            trusted=["--trusted-key",str(sign/"signing.pub")]
            _,pt=trial([os.sys.executable,"-m","zeroleak_evidence.verify_cli","public","--envelope",str(bundle/"public-envelope.json")]+trusted)
            _,vt=trial([os.sys.executable,"-m","zeroleak_evidence.verify_cli","private","--bundle",str(bundle)]+trusted+common+spec)
            _,st=trial([os.sys.executable,"-m","zeroleak_evidence","replay","--bundle",str(bundle)]+trusted+common+secret+spec)
            r={"customers":n,"orders":2*n,"transform":rt,"create_with_replay":ct,"public_verify":pt,"private_byte_verify":vt,"semantic_replay":st,"public_envelope_bytes":(bundle/"public-envelope.json").stat().st_size,"private_bundle_bytes":sum(f.stat().st_size for f in bundle.iterdir())}
            result["integration"].append(r);Path(a.output).write_text(json.dumps(result,indent=2)+"\n");print("integration",n,r,flush=True)
    Path(a.output).write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
