"""Additional full-scale trials, independent processes, sequential launch."""
from pathlib import Path
import argparse
import json
import statistics
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[2]


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    results=[]
    reference=json.loads((ROOT/"benchmarks/hardening/stress.json").read_bytes())["runs"][2]
    for i in range(3):
        cmd=[sys.executable,str(Path(__file__).with_name("stress.py")),"--child","flat","10000000"]
        record=json.loads(subprocess.check_output(cmd,timeout=600))
        if any(record[k]!=reference[k] for k in ("rows","table_rows","input_bytes","output_bytes","output_sha256")):
            raise ValueError("repeat mismatch")
        results.append(record)
        print(i+1,record["transform_with_replay_ns"],record["second_verify_ns"],record["peak_rss_kib"],flush=True)
    summary={}
    for key in ("transform_with_replay_ns","second_verify_ns","peak_rss_kib"):
        samples=[r[key] for r in results]
        summary[key]=dict(minimum=min(samples),maximum=max(samples),median=statistics.median(samples))
    with args.out.open("x") as f:
        json.dump(dict(trials=results,summary=summary),f,indent=2);f.write("\n")


if __name__=="__main__":main()
