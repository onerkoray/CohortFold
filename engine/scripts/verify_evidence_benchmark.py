"""Independent benchmark artifact checks (stdlib only, no producer imports)."""
import hashlib,json,random,statistics
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
r=json.loads((ROOT/"benchmarks/evidence-results.json").read_text());assert len(r["files"])==3 and len(r["integration"])==2
chunk=1048576
def h(x):return hashlib.sha256(x).digest()
def d(x):return ("ZeroLeak/evidence/v1/"+x+"\0").encode()
def tree(xs):
    if len(xs)==1:return xs[0]
    k=2**((len(xs)-1).bit_length()-1)
    return h(d("file-node")+tree(xs[:k])+tree(xs[k:]))
def leaf(i,v):return h(d("chunk")+i.to_bytes(8,"big")+len(v).to_bytes(8,"big")+v)
def depth(i,n):
    if n==1:return 0
    k=2**((n-1).bit_length()-1)
    return 1+(depth(i,k) if i<k else depth(i-k,n-k))
pattern=random.Random(3405).randbytes(chunk)
for f in r["files"]:
    n=f["mib_plus_partial"];assert f["bytes"]==n*chunk+7 and f["chunk_count"]==n+1
    xs=[leaf(i,i.to_bytes(8,"big")+pattern[8:]) for i in range(n)]+[leaf(n,b"partial")]
    assert tree(xs).hex()==f["root"]
    for p in f["proof_info"]["paths"]:
        assert p["proof_nodes"]==depth(p["index"],n+1)
    assert len(f["produce"])==len(f["verify"])==len(f["proof_generation_and_membership"])==3
    for k,v in [("produce","producer_median_mib_s"),("verify","verifier_median_mib_s")]:
        assert abs(n/statistics.median(x["seconds"] for x in f[k])-f[v])<1e-8
assert {x["customers"]+x["orders"] for x in r["integration"]}=={300,6000}
assert all(x["public_envelope_bytes"]==555 for x in r["integration"])
print("PASS: 3 independently regenerated synthetic Merkle roots, 6 proof depths, 18 hashing timing trials, 2 integration sizes")
