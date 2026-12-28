"""Native Phase 4 against exact Studio synthetic profile using independent Arrow sources."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import sys
import time
from fractions import Fraction
import pyarrow as pa
import pyarrow.parquet as pq

ROOT=Path(__file__).resolve().parents[2]
def studio(op,data):
    if not isinstance(data,str):data=json.dumps(data)
    p=subprocess.run(["node","tests/studio/runner.mjs",op],input=data,text=True,capture_output=True,cwd=ROOT,check=True)
    return json.loads(p.stdout)
def source(p):
    ages=[]
    for i in range(p["customers"]):
        s=p["seed"]
        if p["scenario"]=="balanced":a=18+(i*37+s)%70
        elif p["scenario"]=="clustered":a=[24,36,49,61][(i+s)%4]+(i//4*7+s)%9-4
        else:a=18+(i*i*7+i*13+s)%70
        ages.append(a)
    orders=[{"customer":(i+p["seed"])%p["customers"],"total":100+(i*79+p["seed"]*13)%5000} for i in range(p["customers"]*3)]
    return ages,orders
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--report",type=Path);ap.add_argument("--fixture",type=Path);args=ap.parse_args()
    sets=[
        {"scenario":"balanced","customers":140,"seed":101,"minK":5,"maxLossBp":4500,"widths":[2,5,10,15,20,30],"weights":[1,2,1,2]},
        {"scenario":"clustered","customers":210,"seed":77,"minK":8,"maxLossBp":3000,"widths":[3,5,7,10,20,40],"weights":[1,4,2,1]},
        {"scenario":"sparse","customers":70,"seed":19,"minK":10,"maxLossBp":1500,"widths":[2,4,8,12,24,60],"weights":[2,1,2,4]},
        {"scenario":"balanced","customers":70,"seed":2026,"minK":100,"maxLossBp":10000,"widths":[2,5,10,15,20,30],"weights":[1,2,1,2]},
    ]
    comparisons=0;runs=[]
    for i,p in enumerate(sets):
        ages,orders=source(p);js=studio("rows",p);assert js=={"ages":ages,"orders":orders}
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp);src=base/"source";src.mkdir();key=base/"token.key";key.write_bytes(bytes(range(32)));key.chmod(0o600)
            ids=[f"synthetic-{j}" for j in range(len(ages))]
            pq.write_table(pa.table({"customer_id":pa.array(ids),"email":pa.array([f"synthetic{j}@example.invalid" for j in range(len(ages))]),"age":pa.array(ages,pa.int64()),"token":pa.array(["synthetic-only"]*len(ages))}),src/"customers.parquet")
            pq.write_table(pa.table({"order_id":pa.array(range(len(orders)),pa.int64()),"customer_id":pa.array([ids[o["customer"]] for o in orders]),"total_cents":pa.array([o["total"] for o in orders],pa.int64())}),src/"orders.parquet")
            spec=json.loads((ROOT/"examples/analysis-spec.json").read_text());spec["risk_profiles"][0]["min_k"]=p["minK"];spec["search"]["axes"][0]["widths"]=p["widths"];spec["search"]["max_utility_loss"]=f"{p['maxLossBp']/10000:.4f}"
            for q,w in zip(spec["workload"],p["weights"]):q["weight"]=w
            sp=base/"spec.json";sp.write_text(json.dumps(spec))
            cmd=[sys.executable,"-m","zeroleak_analysis","optimize","--planner",str(ROOT/"target/release/zeroleak"),"--contract",str(ROOT/"examples/contract.json"),"--policy",str(ROOT/"examples/policy.json"),"--key",str(key),"--source",str(src),"--spec",str(sp),"--input-format","parquet"]
            start=time.perf_counter();n=json.loads(subprocess.run(cmd,cwd=ROOT,capture_output=True,check=True).stdout);elapsed=time.perf_counter()-start
            start=time.perf_counter();s=studio("simulate",p);studio_elapsed=time.perf_counter()-start
            assert n["objective_order"]==s["objective_order"];assert n["pareto_frontier"]==s["pareto_frontier"];assert n["feasible_count"]==s["feasible_count"]
            assert len(n["candidates"])==len(s["candidates"])==len(p["widths"])
            for nc,sc in zip(n["candidates"],s["candidates"]):
                assert nc["id"]==sc["id"];assert nc["objective_exact"]==sc["objective_exact"],(nc["id"],nc["objective_exact"],sc["objective_exact"])
                na=nc["assessment"];assert na["status"]==sc["status"];assert na["constraint_violations"]==sc["reason"]
                assert na["risks"][0]["target"]["min_k"]==sc["min_k"]
                for q,qq in zip(na["utility"]["queries"],sc["query_losses"]):
                    assert q["id"]==qq["id"] and abs(q["loss"]-qq["loss"])<1e-12
                comparisons+=1
            inspected=studio("inspect",json.dumps(n));assert inspected["pareto_frontier"]==n["pareto_frontier"];assert inspected["feasible_count"]==n["feasible_count"]
            if i==0 and args.fixture:args.fixture.write_text(json.dumps(n,indent=2,sort_keys=True)+"\n")
            runs.append({"params":p,"exact_candidate_pairs":len(p["widths"]),"rows":len(ages)+len(orders),"feasible":s["feasible_count"],"frontier":s["pareto_frontier"],"native_seconds":round(elapsed,4),"studio_node_cli_seconds":round(studio_elapsed,4)})
            print("PASS",p["scenario"],len(p["widths"]),s["feasible_count"],s["pareto_frontier"],flush=True)
    result={"native_version":"0.4.0-preview.1","studio_profile":"zeroleak-studio-simulation-v1","cohorts":len(sets),"exact_candidate_pairs":comparisons,
            "native_report_inspections":len(sets),"generator_matches":len(sets),"runs":runs,
            "method":"Actual native Arrow/Parquet optimizer on independently generated synthetic cohorts. Compare exact objective vectors, feasibility, constraint reasons, minimum k, approximate per-query loss, frontier and generator rows. Timing descriptive only: native transform/replay vs bounded synthetic Node simulation CLI."}
    if args.report:args.report.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
