"""Synthetic, deterministic cross-runtime evidence fixture, with a public test seed."""
import sys
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from zeroleak_evidence.protocol import *
from zeroleak_evidence.merkle import describe, artifact_root, proof

def make(root):
    root.mkdir(parents=True,exist_ok=True)
    private=Ed25519PrivateKey.from_private_bytes(bytes(range(32)))  # test-only seed
    pub=private.public_key().public_bytes_raw()
    (root/"test.pub").write_bytes(pub)
    ds=[]
    for role in ("contract","policy","planner","release_report","release_manifest","runtime_manifest","source","output"):
        p=root/"artifact"
        p.write_bytes((b"synthetic planner"+b"0"*(CHUNK-17)+b"middle"+b"0"*(CHUNK-6)+b"tail") if role=="planner" else role.encode())
        tab="synthetic" if role in ("source","output") else None
        d,leaves=describe(p,role,tab,retain=True);ds.append(d)
        if role=="planner":
            block=p.read_bytes()[2*CHUNK:]
            (root/"chunk").write_bytes(block)
            evidence_id=sha(b"synthetic portable vector").hex()
            (root/"proof.json").write_bytes(canonical({"protocol":PROTOCOL,"evidence_id":evidence_id,"artifact_id":"planner","index":2,"siblings":proof(leaves,2)}))
        p.unlink()
    ds.sort(key=lambda d:d["id"])
    m={"protocol":PROTOCOL,"version":VERSION,"evidence_id":evidence_id,"opening_nonce":sha(b"public test nonce").hex(),
       "scope":"release_replayed","planner_version":"0.3.0-preview.1","analysis_version":None,
       "input_format":"parquet","output_format":"arrow","chunk_bytes":CHUNK,"artifacts":ds,"artifact_root":artifact_root(ds)}
    validate_private(m);raw=canonical(m);(root/"manifest.json").write_bytes(raw)
    b={"protocol":PROTOCOL,"version":VERSION,"purpose":"integrity_evidence_not_release_approval",
       "evidence_id":evidence_id,"signer_id":sha(KEY_DOMAIN+pub).hex(),"private_commitment":sha(COMMIT_DOMAIN+raw).hex(),"scope":m["scope"]}
    v={"body":b,"signature":private.sign(SIG_DOMAIN+canonical(b)).hex()};validate_public(v)
    (root/"envelope.json").write_bytes(canonical(v))

if __name__=="__main__":make(Path(sys.argv[1]))
