# Modified 2026-12-28 for the standalone software distribution.
"""Linux process-isolated streaming release test. No external records or services."""
from argparse import ArgumentParser, Namespace
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

ROOT=Path(__file__).resolve().parents[2]
STEP=8192
CANARY="SYNTHETIC_ONLY_REMOVE_ME_11"


def check(condition):
    if not condition:
        raise ValueError("stress invariant failed")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def flat(src,n):
    import pyarrow as pa
    import pyarrow.parquet as pq
    # Local copy of the original synthetic test schema.
    COLUMNS=dict(age="integer",segment="text",event="integer")
    CONTRACT=dict(schema_version=1,dataset_id="benchmark_projection",
                  tables={"units":dict(columns={k:dict(data_type=t,nullable=False,
                  sensitivity="public" if k=="event" else "quasi_identifier")
                  for k,t in COLUMNS.items()},primary_key=[])},relations={})
    from copy import deepcopy
    c=deepcopy(CONTRACT)
    cols=c["tables"]["units"]["columns"]
    cols.pop("segment")
    cols["secret"]=dict(sensitivity="secret",data_type="text",nullable=False)
    data=pa.table(dict(age=[i%128-32 for i in range(STEP)],event=list(range(STEP)),secret=[CANARY]*STEP))
    with pq.ParquetWriter(src/"units.parquet",data.schema,compression="zstd") as w:
        for i in range(0,n,STEP):
            w.write_table(data.slice(0,min(n-i,STEP)))
    return c,dict(schema_version=1,policy_id="stress",release_id="synthetic",
                  rules={"units.age":dict(kind="bucket",width=5),"units.event":dict(kind="keep"),
                         "units.secret":dict(kind="drop")}),{"units":n}


def relational(src,n):
    import pyarrow as pa
    import pyarrow.parquet as pq
    users=n//5
    for table,size in (("customers",users),("orders",n)):
        writer=None
        try:
            for i in range(0,size,STEP):
                ids=range(i,min(i+STEP,size))
                keys=["client-"+str(j%users) for j in ids]
                if table=="customers":
                    block=pa.table(dict(customer_id=keys,email=[CANARY]*len(ids),
                                        age=[j%90 for j in ids],token=[CANARY]*len(ids)))
                else:
                    block=pa.table(dict(customer_id=keys,order_id=list(ids),total_cents=[42]*len(ids)))
                if writer is None:
                    writer=pq.ParquetWriter(src/(table+".parquet"),block.schema,compression="zstd")
                writer.write_table(block)
        finally:
            if writer is not None:writer.close()
    return tuple(json.loads((ROOT/"examples"/(x+".json")).read_text()) for x in ("contract","policy"))+(
        dict(customers=users,orders=n),)


def run(kind,n,planner):
    import resource
    import pyarrow as pa
    from zeroleak_release.__main__ import run as release
    from zeroleak_release.control import create_key
    from zeroleak_release.formats import MAX_ROWS, Rejected
    with TemporaryDirectory() as d:
        base=Path(d)
        src=base/"source";src.mkdir()
        dest=base/"release"
        c,p,expected=(flat if kind=="flat" else relational)(src,n)
        cp,pp,key=[base/name for name in ("contract","policy","key")]
        cp.write_text(json.dumps(c))
        p["contract_digest"]=json.loads(subprocess.check_output([planner,"validate",cp]))["contract_digest"]
        pp.write_text(json.dumps(p))
        create_key(key)
        args=Namespace(command="transform",source=src,destination=dest,contract=cp,
                       policy=pp,planner=planner,key=key,input_format="parquet",output_format="arrow")
        t=perf_counter_ns()
        try:
            result=release(args)
        except Rejected as e:
            check(n==MAX_ROWS+1 and str(e)=="parquet_metadata_limit" and not dest.exists())
            check(not list(base.glob(".zeroleak-stage-*")))
            return dict(rows=n,kind=kind,rejected=str(e),clean=True)
        elapsed=perf_counter_ns()-t
        check(result["rows"]==expected and n<=MAX_ROWS)
        args.command="verify"
        t=perf_counter_ns()
        check(release(args)==result)
        verify=perf_counter_ns()-t
        for name,count in expected.items():
            path=dest/(name+".arrow")
            seen=0
            with pa.OSFile(str(path),"rb") as f:
                reader=pa.ipc.open_file(f)
                check(not ({"token","secret"} & set(reader.schema.names)))
                for i in range(reader.num_record_batches):
                    b=reader.get_batch(i)
                    check(0<b.num_rows<=STEP)
                    if kind=="flat":
                        check(b.column("event").equals(pa.array(range(b.num_rows))))
                        check(b.column("age").equals(pa.array([(j%128-32)//5*5 for j in range(b.num_rows)])))
                    seen+=b.num_rows
            check(seen==count)
            with path.open("rb") as f:
                tail=b""
                while chunk:=f.read(1024**2):
                    check(CANARY.encode() not in tail+chunk)
                    tail=chunk[-len(CANARY):]
        info=dict(kind=kind,rows=sum(expected.values()),table_rows=expected,transform_with_replay_ns=elapsed,
                  second_verify_ns=verify,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  input_bytes=sum(f.stat().st_size for f in src.glob("*.parquet")),
                  output_bytes=sum(f.stat().st_size for f in dest.glob("*.arrow")))
        if kind=="flat":info["output_sha256"]=digest(dest/"units.arrow")
        return info


def main():
    ap=ArgumentParser()
    ap.add_argument("--planner",default=str(ROOT/"target/release/zeroleak"))
    ap.add_argument("--child",nargs=2)
    ap.add_argument("--full",action="store_true")
    ap.add_argument("--out",type=Path)
    a=ap.parse_args()
    if a.child:
        print(json.dumps(run(a.child[0],int(a.child[1]),a.planner)))
        return
    check(sys.platform=="linux")
    cases=[("flat",100003),("relational",10000)]
    if a.full:
        cases=[("flat",x) for x in (100003,1000000,10000000,10000001,1000000)]+[("relational",100000)]
    runs=[]
    for kind,n in cases:
        cmd=[sys.executable,__file__,"--planner",a.planner,"--child",kind,str(n)]
        result=json.loads(subprocess.check_output(cmd,timeout=900))
        print(result,flush=True)
        runs.append(result)
    if a.full:
        check(runs[1]["output_sha256"]==runs[4]["output_sha256"])
    if a.out:
        import pyarrow
        payload=dict(profile="full" if a.full else "smoke",platform=[platform.system(),platform.machine()],
                     python=platform.python_version(),pyarrow=pyarrow.__version__,planner_sha256=digest(Path(a.planner)),runs=runs)
        with a.out.open("x") as f:json.dump(payload,f,indent=2);f.write("\n")


if __name__=="__main__":
    main()
