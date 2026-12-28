"""Synthetic multi-region risk/utility finite grid and conditional guessing simulation."""
import argparse,copy,json,math,os,platform,random,subprocess,tempfile,time
from pathlib import Path
from collections import Counter
from fractions import Fraction as F
import pyarrow as pa
from zeroleak_release.formats import writer
ROOT=Path(__file__).resolve().parents[1]
EXE=ROOT/"target/release/zeroleak"
def fixture(base,n,seed):
    c=json.loads((ROOT/"examples/contract.json").read_text());p=json.loads((ROOT/"examples/policy.json").read_text())
    c["dataset_id"]="synthetic_privacy_workload"
    c["tables"]["customers"]["columns"].update({
        "income_band":{"data_type":"integer","nullable":False,"sensitivity":"quasi_identifier"},
        "region":{"data_type":"text","nullable":False,"sensitivity":"public"},
        "segment":{"data_type":"text","nullable":False,"sensitivity":"public"},
        "score":{"data_type":"integer","nullable":False,"sensitivity":"public"}})
    p["rules"].update({"customers.income_band":{"kind":"bucket","width":5},**{"customers."+n:{"kind":"keep"} for n in ["region","segment","score"]}})
    cp=base/"contract.json";pp=base/"policy.json";sp=base/"spec.json"
    cp.write_text(json.dumps(c))
    p["contract_digest"]=json.loads(subprocess.check_output([str(EXE),"validate",str(cp)]))["contract_digest"];pp.write_text(json.dumps(p))
    profile={"table":"customers","qi":["age","income_band","region"],"min_k":2,"min_l":2,"max_t":"0.70"}
    spec={"schema_version":1,"risk_profiles":[dict(profile,id="categorical",sensitive="segment",distance="categorical"),dict(profile,id="ordered",sensitive="score",distance="ordered")],
          "workload":[{"id":"count","table":"customers","op":"count","group_by":[],"weight":1},
                      {"id":"avg_age","table":"customers","op":"mean","measure":"customers.age","group_by":[],"weight":2},
                      {"id":"avg_income","table":"customers","op":"mean","measure":"customers.income_band","group_by":[],"weight":2},
                      {"id":"region_total","table":"orders","relation":"order_customer","op":"sum","measure":"orders.total_cents","group_by":["customers.region"],"weight":2},
                      {"id":"age_total","table":"orders","relation":"order_customer","op":"sum","measure":"orders.total_cents","group_by":["customers.age"],"weight":3},
                      {"id":"income_hist","table":"customers","op":"count","group_by":["customers.income_band"],"weight":2}],
          "search":{"axes":[{"field":"customers.age","widths":[5,10,20,40]},{"field":"customers.income_band","widths":[5,10,20]}],"max_utility_loss":"0.75"}}
    sp.write_text(json.dumps(spec))
    rng=random.Random(seed)
    regions=["east_asia","south_asia","southern_africa","europe","latin_america","north_america"]
    rows=[]
    # Every regional age/income combination gets varied individuals and segments.
    for i in range(n):
        age=rng.randrange(20,80);income=rng.randrange(20,80);region=regions[i%len(regions)]
        rows.append((i,age,income,region,["segment_a","segment_b","segment_c"][(i+rng.randrange(3))%3],rng.randrange(5)*10))
    customers=pa.table({"customer_id":[f"synthetic_{i}" for i,_,_,_,_,_ in rows],"email":[f"test{i}@example.test" for i,_,_,_,_,_ in rows],"age":[a for _,a,_,_,_,_ in rows],"income_band":[v for _,_,v,_,_,_ in rows],"region":[r for _,_,_,r,_,_ in rows],"segment":[s for _,_,_,_,s,_ in rows],"score":[s for _,_,_,_,_,s in rows],"token":["not-a-real-secret"]*n})
    orders=pa.table({"order_id":list(range(n*2)),"customer_id":[f"synthetic_{i//2}" for i in range(n*2)],"total_cents":[rng.randrange(100,50000) for i in range(n*2)]})
    src=base/"source";src.mkdir()
    for t,tab in [("customers",customers),("orders",orders)]:
        with writer(src/(t+".parquet"),"parquet",tab.schema) as write:
            for b in tab.to_batches(max_chunksize=8192):write(b)
    key=base/"key";key.write_bytes(bytes(range(32)));key.chmod(0o600)
    return rows,cp,pp,sp,key,src

