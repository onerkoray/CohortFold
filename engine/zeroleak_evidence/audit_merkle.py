"""Verifier-only Merkle implementation: recursive split, not producer stack."""
import hashlib
from .protocol import (CHUNK,CHUNK_DOMAIN,FILE_NODE,FILE_EMPTY,ARTIFACT_DOMAIN,
                       BUNDLE_NODE,BUNDLE_EMPTY,canonical,safe_file,require,MAX_FILE,hexstr)
def digest(b):return hashlib.sha256(b).digest()
def root(xs,node,empty):
    if not xs:return digest(empty)
    if len(xs)==1:return xs[0]
    # largest power of two strictly less than size, independently computed
    k=1
    while k*2<len(xs):k*=2
    return digest(node+root(xs[:k],node,empty)+root(xs[k:],node,empty))
def file_check(path,d):
    p=safe_file(path);require(p.stat().st_size==d["bytes"],"artifact_size_mismatch")
    raw=hashlib.sha256();leaves=[];size=0
    with p.open("rb") as f:
        for block in iter(lambda:f.read(CHUNK),b""):
            i=len(leaves);size+=len(block);require(size<=MAX_FILE,"file_limit")
            raw.update(block)
            leaves.append(digest(CHUNK_DOMAIN+i.to_bytes(8,"big")+len(block).to_bytes(8,"big")+block))
    require(size==d["bytes"] and len(leaves)==d["chunk_count"] and raw.hexdigest()==d["sha256"],"artifact_digest_mismatch")
    require(root(leaves,FILE_NODE,FILE_EMPTY).hex()==d["merkle_root"],"artifact_merkle_mismatch")
def bundle_root(ds):
    return root([digest(ARTIFACT_DOMAIN+canonical(d)) for d in ds],BUNDLE_NODE,BUNDLE_EMPTY).hex()
def inclusion(block,index,total,siblings):
    """Derive sibling orientation from signed index/count; reject short/long path."""
    require(0<=index<total,"chunk_index")
    it=iter(siblings)
    leaf=digest(CHUNK_DOMAIN+index.to_bytes(8,"big")+len(block).to_bytes(8,"big")+block)
    def walk(i,n):
        if n==1:return leaf
        k=1
        while k*2<n:k*=2
        if i<k:
            left=walk(i,k);right=next(it,None)
        else:
            right=walk(i-k,n-k);left=next(it,None)
        require(left is not None and right is not None,"short_proof")
        return digest(FILE_NODE+left+right)
    got=walk(index,total)
    require(next(it,None) is None,"long_proof")
    return got.hex()
