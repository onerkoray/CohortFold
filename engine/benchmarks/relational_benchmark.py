"""Reproducible end-to-end synthetic multi-table release, Linux process RSS."""
import argparse,json,os,platform,subprocess,tempfile,time
from pathlib import Path
import pyarrow as pa
from zeroleak_release.formats import writer,EXT,BATCH

ROOT=Path(__file__).resolve().parents[1]
def gen(path,fmt,customers,orders):
    schema=pa.schema([("customer_id",pa.string()),("email",pa.string()),("age",pa.int64()),("token",pa.string())])
    with writer(path/("customers"+EXT[fmt]),fmt,schema) as write:
        for start in range(0,customers,BATCH):
            ids=range(start,min(customers,start+BATCH))
            write(pa.RecordBatch.from_arrays([pa.array([f"customer-{i}" for i in ids]),pa.array([f"synthetic{i}@example.test" for i in ids]),pa.array([18+i%70 for i in ids],pa.int64()),pa.array(["not-a-real-secret"]*len(ids))],schema=schema))
    schema=pa.schema([("order_id",pa.int64()),("customer_id",pa.string()),("total_cents",pa.int64())])
    with writer(path/("orders"+EXT[fmt]),fmt,schema) as write:
        for start in range(0,orders,BATCH):
            ids=range(start,min(orders,start+BATCH))
            write(pa.RecordBatch.from_arrays([pa.array(ids,pa.int64()),pa.array([f"customer-{i%customers}" for i in ids]),pa.array([100+i%5000 for i in ids],pa.int64())],schema=schema))
def trial(args):
    with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
        t=time.perf_counter()
        p=subprocess.Popen(args,stdout=out,stderr=err)
        _,status,u=os.wait4(p.pid,0);p.returncode=os.waitstatus_to_exitcode(status)
        seconds=time.perf_counter()-t
        if p.returncode:
            err.seek(0);raise RuntimeError(err.read().decode())
        out.seek(0);return json.load(out),{"seconds":round(seconds,4),"cpu_seconds":round(u.ru_utime+u.ru_stime,4),"peak_rss_kib":u.ru_maxrss}
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--orders",type=int,nargs="+",default=[100000,1000000]);ap.add_argument("--formats",nargs="+",choices=EXT,default=["parquet","arrow"]);ap.add_argument("--output",default="benchmarks/relational-results.json");a=ap.parse_args()
    assert platform.system()=="Linux" and all(0<n<=1000000 for n in a.orders)
    r={"protocol":"relational-release-v1","engine":"0.3.0-preview.1","platform":{"os":platform.system(),"arch":platform.machine(),"cpus":os.cpu_count(),"pyarrow":pa.__version__},"method":"one trial per scenario; separate transform (including independent replay, SQLite index and both file hashes) and explicit verify process; generation excluded; cache not flushed; no real records; fixed synthetic key for benchmark alone","scenarios":[]}
    for fmt in a.formats:
        outfmt="arrow" if fmt=="parquet" else "parquet"
        for n in a.orders:
            with tempfile.TemporaryDirectory() as tmp:
                base=Path(tmp);src=base/"source";src.mkdir();dst=base/"release";key=base/"key";key.write_bytes(bytes(range(32)));key.chmod(0o600)
                customers=max(1,n//10);gen(src,fmt,customers,n)
                args=["--planner",str(ROOT/"target/release/zeroleak"),"--contract",str(ROOT/"examples/contract.json"),"--policy",str(ROOT/"examples/policy.json"),"--key",str(key),"--source",str(src),"--destination",str(dst),"--input-format",fmt,"--output-format",outfmt]
                cmd=[os.sys.executable,"-m","zeroleak_release"]
                report,t=trial(cmd+["transform"]+args);assert report["rows"]=={"customers":customers,"orders":n}
                # Preserve a completed transform measurement even if the extra timed replay is interrupted.
                partial={"input":fmt,"output":outfmt,"customers":customers,"orders":n,
                         "transform_and_verify":t,"standalone_verify":"pending",
                         "rows_per_second":round((n+customers)/t["seconds"],1)}
                r["scenarios"].append(partial)
                Path(a.output).write_text(json.dumps(r,indent=2)+"\n")
                check,v=trial(cmd+["verify"]+args);assert report==check
                r["scenarios"].pop()
                s={"input":fmt,"output":outfmt,"customers":customers,"orders":n,"input_bytes":sum(p.stat().st_size for p in src.iterdir()),"output_bytes":sum(p.stat().st_size for p in dst.iterdir()),"transform_and_verify":t,"standalone_verify":v,"rows_per_second":round((n+customers)/t["seconds"],1)}
                r["scenarios"].append(s);Path(a.output).write_text(json.dumps(r,indent=2)+"\n");print(s,flush=True)
if __name__=="__main__":main()
