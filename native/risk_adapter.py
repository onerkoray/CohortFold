"""Two-pass Arrow/Parquet adapter. The compact wire stream never contains source values."""
import argparse,hashlib,json,struct,subprocess
from fractions import Fraction as F
from pathlib import Path
from array import array
import sys
import pyarrow as pa
import pyarrow.compute as pc
from zeroleak_release.formats import reader,require,Rejected

def profile(path,binary,fields,threads=1,k=5):
    require(len(fields)==2 and 1<=k<=100000 and 1<=threads<=8 and sys.byteorder=="little","arguments")
    fmt=path.suffix[1:]
    require(fmt in ("arrow","parquet"),"format")
    cols={name:dict(nullable=False,data_type=t) for name,t in fields.items()}
    maps=[{},{}]
    def scan(sink=None):
        digest=hashlib.sha256()
        n=0
        budget=0
        with reader(path,fmt,cols) as (_,batches):
            for b in batches:
                n+=b.num_rows
                out=array("I",[0])*(2*b.num_rows)
                require(out.itemsize==4,"architecture")
                for j,name in enumerate(fields):
                    col=pc.dictionary_encode(b.column(name))
                    mapping=maps[j]
                    labels=[]
                    for item in col.dictionary:
                        value=item.as_py()
                        if value not in mapping:
                            require(sink is None and len(mapping)<100000,"domain")
                            budget+=len(value.encode("utf-8")) if isinstance(value,str) else 8
                            require(budget<=32*1024**2,"byte_budget")
                            mapping[value]=len(mapping)
                        labels.append(mapping[value])
                    ids=pc.take(pa.array(labels,type=pa.uint32()),col.indices)
                    packed=array("I")
                    if len(ids):packed.frombytes(ids.buffers()[1].slice(4*ids.offset,4*len(ids)))
                    out[j::2]=packed
                digest.update(out)
                if sink is not None:sink.write(out)
        return n,digest.digest()
    before=scan()
    n=before[0]
    require(n>0,"empty")
    with subprocess.Popen([str(binary.resolve()),"--threads",str(threads)],stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as child:
        try:
            child.stdin.write(struct.pack("<4sIII",b"CFR1",len(maps[0]),len(maps[1]),n))
            require(scan(child.stdin)==before,"input_changed")
            child.stdin.close()
            raw=child.stdout.read(102401)
            require(len(raw)<=102400 and child.wait(timeout=60)==0,"native")
        except BaseException:
            child.kill()
            raise
    result=json.loads(raw)
    bins=result["bins"]
    pairs=list(zip(bins[::2],bins[1::2],strict=True))
    require(result["rows"]==n and pairs and all(type(x)is int and x>0 for x in bins)
            and sum(size*c for size,c in pairs)==n and list(dict(pairs))==sorted(bins[::2]),"result")
    classes=sum(bins[1::2])
    return dict(rows=n,classes=classes,min_k=bins[0],below_k=str(F(sum(s*c for s,c in pairs if s<k),n)),
        singletons=str(F(dict(pairs).get(1,0),n)),mean_risk=str(F(classes,n)),max_risk=str(F(1,bins[0])))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("path",type=Path)
    p.add_argument("--binary",type=Path,default=Path(__file__).resolve().parent/"target/release/cohortfold-risk")
    p.add_argument("--fields",nargs=2,required=True,metavar="COLUMN=TYPE")
    p.add_argument("--threads",type=int,default=1)
    p.add_argument("--k",type=int,default=5)
    args=p.parse_args()
    try:
        fields=dict(x.rsplit("=",1) for x in args.fields)
        print(json.dumps(profile(args.path,args.binary,fields,args.threads,args.k),sort_keys=True))
    except (OSError,ValueError,Rejected,KeyError,TypeError,subprocess.SubprocessError,pa.ArrowException):
        raise SystemExit("Input rejected or native processing unavailable")
