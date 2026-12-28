"""Synthetic v1 integration and envelope controls. Run from project root."""
import argparse
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

import pyarrow as pa
import pyarrow.parquet as pq
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from zeroleak_vault import (Vault, commit, seal, unseal, derive, password, read_private,
                            LIMIT, ATTACHMENT, MAX_MAP)
from zeroleak_release.formats import Rejected
from zeroleak_release.transform import pseudonym

P="testing-only 🗝 中文 123456"
N="new credential for synthetic fixtures"
CLI="target/release/zeroleak"
C=Path("examples/contract.json").read_text()
S=Path("examples/policy.json").read_text()
checks=[]


def check(name,ok):
    assert ok,name
    checks.append(name)
    print("PASS",name,flush=True)


def reject(name,fn,errors=(Rejected,ValueError,InvalidTag,OSError)):
    try:
        fn()
    except errors:
        check(name,True)
    else:
        raise AssertionError(name)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--report",type=Path)
    args=ap.parse_args()
    kat=AESGCM(bytes(32)).encrypt(bytes(12),bytes(16),None)
    check("AES-256-GCM known answer",kat.hex()=="cea7403d4d606b6e074ec5d3baf39d18d0d1c8a799996bf0265b98b5d48ab919")
    check("HMAC-SHA256 RFC 4231 case 1",hmac.digest(bytes([11])*20,b"Hi There","sha256").hex()=="b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7")
    check("PBKDF2 reference comparison",derive(P,bytes(16))==hashlib.pbkdf2_hmac("sha256",P.encode(),bytes(16),600000,32))
    for name,s in [("short","a"*15),("oversize","a"*1025),("blank"," "*16),("newline",P+"\n"),("null",P+"\0")]:
        reject("passphrase "+name,lambda:password(s))
    doc=Vault(C,S,[],base64.b64encode(b"private sentinel").decode())
    a=doc.save(P,CLI)
    b=doc.save(P,CLI)
    check("fresh IDs salts nonces and encrypted bodies",all(a[i:j]!=b[i:j] for i,j in [(8,24),(28,44),(44,56),(56,68),(68,116),(116,None)]))
    check("no cleartext sentinel or passphrase",all(x not in a for x in [b"synthetic_orders",b"private sentinel",P.encode(),b"customer_id",doc.attachment.encode()]))
    pin=hashlib.sha256(a).hexdigest()
    check("pinned full round trip",Vault.load(a,P,CLI,pin).attachment==doc.attachment)
    reject("wrong credentials",lambda:unseal(a,N),(InvalidTag,))
    reject("stale snapshot pin",lambda:unseal(b,P,pin))
    for label,i in [("magic",0),("ID",9),("revision",27),("salt",33),("wrap nonce",50),("payload nonce",60),("wrapped secret",75),("wrapper tag",115),("ciphertext",120),("payload tag",-1)]:
        x=bytearray(a);x[i]^=4
        reject("modified "+label,lambda:unseal(bytes(x),P))
    for n in [0,7,67,68,115,116,132,133,len(a)-1]:
        reject("truncation to "+str(n),lambda:unseal(a[:n],P))
    reject("trailing data",lambda:unseal(a+b"x",P))
    reject("cross-snapshot wrapper",lambda:unseal(a[:68]+b[68:116]+a[116:],P))
    reject("cross-snapshot body",lambda:unseal(a[:116]+b[116:],P))
    reject("oversize before KDF",lambda:unseal(bytes(LIMIT+1),P))
    reject("revision overflow",lambda:seal(b"x",P,bytes(16),4294967296))
    reject("noncanonical attachment",lambda:Vault(C,S,[],"AB==").validate(CLI))
    reject("attachment too large",lambda:Vault(C,S,[],base64.b64encode(bytes(ATTACHMENT+1)).decode()).validate(CLI))
    reject("malformed authenticated project",lambda:Vault.load(seal(b'["{}","{}",[],null]',P),P,CLI))
    reject("malformed authenticated payload",lambda:Vault.load(seal(b'[]',P),P,CLI))
    reject("stale contract digest",lambda:Vault(C.replace("synthetic_orders","other"),S,[],None).save(P,CLI))
    reject("row cap",lambda:Vault(C,S,[[]]*(MAX_MAP+1),None).validate(CLI))
    with tempfile.TemporaryDirectory() as td:
        d=Path(td)
        key=os.urandom(32)
        values=["Αθήνα","東京","Москва","🧪","é","e\u0301"," 007 "]
        tables={"customers":pa.table({"customer_id":values,"age":list(range(7)),"email":["x"]*7,"token":["y"]*7}),
                "orders":pa.table({"order_id":list(range(14)),"customer_id":values*2,"total_cents":list(range(14))})}
        for table,t in tables.items():
            pq.write_table(t,d/(table+".parquet"))
            with pa.ipc.new_file(str(d/(table+".arrow")),t.schema) as w:
                w.write_table(t)
        fields=["customers.customer_id","orders.customer_id"]
        reject("mapping opt-in required",lambda:doc.index(CLI,d,"arrow",fields,key))
        reject("reject redact field",lambda:doc.index(CLI,d,"arrow",["customers.email"],key,consent=True))
        reject("reject dropped field",lambda:doc.index(CLI,d,"parquet",["customers.token"],key,consent=True))
        doc.index(CLI,d,"parquet",fields,key,consent=True)
        twin=Vault(C,S,[],None)
        twin.index(CLI,d,"arrow",fields,key,consent=True)
        check("Arrow Parquet identical ordered mappings",twin.rows==doc.rows)
        check("foreign keys deduplicated across tables",len(doc.rows)==7)
        check("release token parity",all(t==pseudonym(key,"synthetic_orders","synthetic_release_a",n,v) for n,t,v in doc.rows))
        check("UTF-8 exact values and distinct normalization",len(set(t for n,t,v in doc.rows))==7 and all(doc.lookup(n,t,consent=True)==v for n,t,v in doc.rows))
        n,t,v=doc.rows[0]
        reject("wrong namespace",lambda:doc.lookup("other",t,consent=True))
        reject("reveal opt-in required",lambda:doc.lookup(n,t))
        reject("unknown token",lambda:doc.lookup(n,"zl1_"+"0"*64,consent=True))
        reject("wrong key for extension",lambda:doc.index(CLI,d,"arrow",fields,os.urandom(32),consent=True))
        reject("duplicate entries",lambda:Vault(C,S,doc.rows*2,None).validate(CLI))
        reject("namespace outside policy",lambda:Vault(C,S,[["other",t,v]],None).validate(CLI))
        reject("empty value",lambda:Vault(C,S,[[n,t,""]],None).validate(CLI))
        reject("oversized value",lambda:Vault(C,S,[[n,t,"X"*4097]],None).validate(CLI))
        x=doc.save(P,CLI)
        y=Vault.load(x,P,CLI).save(N,CLI)
        check("new revision same identity",x[8:24]==y[8:24] and int.from_bytes(y[24:28],"big")==2)
        check("rotation retains mappings",Vault.load(y,N,CLI).rows==doc.rows)
        reject("old passphrase fails on rotated copy",lambda:unseal(y,P))
        check("historical backup still opens",Vault.load(x,P,CLI).rows==doc.rows)
        reject("old token key reused",lambda:doc.retokenize(CLI,key,consent=True))
        reject("token rotation consent",lambda:doc.retokenize(CLI,os.urandom(32)))
        doc.retokenize(CLI,os.urandom(32),consent=True)
        check("token rotation changes all IDs",not set(r[1] for r in doc.rows)&set(r[1] for r in twin.rows))
        reject("old token retired",lambda:doc.lookup(n,t,consent=True))
        commit(d/"pass",P.encode());commit(d/"next",N.encode());commit(d/"key",key)
        commit(d/"token",t.encode());commit(d/"private",b"private sentinel")
        reject("no overwrite",lambda:commit(d/"pass",b"bad"))
        if os.name=="posix":
            check("private creation mode",(d/"pass").stat().st_mode&0o777==0o600)
            (d/"link").symlink_to(d/"pass")
            reject("symlink input",lambda:read_private(d/"link"))
            reject("symlink destination",lambda:commit(d/"link",b"bad"))
            (d/"pass").chmod(0o644)
            reject("public credentials",lambda:read_private(d/"pass",1024,True))
            (d/"pass").chmod(0o600)
        def run(op,*args,success=True,phrase="pass"):
            cmd=[sys.executable,"-m","zeroleak_vault",op]
            if op!="keygen":cmd+=["--planner",CLI,"--pass-file",d/phrase]
            r=subprocess.run(cmd+list(args),capture_output=True,timeout=20)
            check("CLI "+op+(" accepted" if success else " rejected"),(r.returncode==0)==success and
                  all(s not in r.stdout+r.stderr for s in (P.encode(),N.encode(),key,v.encode(),b"private sentinel")))
        run("keygen","--out",d/"key2")
        run("create","--out",d/"a","--contract","examples/contract.json","--policy","examples/policy.json","--attachment",d/"private")
        run("index","--vault",d/"a","--out",d/"b","--source",d,"--format","parquet","--field",fields[0],"--token-key",d/"key","--allow-reversible")
        run("rotate","--vault",d/"b","--out",d/"c","--new-pass-file",d/"next")
        run("verify","--vault",d/"c",success=False)
        run("verify","--vault",d/"c",phrase="next")
        run("reveal","--vault",d/"b","--namespace",n,"--token-file",d/"token","--out",d/"value","--allow-plaintext")
        check("selective exact output",(d/"value").read_bytes()==v.encode())
        run("extract","--vault",d/"a","--out",d/"file","--allow-plaintext")
        check("restored file",(d/"file").read_bytes()==b"private sentinel")
        run("restore","--vault",d/"a","--out",d/"project","--allow-plaintext")
        check("restored exact project",(d/"project/contract.json").read_text()==C and (d/"project/policy.json").read_text()==S)
        run("rekey-tokens","--vault",d/"b","--out",d/"rekey","--token-key",d/"key2","--allow-reversible")
        run("retire","--vault",d/"b","--out",d/"empty")
        run("reveal","--vault",d/"empty","--namespace",n,"--token-file",d/"token","--out",d/"leak","--allow-plaintext",success=False)
        check("no output on rejection",not (d/"leak").exists())
    trials=[]
    for size in [1024,1048576,4194304]:
        raw=os.urandom(size)
        timings=[]
        for _ in range(5):
            start=time.perf_counter();blob=seal(raw,P);middle=time.perf_counter()
            recovered=unseal(blob,P)[0];end=time.perf_counter()
            assert raw==recovered
            timings.append([round((middle-start)*1000,2),round((end-middle)*1000,2)])
        trials.append(dict(bytes=size,trials_ms=timings,median_ms=list(map(statistics.median,zip(*timings)))))
    result=dict(checks=len(checks),passed=checks,roundtrips=15,columns=["seal_ms","open_ms"],trials=trials)
    if args.report:args.report.write_text(json.dumps(result,indent=2)+"\n")
    print(len(checks),"PASS")
if __name__=="__main__": main()
