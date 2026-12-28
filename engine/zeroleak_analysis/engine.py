"""Verified-release assessment and finite, non-publishing policy search."""
from copy import deepcopy
from fractions import Fraction as F
from itertools import product
import hashlib
import json
from pathlib import Path
import tempfile
from argparse import Namespace
from zeroleak_release.control import validated, read_json, read_key, digest_file
from zeroleak_release.formats import require, Rejected
from zeroleak_release.verify import hashes
from zeroleak_release.__main__ import run as release_run
from .dataset import Dataset, checked_tables, transform_tables
from .metrics import risk, workload, aggregate
from .spec import validate, MAX_WORK, probability

LIMITATIONS=[
    "Private aggregate report; even counts and policy diagnostics may reveal information.",
    "Declared quasi-identifiers, one row per modeled unit, exact matching, known inclusion and uniform guessing within classes.",
    "Not an empirical population re-identification probability, differential privacy, or anonymization certificate.",
    "Metrics omit unmodeled auxiliary data, repeated disclosure, membership inference and adversarial linkage.",
    "Utility is only the declared weighted query workload; no universal utility score.",
    "Optimization enumerates only the supplied bucket grid; candidates are simulated, not approved or published."
]
def json_value(x):
    if isinstance(x,F):return float(x)
    raise TypeError("unexpected report type")

def assessment(source,target,spec,baseline=None,source_risks=None):
    reports=[];reasons=[];vectors=[]
    for i,profile in enumerate(spec["risk_profiles"]):
        a=source_risks[i] if source_risks is not None else risk(source,profile)
        b=risk(target,profile)
        ident=profile["id"]
        if b["status"]!="measured":reasons.append(ident+":unknown")
        else:
            vectors.extend([b["mean_match_risk"],b["max_match_risk"]])
            if b["min_k"]<profile["min_k"]:reasons.append(ident+":min_k")
            if "sensitive" in profile:
                if b["distinct_l"]<profile["min_l"]:reasons.append(ident+":min_l")
                if b["max_t"]>probability(profile["max_t"]):reasons.append(ident+":max_t")
                vectors.append(b["max_t"])
        reports.append({"id":ident,"source":a,"target":b})
    u=workload(source,target,spec["workload"],baseline)
    if u["status"]!="measured":reasons.append("workload:unknown")
    if "search" in spec and u["weighted_loss"] is not None and u["weighted_loss"]>probability(spec["search"]["max_utility_loss"]):
        reasons.append("workload:max_loss")
    # One objective per profile and metric, followed by declared utility loss.
    # No aggregation over different risk concepts or rounding for dominance.
    objectives=vectors+[u["weighted_loss"]] if all(x["target"]["status"]=="measured" for x in reports) and u["status"]=="measured" else None
    state="unknown" if objectives is None else "constraints_failed" if reasons else "constraints_met_not_approval"
    return {"status":state,"risks":reports,"utility":u,"constraint_violations":reasons},objectives

def objective_names(spec):
    names=[]
    for p in spec["risk_profiles"]:
        names.extend([p["id"]+":mean_match_risk",p["id"]+":max_match_risk"])
        if "sensitive" in p:names.append(p["id"]+":max_t")
    return names+["weighted_utility_loss"]

def dominates(a,b):
    return len(a)==len(b) and all(x<=y for x,y in zip(a,b)) and any(x<y for x,y in zip(a,b))

def frontier(points):
    """Exact all-pairs comparison; equal objective vectors remain nondominated."""
    feasible=[p for p in points if p[1] is not None and p[2]]
    return [i for i,a,_ in feasible if not any(dominates(b,a) for j,b,_ in feasible if j!=i)]

def base_report(plan,spec_hash,mode):
    return {"schema_version":1,"engine_version":"0.4.0-preview.1","planner_version":plan["engine_version"],"mode":mode,
            "status":"analysis_completed_not_release_approval","contract_digest":plan["contract_digest"],
            "base_policy_digest":plan["policy_digest"],"private_spec_sha256":spec_hash,"limitations":LIMITATIONS}

def run(a):
    c,p,plan=validated(a.planner,a.contract,a.policy)
    key=read_key(a.key)
    sh=digest_file(a.spec);spec=validate(read_json(a.spec),c,p)
    require(sh==digest_file(a.spec),"spec_changed")
    meta=(digest_file(a.contract),digest_file(a.policy))
    src=Path(a.source).resolve();before=hashes(c,src,a.input_format)
    source_tables=checked_tables(c,src,a.input_format);source=Dataset(c,source_tables)
    baseline={q["id"]:aggregate(source,q) for q in spec["workload"]}
    source_risks=[risk(source,r) for r in spec["risk_profiles"]]
    result=base_report(plan,sh,a.command)
    result["objective_order"]=objective_names(spec)
    if a.command=="evaluate":
        dest=Path(a.destination).resolve()
        output_before=hashes(c,dest,a.output_format)
        checked=release_run(Namespace(command="verify",planner=a.planner,contract=a.contract,policy=a.policy,key=a.key,source=a.source,destination=a.destination,input_format=a.input_format,output_format=a.output_format))
        require(checked["private_input_sha256"]==before and checked["private_output_sha256"]==output_before,"release_binding_changed")
        target=Dataset(c,checked_tables(c,dest,a.output_format,p))
        evaluated,vec=assessment(source,target,spec,baseline,source_risks)
        require(output_before==hashes(c,dest,a.output_format),"output_changed")
        result.update(assessment=evaluated,objective_exact=[str(x) for x in vec] if vec is not None else None,
                      private_input_sha256=before,private_output_sha256=output_before)
    else:
        require("search" in spec,"search_required")
        axes=spec["search"]["axes"];size=1
        for axis in axes:size*=len(axis["widths"])
        require(sum(t.num_rows for t in source_tables.values())*size<=MAX_WORK,"search_work_limit")
        points=[];candidates=[]
        with tempfile.TemporaryDirectory(prefix="zeroleak-policy-") as tmp:
            pp=Path(tmp)/"candidate.json"
            for i,widths in enumerate(product(*(sorted(ax["widths"]) for ax in axes))):
                candidate=deepcopy(p)
                rules={ax["field"]:{"kind":"bucket","width":w} for ax,w in zip(axes,widths)}
                candidate["rules"].update(rules)
                pp.write_text(json.dumps(candidate,sort_keys=True))
                _,_,cp=validated(a.planner,a.contract,pp)
                ident=f"candidate_{i+1:03d}"
                try:
                    target=Dataset(c,transform_tables(c,candidate,key,source_tables))
                    ev,vec=assessment(source,target,spec,baseline,source_risks)
                    del target
                except Rejected as e:
                    # Data-dependent safe failures do not become optimal candidates.
                    ev={"status":"unknown","constraint_violations":["candidate_rejected:"+str(e)]};vec=None
                valid=ev["status"]=="constraints_met_not_approval"
                points.append((ident,vec,valid))
                candidates.append({"id":ident,"policy_digest":cp["policy_digest"],"rule_overrides":rules,"assessment":ev,
                                   "objective_exact":[str(x) for x in vec] if vec is not None else None})
        f=frontier(points)
        result.update(candidates=candidates,pareto_frontier=f,feasible_count=sum(ok for _,_,ok in points),
                      search_status="frontier_found" if f else "no_feasible_candidate",private_input_sha256=before)
    require(before==hashes(c,src,a.input_format),"source_changed")
    require(meta==(digest_file(a.contract),digest_file(a.policy)) and sh==digest_file(a.spec),"metadata_changed")
    return result
