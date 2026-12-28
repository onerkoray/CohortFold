"""Producer: streaming file hashing and stack-based Merkle roots."""
import hashlib
from .protocol import (CHUNK,CHUNK_DOMAIN,FILE_NODE,FILE_EMPTY,ARTIFACT_DOMAIN,
                       BUNDLE_NODE,BUNDLE_EMPTY,sha,u64,canonical,safe_file,require,role_id,MAX_FILE)

class Accumulator:
    def __init__(self,node,empty):
        self.node=node;self.empty=empty;self.stack=[];self.count=0
    def add(self,h):
        n=self.count
        while n&1:
            h=sha(self.node+self.stack.pop()+h);n>>=1
        self.stack.append(h);self.count+=1
    def root(self):
        if not self.stack:return sha(self.empty)
        result=self.stack[-1]
        for x in reversed(self.stack[:-1]):result=sha(self.node+x+result)
        return result
def chunk_leaf(index,b):return sha(CHUNK_DOMAIN+u64(index)+u64(len(b))+b)
def describe(path,role,table=None,retain=False):
    p=safe_file(path);initial=p.stat().st_size
    h=hashlib.sha256();tree=Accumulator(FILE_NODE,FILE_EMPTY);size=0;leaves=[]
    with p.open("rb") as f:
        while True:
            b=f.read(CHUNK)
            if not b:break
            size+=len(b);require(size<=MAX_FILE,"file_limit")
            h.update(b);leaf=chunk_leaf(tree.count,b);tree.add(leaf)
            if retain:leaves.append(leaf)
    require(size==initial and p.stat().st_size==initial,"file_changed")
    d={"id":role_id(role,table),"role":role,"table":table,"bytes":size,"sha256":h.hexdigest(),
       "chunk_count":tree.count,"merkle_root":tree.root().hex()}
    return (d,leaves) if retain else d
def artifact_root(ds):
    tree=Accumulator(BUNDLE_NODE,BUNDLE_EMPTY)
    for d in ds:tree.add(sha(ARTIFACT_DOMAIN+canonical(d)))
    return tree.root().hex()
def proof(leaves,index):
    """Return siblings from leaf to root, RFC9162 tree split; no direction flags."""
    def calc(xs):
        if len(xs)==1:return xs[0]
        k=1<<((len(xs)-1).bit_length()-1)
        return sha(FILE_NODE+calc(xs[:k])+calc(xs[k:]))
    def walk(xs,i):
        if len(xs)==1:return []
        k=1<<((len(xs)-1).bit_length()-1)
        if i<k:return walk(xs[:k],i)+[calc(xs[k:])]
        return walk(xs[k:],i-k)+[calc(xs[:k])]
    require(0<=index<len(leaves),"chunk_index")
    return [x.hex() for x in walk(leaves,index)]
