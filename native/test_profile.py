"""Independent end-to-end checks including partial streams and batch remapping."""
import itertools,struct,subprocess,tempfile
from pathlib import Path
from unittest.mock import patch
from fractions import Fraction as F
from collections import Counter
import pyarrow as pa
import pyarrow.parquet as pq
from native.risk_adapter import profile,Rejected
import native.risk_adapter as adapter

binary=Path(__file__).resolve().parent/"target/release/cohortfold-risk"
def need(b):
    if not b:raise ValueError("unexpected result")
def reject(path):
    try:profile(path,binary,fields)
    except Rejected:return
    raise ValueError("accepted invalid input")

fields={"age":"integer","group":"text"}
with tempfile.TemporaryDirectory() as dirname:
    base=Path(dirname)
    rows=[(i%131-50,["東京","Ö","م","ο","南","", "A\x00B","O\u0308"][i%8]) for i in range(271009)]
    rows[-2:]=[(800,"other")]*2
    values=pa.table(dict(group=[s for _,s in rows],age=[a for a,_ in rows]))
    freq=Counter(rows)
    for suffix in ["arrow","parquet"]:
        path=base/("sample."+suffix)
        if suffix=="parquet":pq.write_table(values,path,row_group_size=9555)
        else:
            with pa.ipc.new_file(str(path),values.schema) as w:w.write_table(values,max_chunksize=4211)
        for threads in (1,2,4):
            result=profile(path,binary,fields,threads)
            need(result["min_k"]==2 and result["classes"]==len(freq) and F(result["below_k"])==F(2,len(rows)))
            need(F(result["mean_risk"])==F(len(freq),len(rows)) and result["singletons"]=="0")
    invalid=base/"bad.parquet"
    link=base/"link.parquet"
    link.symlink_to(path)
    reject(link)
    for table in [values.slice(0,0),values.select(["group"]),pa.table({"age":[1,None],"group":["a","b"]})]:
        pq.write_table(table,invalid)
        reject(invalid)
    original=adapter.reader
    def changed(*args,**kwargs):
        changed.count+=1
        if changed.count==2:pq.write_table(values.slice(1),path)
        return original(*args,**kwargs)
    changed.count=0
    with patch.object(adapter,"reader",changed):reject(path)
valid=struct.pack("<4sIIIII",b"CFR1",1,1,1,0,0)
bad=[valid[:i] for i in range(len(valid))]+[valid+b"x",b"xxx"+valid[3:],valid[:-1]+b"1",
    struct.pack("<4sIII",b"CFR1",1,1,10_000_001),struct.pack("<4sIII",b"CFR1",0,1,1)]
for blob in bad:
    p=subprocess.run([binary],input=blob,capture_output=True,timeout=5)
    need(p.returncode==2 and not p.stdout and p.stderr==b"invalid input or resource limit\n")
print("PASS 6 analytical cases, 5 file controls and",len(bad),"wire rejections")
