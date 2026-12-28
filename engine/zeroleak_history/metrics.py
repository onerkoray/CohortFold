"""Exact longitudinal estimands. All identifiers stay inside this module's input maps."""
from bisect import bisect_left,bisect_right
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import combinations

from zeroleak_release.formats import require


@dataclass
class Wave:
    # Source primary key -> (released QI tuple, released primary key, current attribute)
    records: dict
    encoding: tuple
    loss: list
    frozen: list
    width: int | None = None


def ratio(a,b):
    return F(a,b) if b else None


def delta(a,b):
    return None if a is None or b is None else a-b


def weighted(values,weights):
    if any(v is None for v in values):
        return None
    return sum((w*v for w,v in zip(weights,values,strict=True)),F(0))/sum(weights)


def utility(wave,weights,base,previous):
    loss=weighted(wave.loss,weights)
    frozen=weighted(wave.frozen,weights)
    return dict(query_loss=wave.loss, frozen_query_loss=wave.frozen, loss=loss, frozen=frozen,
                from_first=delta(loss,base), from_previous=delta(loss,previous),
                data_effect=delta(frozen,base), policy_effect=delta(loss,frozen))


def link(left,right,overlap,index):
    # Exact equality on released labels. All candidate pairs, including churn.
    a=Counter(v[index] for v in left.values())
    b=Counter(v[index] for v in right.values())
    candidates=sum(n*b[k] for k,n in a.items())
    hits=Counter(left[u][index] for u in overlap if left[u][index]==right[u][index])
    true=sum(hits.values())
    unique=sum(n for k,n in a.items() if n==b[k]==1)
    correct=sum(n for k,n in hits.items() if a[k]==b[k]==1)
    return dict(candidates=candidates, correct=true, false_pairs=candidates-true,
                precision=ratio(true,candidates),recall=ratio(true,len(overlap)),
                unique_pairs=unique, unique_correct=correct,
                unique_precision=ratio(correct,unique), unique_recall=ratio(correct,len(overlap)))


def band_link(a,b,distance):
    """Count compatible integer intervals without constructing the pair matrix."""
    require(a.width and b.width,"interval_width")
    def bounds(left,right):
        require(all(type(x[0][0]) is int for x in right.records.values()),"missing_interval_value")
        ordered=sorted(right.records,key=lambda u:right.records[u][0][0])
        starts=[right.records[u][0][0] for u in ordered]
        total=0
        unique={}
        for u,row in left.records.items():
            x=row[0][0]
            require(type(x) is int,"missing_interval_value")
            lo=bisect_left(starts,x-distance-right.width+1)
            hi=bisect_right(starts,x+left.width-1+distance)
            total+=hi-lo
            if hi-lo==1:
                unique[u]=ordered[lo]
        return total,unique
    count,forward=bounds(a,b)
    reverse_count,reverse=bounds(b,a)
    require(count==reverse_count,"interval_counts")
    overlap=a.records.keys()&b.records.keys()
    hits=sum(-b.width+1-distance <= b.records[u][0][0]-a.records[u][0][0] <= a.width-1+distance
             for u in overlap)
    one=correct=0
    for u,v in forward.items():
        if reverse.get(v)==u:
            one+=1
            correct+=int(u==v)
    return dict(candidates=count,correct=hits,false_pairs=count-hits,
                precision=ratio(hits,count),recall=ratio(hits,len(overlap)),unique_pairs=one,
                unique_correct=correct,unique_precision=ratio(correct,one),unique_recall=ratio(correct,len(overlap)))


def pair(i,j,waves,drift):
    a,b=waves[i],waves[j]
    left,right=a.records,b.records
    shared=left.keys() & right.keys()
    n=len(shared)
    return dict(left=i+1,right=j+1,shared=n,departed=len(left)-n,entered=len(right)-n,
                jaccard=ratio(n,len(left)+len(right)-n),same_encoding=a.encoding==b.encoding,
                qi=link(left,right,shared,0),primary=link(left,right,shared,1),
                interval=band_link(a,b,drift*(j-i)) if drift is not None else None)


def describe(values,k):
    counts=Counter(values)
    n=sum(counts.values())
    if not n:
        return None
    return dict(classes=len(counts),min_k=min(counts.values()),mean=F(len(counts),n),
                maximum=F(1,min(counts.values())),singletons=sum(v==1 for v in counts.values()),
                below_k=sum(v for v in counts.values() if v<k))


def attribute(ids,records,groups):
    bins=defaultdict(Counter)
    for u in ids:
        value=records[u][2]
        if value is None:
            return None
        bins[groups[u]][value]+=1
    return dict(min_l=min(map(len,bins.values())),
                modal_success=F(sum(max(v.values()) for v in bins.values()),len(ids)))


def summarize(waves,k,weights,sensitive=False,drift=None):
    require(2<=len(waves)<=12 and all(w.records for w in waves),"wave_count")
    require(1<=k<=100000 and weights and all(v>0 for v in weights),"configuration")
    require(drift is None or type(drift) is int and 0<=drift<=1000000,"interval_drift")
    cohort=set(waves[0].records)
    for wave in waves:
        cohort.intersection_update(wave.records)
    size=len(cohort)
    history=dict.fromkeys(cohort,0)
    best=F(0)
    base=weighted(waves[0].loss,weights)
    previous=None
    series=[]
    prior_counts={0:size}
    always_safe=set(cohort)
    fixed_safe=set(cohort)
    for pos,w in enumerate(waves,1):
        r=w.records
        util=utility(w,weights,base,previous)
        previous=util["loss"]
        full=Counter(v[0] for v in r.values())
        step=dict(index=pos,rows=len(r),full=describe((v[0] for v in r.values()),k),
                  fixed=None,history=None,utility=util)
        if size:
            current={u:r[u][0] for u in cohort}
            single=describe(current.values(),k)
            best=max(best,single["mean"])
            codes={}
            refined={}
            for u in cohort:
                signature=(history[u],current[u])
                refined[u]=codes.setdefault(signature,len(codes))
            counts=Counter(refined.values())
            cumulative=describe(refined.values(),k)
            always_safe={u for u in always_safe if full[current[u]]>=k}
            fixed_counts=Counter(current.values())
            fixed_safe={u for u in fixed_safe if fixed_counts[current[u]]>=k}
            cumulative.update(
                composition_below_k=sum(counts[refined[u]]<k for u in fixed_safe),
                excess=cumulative["mean"]-best,
                increment=cumulative["mean"]-F(len(prior_counts),size) if pos>1 else F(0),
                newly_unique=sum(counts[refined[u]]==1 and prior_counts[history[u]]>1
                                 for u in cohort) if pos>1 else 0,
                hidden_below_k=sum(counts[refined[u]]<k for u in always_safe))
            if sensitive:
                single["attribute"]=attribute(cohort,r,current)
                cumulative["attribute"]=attribute(cohort,r,refined)
            step.update(fixed=single,history=cumulative)
            history,prior_counts=refined,counts
        series.append(step)
    return dict(cohort=size,min_k=k,weights=weights,sensitive=sensitive,interval_drift=drift,
                series=series,pairs=[pair(i,j,waves,drift) for i,j in combinations(range(len(waves)),2)])
