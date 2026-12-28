#!/usr/bin/env python3
"""Reproduce bounded streaming benchmark; Linux wait4 per-process RSS, private synthetic files."""
import argparse
import json
import os
import platform
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

HEADER = b"order_id,email,note,region\n"
def generate(path, fmt, rows):
    with path.open("wb") as f:
        if fmt == "csv":
            f.write(HEADER)
        for i in range(rows):
            # Reserved .test domain and explicitly fictitious content, not a real dataset.
            email = f"synthetic-{i:08d}@example.test"
            note = "synthetic order record for bounded streaming benchmark revision" + str(i % 100)
            if fmt == "csv":
                f.write(f"ORD_{i:09d},{email},{note},region_{i%8}\n".encode())
            else:
                f.write((json.dumps({"order_id":f"ORD_{i:09d}","email":email,"note":note,"region":f"region_{i%8}"},separators=(",",":"))+"\n").encode())
    return path.stat().st_size

def run(exe, fmt, path, rows, size):
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        t = time.perf_counter()
        proc = subprocess.Popen([str(exe), "scan", fmt, str(path)], stdout=stdout, stderr=stderr)
        _, status, usage = os.wait4(proc.pid, 0)
        proc.returncode = os.waitstatus_to_exitcode(status)
        elapsed = time.perf_counter() - t
        if proc.returncode:
            raise RuntimeError("scanner rejected synthetic benchmark")
        stdout.seek(0)
        result=json.load(stdout)
        assert result["rows"] == rows and result["input_bytes"] == size
        assert result["value_cells"] == rows*4
        assert result["candidates"]["email"]["pattern"] == rows
        return {"seconds":round(elapsed,6),"cpu_seconds":round(usage.ru_utime+usage.ru_stime,6),
                "peak_rss_kib":usage.ru_maxrss,"mib_per_second":round(size/(1024*1024)/elapsed,4),
                "rows_per_second":round(rows/elapsed,1)}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--exe",default="target/release/zeroleak")
    ap.add_argument("--rows", nargs="+", type=int, default=[100_000,1_000_000])
    ap.add_argument("--formats",nargs="+",choices=["csv","jsonl"],default=["csv","jsonl"])
    ap.add_argument("--repeats",type=int,default=3)
    ap.add_argument("--output",default="benchmarks/stream-results.json")
    a=ap.parse_args()
    if platform.system()!="Linux":
        raise SystemExit("RSS units and wait4 protocol require Linux")
    if a.repeats<1 or any(n<1 or n>5_000_000 for n in a.rows):
        raise SystemExit("unsupported benchmark size")
    exe=Path(a.exe).resolve()
    out={"protocol":"stream-benchmark-v1","platform":{"os":platform.system(),"arch":platform.machine(),
        "logical_cpus":os.cpu_count()},"engine_version":subprocess.check_output([str(exe),"--version"],text=True).strip(),
        "workload":"Synthetic 4-field rows; one reserved .test address per row; no actual records.",
        "measurement":"Cold process for each trial; filesystem cache not cleared; scanner initialization included; wall/CPU time and wait4 peak RSS; generation excluded.",
        "scenarios":[]}
    with tempfile.TemporaryDirectory() as t:
        for fmt in a.formats:
            for n in a.rows:
                path=Path(t)/f"synthetic.{fmt}"
                size=generate(path,fmt,n)
                trials=[]
                for i in range(a.repeats):
                    trials.append(run(exe,fmt,path,n,size))
                    print(f"{fmt} {n} trial {i+1}: {trials[-1]}",flush=True)
                out["scenarios"].append({"format":fmt,"rows":n,"bytes":size,"trials":trials,
                    "median_seconds":statistics.median(x["seconds"] for x in trials),
                    "median_mib_per_second":statistics.median(x["mib_per_second"] for x in trials),
                    "median_rows_per_second":statistics.median(x["rows_per_second"] for x in trials),
                    "max_peak_rss_kib":max(x["peak_rss_kib"] for x in trials)})
                path.unlink()
                Path(a.output).write_text(json.dumps(out,indent=2)+"\n")
if __name__=="__main__":
    main()
