"""Independent aggregate benchmark audit, no engine imports or raw data."""
import json
from fractions import Fraction
from pathlib import Path
import math
ROOT=Path(__file__).resolve().parents[1]
doc=json.loads((ROOT/"benchmarks/privacy-utility-results.json").read_text())
prior=json.loads((ROOT/"benchmarks/privacy-utility-timing-repeat.json").read_text())
assert len(doc["runs"])==4 and len(prior["runs"])==4
guesses=covered=0
for run,repeated in zip(doc["runs"],prior["runs"]):
    cs=run["candidates"];assert len(cs)==12
    keys={(c["age_width"],c["income_width"]) for c in cs}
    assert keys=={(x,y) for x in (5,10,20,40) for y in (5,10,20)}
    feasible=[]
    for c in cs:
        vec=[Fraction(s) for s in c["objective_exact"]]
        assert len(vec)==7 and all(0<=x<=1 for x in vec)
        risks=[r["target"] for r in c["risk_profiles"]]
        expect=(all(r["min_k"]>=2 and r["distinct_l"]>=2 and r["max_t"]<=.7 for r in risks) and c["weighted_utility_loss"]<=.75)
        assert expect==(c["status"]=="constraints_met_not_approval")
        if expect:feasible.append((c["id"],vec))
        for risk in risks:
            assert math.isclose(risk["mean_match_risk"], risk["classes"]/risk["rows"], abs_tol=1e-12)
            assert math.isclose(risk["max_match_risk"], 1/risk["min_k"], abs_tol=1e-12)
        q=c["workload"]["queries"]
        weighted=sum(x["loss"]*w for x,w in zip(q,[1,2,2,2,3,2]))/12
        assert math.isclose(weighted,c["weighted_utility_loss"],abs_tol=1e-12)
        sim=c["simulation"];guesses+=sim["trials"]
        covered+=sim["conditional_wilson95"][0]<=sim["exact_expected_rate"]<=sim["conditional_wilson95"][1]
        assert math.isclose(sim["exact_expected_rate"],c["mean_match_risk"],abs_tol=1e-12)
    # Independent dominance test: compare component-wise signs, no engine imports.
    f=[]
    for i,x in feasible:
        blocked=False
        for j,y in feasible:
            signs=[(v>u)-(v<u) for u,v in zip(x,y)]
            if i!=j and max(signs)<=0 and min(signs)<0:blocked=True;break
        if not blocked:f.append(i)
    assert f==run["pareto_frontier"]==repeated["pareto_frontier"]
    assert len(feasible)==run["feasible_count"]==repeated["feasible_count"]
assert guesses==960000
print("PASS: 48 candidate constraints, exact Pareto fronts, query weights, risk identities, repeat parity; conditional guesses",guesses,"intervals containing expectation",covered,"/ 48")
