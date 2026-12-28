"""Exact, bounded risk and utility statistics. No per-group labels in reports."""
from collections import Counter, defaultdict
from operator import itemgetter
from fractions import Fraction as F
from .spec import MAX_SUPPORT, MAX_GROUPS
from zeroleak_release.formats import require

def tv(local, global_, n, total):
    # Total variation via overlap: only local support need be traversed.
    return 1-sum((min(F(c,n),F(global_[v],total)) for v,c in local.items()),F(0))

def wasserstein(local, global_, n, total, support):
    """Normalized 1-Wasserstein for ordered numeric values; range zero -> 0."""
    if len(support)<2:
        return F(0)
    acc=F(0);distance=F(0)
    for a,b in zip(support,support[1:]):
        acc+=F(local.get(a,0),n)-F(global_.get(a,0),total)
        distance+=abs(acc)*(F(b)-F(a))
    return distance/(F(support[-1])-F(support[0]))

def risk(dataset, profile):
    # A single frequency table suffices when no attribute distribution is requested.
    if profile.get("sensitive") is not None:
        return _reference_risk(dataset,profile)
    table=profile["table"]
    rows=dataset.rows[table]
    fields=profile["qi"]
    if any(name not in dataset.columns[table] for name in fields):
        return {"status":"unknown","reason":"required_field_dropped"}
    if not rows:
        return {"status":"unknown","reason":"empty_population"}
    # Validated profiles always have 1..16 QIs. Guard direct library callers too.
    if not fields or len(rows)>MAX_GROUPS:
        return _reference_risk(dataset,profile)
    counts=Counter(map(itemgetter(*fields),rows))
    sizes=counts.values()
    n=len(rows)
    k=min(sizes)
    return {"status":"measured","rows":n,"classes":len(counts),"min_k":k,
            "unique_fraction":F(sum(x==1 for x in sizes),n),
            "below_k_fraction":F(sum(x for x in sizes if x<profile["min_k"]),n),
            "mean_match_risk":F(len(counts),n),"max_match_risk":F(1,k),
            "distinct_l":None,"max_t":None,"sensitive_missing_fraction":None,
            "largest_attribute_probability":None}


def _reference_risk(dataset, profile):
    table=profile["table"];rows=dataset.rows[table];cols=dataset.columns[table]
    qi=profile["qi"];s=profile.get("sensitive")
    if any(n not in cols for n in qi+[s] if n is not None):
        return {"status":"unknown","reason":"required_field_dropped"}
    if not rows:
        return {"status":"unknown","reason":"empty_population"}
    classes=defaultdict(Counter); global_=Counter()
    for row in rows:
        group=tuple(row[x] for x in qi)
        v=row[s] if s is not None else None
        classes[group][v]+=1;global_[v]+=1
        require(len(classes)<=MAX_GROUPS,"group_limit")
        require(len(global_)<=MAX_SUPPORT or profile.get("distance")!="ordered","ordered_support_limit")
    ns=[sum(x.values()) for x in classes.values()]
    n=len(rows);k=min(ns)
    result={"status":"measured","rows":n,"classes":len(ns),"min_k":k,
            "unique_fraction":F(sum(x==1 for x in ns),n),
            "below_k_fraction":F(sum(x for x in ns if x<profile["min_k"]),n),
            "mean_match_risk":F(len(ns),n),"max_match_risk":F(1,k),
            "distinct_l":None,"max_t":None,"sensitive_missing_fraction":None,
            "largest_attribute_probability":None}
    if s is not None:
        result["distinct_l"]=min(len(set(g)-{None}) for g in classes.values())
        result["sensitive_missing_fraction"]=F(global_.get(None,0),n)
        result["largest_attribute_probability"]=max(F(max(g.values()),size) for g,size in zip(classes.values(),ns))
        if profile["distance"]=="ordered":
            if None in global_:
                result.update(status="unknown",reason="ordered_sensitive_null")
                return result
            support=sorted(global_)
            require(len(support)*len(classes)<=1_000_000,"ordered_work_limit")
            result["max_t"]=max(wasserstein(g,global_,size,n,support) for g,size in zip(classes.values(),ns))
        else:
            result["max_t"]=max(tv(g,global_,size,n) for g,size in zip(classes.values(),ns))
    return result

def aggregate(dataset, query):
    table=query["table"];rel=dataset.contract["relations"].get(query.get("relation"))
    available={table}
    if rel:available.add(rel["to_table"])
    fields=query["group_by"]+([query["measure"]] if "measure" in query else [])
    if any(f.split(".")[1] not in dataset.columns[f.split(".")[0]] for f in fields):
        return None,"required_field_dropped"
    bins={}
    matched=0
    for row in dataset.rows[table]:
        pair={table:row}
        if rel:
            # Self-join is explicitly disallowed by specification.
            vals=tuple(row[x] for x in rel["from_columns"])
            if all(x is None for x in vals):continue
            parent=dataset.pk[rel["to_table"]].get(vals)
            require(parent is not None,"orphan_foreign_key")
            pair[rel["to_table"]]=parent
        matched+=1
        def value(field):
            t,n=field.split(".")
            return pair[t][n]
        group=tuple(value(f) for f in query["group_by"])
        total,count=bins.get(group,(F(0),0))
        if query["op"]=="count":
            bins[group]=(total+1,count+1)
        else:
            v=value(query["measure"])
            bins[group]=(total+(F(v) if v is not None else 0),count+(v is not None))
        require(len(bins)<=MAX_GROUPS,"group_limit")
    if not query["group_by"] and not bins:
        bins[()]=(F(0),0)
    if query["op"]=="mean" and (not bins or any(n==0 for _,n in bins.values())):
        return None,"undefined_mean"
    if query["op"]=="sum" and any(n==0 for _,n in bins.values()):
        return None,"undefined_sum"
    return {k:(v/n if query["op"]=="mean" else v) for k,(v,n) in bins.items()},None

def loss(a,b):
    keys=a.keys()|b.keys()
    denominator=sum((abs(a.get(k,0))+abs(b.get(k,0)) for k in keys),F(0))
    numerator=sum((abs(a.get(k,0)-b.get(k,0)) for k in keys),F(0))
    return numerator/denominator if denominator else F(0)

def workload(source,target,queries,baseline=None):
    reports=[];weighted=F(0);weight=0
    for q in queries:
        a,err=(baseline[q["id"]] if baseline is not None else aggregate(source,q))
        b,err2=aggregate(target,q)
        if err or err2:
            reports.append({"id":q["id"],"status":"unknown","reason":err or err2})
            continue
        e=loss(a,b)
        union=a.keys()|b.keys()
        coverage=F(len(a.keys()&b.keys()),len(union)) if union else F(1)
        entry={"id":q["id"],"status":"measured","loss":e,"source_groups":len(a),"target_groups":len(b),"group_support_jaccard":coverage}
        if q["op"]=="count" and q["group_by"]:
            na,nb=sum(a.values()),sum(b.values())
            entry["histogram_tv"]=sum((abs(a.get(k,0)/na-b.get(k,0)/nb) for k in union),F(0))/2 if na and nb else None
        reports.append(entry)
        weighted+=e*q["weight"];weight+=q["weight"]
    return {"status":"measured" if len(reports)==sum(x["status"]=="measured" for x in reports) else "unknown",
            "weighted_loss":weighted/weight if weight and all(x["status"]=="measured" for x in reports) else None,
            "queries":reports}
