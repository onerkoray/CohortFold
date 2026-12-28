"""Generate private, replayable synthetic release directories on demand."""
import argparse
from argparse import Namespace
import json
import os
from pathlib import Path
import shutil
import pyarrow as pa
import pyarrow.parquet as pq
from zeroleak_release.__main__ import run as release

ROOT=Path(__file__).resolve().parents[2]
DEFAULT=dict(size=120,widths=[12,9,15,8],shift=4,drift=2,seed=17,k=5,reuse=False)


def cohort(params,j):
    n=params["size"]
    start=j*params["shift"]
    ids=list(range(start,start+n))
    ages=[20+(i*37+params["seed"])%60+j*params["drift"]*(1+i%3) for i in ids]
    amounts=[100+(i*79+params["seed"]*13+j*31)%5000 for i in ids]
    return ids,ages,amounts


def generate(directory,params,planner):
    directory=Path(directory)
    directory.mkdir(mode=0o700)
    shutil.copyfile(ROOT/"examples/contract.json",directory/"contract.json")
    spec=json.loads((ROOT/"examples/analysis-spec.json").read_text())
    spec.pop("search")
    spec["risk_profiles"][0]["min_k"]=params["k"]
    (directory/"spec.json").write_text(json.dumps(spec))
    manifest=dict(schema_version=1,stable_source_pk=True,max_change_per_wave=3*params["drift"],contract="contract.json",spec="spec.json",waves=[])
    key=directory/"release.key"
    key.write_bytes(os.urandom(32));key.chmod(0o600)
    for j,width in enumerate(params["widths"]):
        tag="wave"+str(j+1)
        src=directory/(tag+"-input");src.mkdir()
        dst=directory/(tag+"-output")
        pp=directory/(tag+".json")
        p=json.loads((ROOT/"examples/policy.json").read_text())
        p["rules"]["customers.age"]["width"]=width
        p["release_id"]="wave_shared" if params["reuse"] else "wave_"+str(j+1)
        pp.write_text(json.dumps(p))
        ids,ages,amounts=cohort(params,j)
        subjects=[f"HISTORY-CANARY-{i}" for i in ids]
        tables={"customers":pa.table(dict(customer_id=subjects,age=ages,email=["x@example.invalid"]*len(ids),token=["secret-fixture"]*len(ids))),
                "orders":pa.table(dict(order_id=ids,customer_id=subjects,total_cents=amounts))}
        inf,outf=("parquet","arrow") if j%2==0 else ("arrow","parquet")
        for name,t in tables.items():
            if j%2:
                t=t.take(list(reversed(range(t.num_rows))))
            file=src/(name+"."+inf)
            if inf=="parquet":
                pq.write_table(t,file,row_group_size=53)
            else:
                with pa.ipc.new_file(str(file),t.schema) as writer:
                    writer.write_table(t,max_chunksize=37)
        release(Namespace(command="transform",planner=planner,contract=directory/"contract.json",
                          policy=pp,key=key,source=src,destination=dst,input_format=inf,output_format=outf))
        manifest["waves"].append(dict(date=f"2026-{j+1:02d}-01",policy=pp.name,key=key.name,
                                      source=src.name,destination=dst.name,input_format=inf,output_format=outf))
    path=directory/"history.json"
    path.write_text(json.dumps(manifest,indent=2)+"\n")
    return path


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--directory",required=True);ap.add_argument("--planner",required=True)
    args=ap.parse_args()
    generate(args.directory,DEFAULT,args.planner)
