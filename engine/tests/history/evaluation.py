"""Synthetic integration tests, exact brute-force oracle and paired sensitivity design."""
import argparse
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
import json
from pathlib import Path
import random
import statistics
import subprocess
import sys
import tempfile
import time

from fixtures import DEFAULT,generate,cohort
from zeroleak_history.metrics import Wave,summarize,band_link
from zeroleak_history.engine import run,exact
from zeroleak_release.formats import Rejected

PLANNER="target/release/zeroleak"
CHECKS=[]


def check(name,condition):
    assert condition,name
    CHECKS.append(name)
    print("PASS",name,flush=True)


def js(op,data):
    return subprocess.run(["node","tests/history/runner.mjs",op],input=json.dumps(data).encode(),
                          capture_output=True,timeout=30)


def synthetic(p):
    result=[]
    for j,width in enumerate(p["widths"]):
        ids,ages,_=cohort(p,j)
        d={i:((age//width*width,),((0 if p["reuse"] else j),i),None) for i,age in zip(ids,ages)}
        result.append(Wave(d,(width,),[F(0)],[F(0)]))
    return result


def oracle(seed):
    rng=random.Random(seed)
    waves=[]
    for j in range(rng.randint(2,6)):
        d={i:((rng.choice([None,0,1,2]),rng.randrange(3)),(i,j%2),rng.randrange(3))
           for i in range(18) if rng.random()>.20 or i<2}
        waves.append(Wave(d,(1,),[F(j,10)],[F(0)]))
    ids=set.intersection(*(set(x.records) for x in waves))
    k=rng.randint(1,6)
    r=summarize(waves,k,[1],True)
    for pair in r["pairs"]:
        a=waves[pair["left"]-1].records;b=waves[pair["right"]-1].records
        for index,key in enumerate(("qi","primary")):
            links=[(u,v) for u in a for v in b if a[u][index]==b[v][index]]
            single=[(u,v) for u,v in links if sum(x==u or y==v for x,y in links)==1]
            t=pair[key]
            assert t["candidates"]==len(links) and t["correct"]==sum(u==v for u,v in links)
            assert t["unique_pairs"]==len(single) and t["unique_correct"]==sum(u==v for u,v in single)
    prev=None
    for j,step in enumerate(r["series"]):
        history=waves[:j+1]
        groups={i:[u for u in ids if all(w.records[i][0]==w.records[u][0] for w in history)] for i in ids}
        sizes={i:len(g) for i,g in groups.items()}
        h=step["history"]
        assert h["mean"]==sum(F(1,v) for v in sizes.values())/len(ids)
        assert h["min_k"]==min(sizes.values()) and h["singletons"]==sum(x==1 for x in sizes.values())
        assert h["below_k"]==sum(x<k for x in sizes.values())
        assert h["newly_unique"]==(sum(sizes[u]==1 and prev[u]>1 for u in ids) if prev else 0)
        def safe(i,whole):
            return all(sum(w.records[u][0]==w.records[i][0] for u in (w.records if whole else ids))>=k for w in history)
        assert h["composition_below_k"]==sum(sizes[i]<k and safe(i,False) for i in ids)
        assert h["hidden_below_k"]==sum(sizes[i]<k and safe(i,True) for i in ids)
        dist=[Counter(waves[j].records[u][2] for u in g) for g in groups.values()]
        assert h["attribute"]["modal_success"]==sum(F(max(x.values()),sum(x.values())) for x in dist)/len(ids)
        assert h["attribute"]["min_l"]==min(map(len,dist))
        assert h["attribute"]["modal_success"]>=step["fixed"]["attribute"]["modal_success"]
        prev=sizes
    return len(waves),len(r["pairs"])


def interval_oracle(seed):
    rng=random.Random(seed)
    def make():
        w=rng.randint(1,9)
        rows={i:((rng.randrange(-100,101)//w*w,),None,None) for i in range(20) if rng.random()<.85}
        return Wave(rows,(),[],[],w)
    a,b=make(),make()
    d=rng.randint(0,8)
    links=[]
    for u,(x,_,_) in a.records.items():
        for v,(y,_,_) in b.records.items():
            if min(abs(i-j) for i in range(x[0],x[0]+a.width) for j in range(y[0],y[0]+b.width))<=d:
                links.append((u,v))
    mutual=[(u,v) for u,v in links if sum(x==u or y==v for x,y in links)==1]
    r=band_link(a,b,d)
    assert r["candidates"]==len(links) and r["correct"]==sum(u==v for u,v in links)
    assert r["unique_pairs"]==len(mutual) and r["unique_correct"]==sum(u==v for u,v in mutual)


def controls():
    def wave(v):
        return Wave({i:((x,),(i,),i%2) for i,x in enumerate(v)},(1,),[F(0)],[F(0)])
    a,b=wave("aabb"),wave("abab")
    m=summarize([a,b],2,[1],True)
    check("complementary partitions expose four singletons",m["series"][1]["history"]["composition_below_k"]==4)
    check("attribute gain in crossed partitions",m["series"][1]["history"]["attribute"]["modal_success"]==1)
    r=summarize([a,a,a],2,[1])
    check("duplicate publication adds no QI risk",r["series"][-1]["history"]["increment"]==0)
    check("kept key detectable independently",r["pairs"][0]["primary"]["unique_correct"]==4)
    c=wave("aaaa")
    check("constant QI yields chance baseline",summarize([c,c],2,[1])["series"][-1]["history"]["mean"]==F(1,4))
    a.loss=[None];a.frozen=[None];a.records[0]=(("a",),(0,),None)
    r=summarize([a,b],2,[1],True)
    check("null attribute unknown",r["series"][0]["history"]["attribute"] is None)
    check("unknown workload propagates",r["series"][1]["utility"]["from_first"] is None)
    for i in range(200):
        interval_oracle(i)
    check("200 exhaustive integer-interval controls",True)
    counts=[oracle(i) for i in range(200)]
    check("200 brute force oracle panels",len(counts)==200)
    return dict(panels=len(counts),waves=sum(x for x,_ in counts),pairs=sum(y for _,y in counts))


def experiment():
    # Balanced factorial perturbations. Deterministic enumeration, no iid sampling model.
    out=[]
    for shift in [0,5]:
        for drift in [0,2]:
            for grid in [[12]*4,[12,9,15,8]]:
                values=[]
                for seed in range(60):
                    params=dict(DEFAULT,shift=shift,drift=drift,widths=grid,seed=seed)
                    metrics=summarize(synthetic(params),5,[1])
                    h=metrics["series"][-1]["history"]
                    values.append([str(h["excess"]),h["composition_below_k"],h["singletons"]])
                excess=[F(v[0]) for v in values]
                out.append(dict(shift=shift,drift=drift,grid=grid,median_excess=str(statistics.median(excess)),
                                range_excess=[str(min(excess)),str(max(excess))],seeds=values))
    check("all 60 static negative controls",all(x[0]=="0" for x in out[0]["seeds"]))
    check("all 60 crossing positive controls",all(F(x[0])>0 for x in out[1]["seeds"]))
    return out


def main():
    ap=argparse.ArgumentParser();ap.add_argument("--report",type=Path);args=ap.parse_args()
    oracle_counts=controls()
    sensitivity=experiment()
    cases=[DEFAULT,dict(DEFAULT,reuse=True,widths=[12]*3,drift=0,shift=0),
           dict(DEFAULT,shift=120,widths=[12,12]),dict(DEFAULT,shift=65,widths=[10,10,10]),
           dict(DEFAULT,size=80,shift=3,drift=3,widths=[2,8,3,21,4],seed=7,k=3)]
    scenarios=[]
    for index,p in enumerate(cases):
        with tempfile.TemporaryDirectory() as d:
            path=generate(Path(d)/"private",p,PLANNER)
            root=path.parent
            native=run(path,PLANNER)
            m=native["metrics"]
            browser=json.loads(js("simulate",p).stdout)["metrics"]
            check(f"JS/native complete agreement {index}",browser==m)
            check(f"browser consistency {index}",js("inspect",native).returncode==0)
            check(f"canary suppression {index}",all(s not in json.dumps(native) for s in [str(root),"HISTORY-CANARY","zl1_","example.invalid","release.key"]))
            for s in m["series"]:
                u=s["utility"]
                assert F(u["from_first"])==F(u["data_effect"])+F(u["policy_effect"])
            scenarios.append(dict(params=p,cohort=m["cohort"],pairs=len(m["pairs"]),final=m["series"][-1]))
            if index==1:
                check("stable tokens link all panel units",all(x["primary"]["unique_recall"]=="1" for x in m["pairs"]))
            if index==2:
                check("disjoint denominator stays unknown",m["pairs"][0]["qi"]["recall"] is None and m["series"][0]["history"] is None)
            if index==3:
                check("adjacent overlap without complete panel",not m["cohort"] and m["pairs"][0]["shared"]>0)
            if index:
                continue
            check("varying bins require interval interpretation",m["pairs"][-1]["qi"]["recall"]=="0" and m["pairs"][-1]["interval"]["recall"]=="1")
            check("scoped tokens do not directly match",all(x["primary"]["correct"]==0 for x in m["pairs"]))
            check("demonstration exact metrics",json.loads(Path("examples/history-report.json").read_text())["metrics"]==m)
            report=root/"private.json"
            def cli(cmd):
                return subprocess.run([sys.executable,"-m","zeroleak_history","--manifest",path,"--planner",PLANNER,cmd,report],
                                      capture_output=True,timeout=60)
            check("private output",cli("--out").returncode==0 and (report.stat().st_mode&0o077)==0)
            check("full replay",cli("--replay").returncode==0)
            check("overwrite blocked",cli("--out").returncode!=0)
            for section,key in [("history","mean"),("history","increment"),("utility","from_first"),("utility","policy_effect")]:
                bad=deepcopy(native);bad["metrics"]["series"][-1][section][key]="1"
                check("modified "+key,js("inspect",bad).returncode!=0)
            bad=deepcopy(native);bad["metrics"]["pairs"][0]["qi"]["false_pairs"]=0
            check("altered candidate counts",js("inspect",bad).returncode!=0)
            report.write_text(json.dumps(bad))
            check("semantic replay rejects mismatch",cli("--replay").returncode!=0)
            orig=json.loads(path.read_text())
            def deny(label,change):
                x=deepcopy(orig);change(x);path.write_text(json.dumps(x))
                try:run(path,PLANNER)
                except (Rejected,ValueError):check(label,True)
                else:raise AssertionError(label)
                finally:path.write_text(json.dumps(orig))
            deny("stable ID attestation",lambda x:x.update(stable_source_pk=False))
            deny("order",lambda x:x["waves"].reverse())
            deny("duplicate date",lambda x:x["waves"][1].update(date=x["waves"][0]["date"]))
            deny("traversal",lambda x:x.update(contract="../contract.json"))
            deny("unsupported manifest field",lambda x:x.update(extra="no"))
            deny("wave cap",lambda x:x.update(waves=x["waves"]*4))
            deny("single wave",lambda x:x.update(waves=x["waves"][:1]))
            f=root/"wave1-output/customers.arrow"
            f.write_bytes(f.read_bytes()[:20])
            result=cli("--replay")
            check("corruption rejected without path leak",result.returncode==2 and result.stderr==b'{"status":"history_rejected"}\n')
    trials=[]
    for size in [1000,10000,50000]:
        waves=synthetic(dict(DEFAULT,size=size))
        times=[]
        for _ in range(3):
            start=time.perf_counter();m=summarize(waves,5,[1]);times.append(round(1000*(time.perf_counter()-start),2))
            assert m["cohort"]==size-12
        trials.append(dict(units_per_wave=size,summary_ms=times,median_ms=statistics.median(times)))
    result=dict(checks=len(CHECKS),passed=CHECKS,oracle=oracle_counts,scenarios=scenarios,sensitivity=sensitivity,timing=trials)
    if args.report:args.report.write_text(json.dumps(result,indent=2)+"\n")
    print("PASS",len(CHECKS),oracle_counts,trials)


if __name__=="__main__":main()