def measure(cmd):
    with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
        t=time.perf_counter();p=subprocess.Popen(cmd,stdout=out,stderr=err)
        _,status,u=os.wait4(p.pid,0);p.returncode=os.waitstatus_to_exitcode(status)
        seconds=time.perf_counter()-t
        if p.returncode:err.seek(0);raise RuntimeError(err.read().decode())
        out.seek(0);return json.load(out),{"seconds":round(seconds,4),"cpu_seconds":round(u.ru_utime+u.ru_stime,4),"peak_rss_kib":u.ru_maxrss}

def synthetic_guessing(rows,age_width,income_width,seed,trials=20000):
    # Only generated records. Known membership and exact released QIs; uniform random draw inside equivalence class.
    groups={}
    for i,a,v,r,_,_ in rows:
        groups.setdefault((a//age_width*age_width,v//income_width*income_width,r),[]).append(i)
    sizes={i:len(ids) for ids in groups.values() for i in ids}
    rng=random.Random(seed)
    match=0
    for _ in range(trials):
        # Sampling uniformly from individuals, then uniformly among class members.
        i=rng.randrange(len(rows));match+=rng.randrange(sizes[i])==0
    p=match/trials;z=1.95996398454;d=1+z*z/trials;m=(p+z*z/(2*trials))/d;h=z*math.sqrt(p*(1-p)/trials+z*z/(4*trials**2))/d
    return {"trials":trials,"simulated_matches":match,"simulated_rate":p,"conditional_wilson95":[max(0,m-h),min(1,m+h)],"exact_expected_rate":len(groups)/len(rows)}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--sizes",nargs="+",type=int,default=[2000,10000]);ap.add_argument("--seeds",nargs="+",type=int,default=[101,202,303]);ap.add_argument("--output",default="benchmarks/privacy-utility-results.json")
    a=ap.parse_args()
    result={"protocol":"synthetic-privacy-utility-v1","analysis_version":"0.4.0-preview.1","planner_version":"0.3.0-preview.1","platform":{"os":platform.system(),"arch":platform.machine(),"pyarrow":pa.__version__},"method":"One optimizer process per synthetic size/seed; 12 policy grid candidates, 2 risk profiles, 6 query workloads; generation excluded; wait4 peak RSS. Guessing simulation uses only synthetic known-inclusion rows. Not population risk or independent real-world validation.","runs":[]}
    for n in a.sizes:
        for seed in (a.seeds if n==min(a.sizes) else a.seeds[:1]):
            with tempfile.TemporaryDirectory() as tmp:
                rows,c,p,s,key,src=fixture(Path(tmp),n,seed)
                cmd=[os.sys.executable,"-m","zeroleak_analysis","optimize","--planner",str(EXE),"--contract",str(c),"--policy",str(p),"--key",str(key),"--source",str(src),"--spec",str(s),"--input-format","parquet"]
                report,t=measure(cmd);candidates=[]
                for candidate in report["candidates"]:
                    ev=candidate["assessment"];aw=candidate["rule_overrides"]["customers.age"]["width"];iw=candidate["rule_overrides"]["customers.income_band"]["width"]
                    r=ev["risks"][0]["target"];guess=synthetic_guessing(rows,aw,iw,seed)
                    assert abs(guess["exact_expected_rate"]-r["mean_match_risk"])<1e-12
                    candidates.append({"id":candidate["id"],"age_width":aw,"income_width":iw,"status":ev["status"],"min_k":r["min_k"],"min_l":r["distinct_l"],"mean_match_risk":r["mean_match_risk"],"max_match_risk":r["max_match_risk"],"categorical_max_t":r["max_t"],"ordered_max_t":ev["risks"][1]["target"]["max_t"],"weighted_utility_loss":ev["utility"]["weighted_loss"],"violations":ev["constraint_violations"],"objective_exact":candidate["objective_exact"],"risk_profiles":ev["risks"],"workload":ev["utility"],"simulation":guess})
                run={"seed":seed,"customers":n,"orders":2*n,"candidate_count":len(candidates),"feasible_count":report["feasible_count"],"pareto_frontier":report["pareto_frontier"],"measurement":t,"candidates":candidates}
                result["runs"].append(run);Path(a.output).write_text(json.dumps(result,indent=2)+"\n")
                print(n,seed,t,"feasible",run["feasible_count"],"frontier",run["pareto_frontier"],flush=True)
if __name__=="__main__":main()
