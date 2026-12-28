"""Fail-closed versioned research specification."""
from fractions import Fraction
from itertools import product
import re
from zeroleak_release.formats import require
MAX_ROWS=100_000
MAX_CELLS=2_000_000
MAX_BYTES=64*1024**2
MAX_GROUPS=100_000
MAX_SUPPORT=256
MAX_CANDIDATES=64
MAX_WORK=2_000_000
def keys(obj, required, optional=()):
    require(type(obj) is dict and set(required)<=obj.keys() and obj.keys()<=set(required)|set(optional),"spec_keys")
def integer(x,lo,hi):
    require(type(x) is int and lo<=x<=hi,"spec_integer")
def probability(x):
    require(type(x) in (int,float,str),"spec_probability")
    try:
        require(re.fullmatch(r"(?:0|1)(?:\.[0-9]{1,18})?",str(x)) is not None,"spec_probability")
        f=Fraction(str(x))
    except (ValueError,ZeroDivisionError):
        require(False,"spec_probability")
    require(0<=f<=1,"spec_probability")
    return f
def ident(x):
    require(type(x) is str and re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]{0,63}",x) is not None,"spec_identifier")
def field(c,t,n):
    require(type(t) is str and type(n) is str and t in c["tables"] and n in c["tables"][t]["columns"],"unknown_field")
    col=c["tables"][t]["columns"][n]
    require(col["sensitivity"] not in ("secret","unknown"),"restricted_analysis_field")
    return col
def list_unique(x,maximum):
    require(type(x) is list and 1<=len(x)<=maximum and all(type(v) is str for v in x) and len(set(x))==len(x),"spec_list")
def validate(spec,c,p):
    keys(spec,["schema_version","risk_profiles","workload"],["search"])
    integer(spec["schema_version"],1,1)
    rp=spec["risk_profiles"];q=spec["workload"]
    require(type(rp) is list and 1<=len(rp)<=16 and type(q) is list and 1<=len(q)<=32,"spec_count")
    ids=set()
    for r in rp:
        keys(r,["id","table","qi","min_k"],["sensitive","distance","min_l","max_t"])
        ident(r["id"]);require(r["id"] not in ids,"duplicate_id");ids.add(r["id"])
        list_unique(r["qi"],16)
        for n in r["qi"]:field(c,r["table"],n)
        integer(r["min_k"],1,MAX_ROWS)
        if "sensitive" in r:
            require(set(("distance","min_l","max_t"))<=r.keys(),"sensitive_spec")
            col=field(c,r["table"],r["sensitive"])
            require(r["sensitive"] not in r["qi"],"sensitive_is_qi")
            require(p["rules"][r["table"]+"."+r["sensitive"]]["kind"]=="keep","sensitive_attribute_must_be_kept")
            require(r["distance"] in ("categorical","ordered"),"distance")
            if r["distance"]=="ordered":require(col["data_type"] in ("integer","decimal"),"ordered_type")
            integer(r["min_l"],1,MAX_ROWS);probability(r["max_t"])
        else:
            require(not ({"distance","min_l","max_t"}&r.keys()),"sensitive_spec")
    for w in q:
        keys(w,["id","table","op","group_by","weight"],["measure","relation"])
        ident(w["id"]);require(w["id"] not in ids,"duplicate_id");ids.add(w["id"])
        t=w["table"];require(type(t) is str and t in c["tables"],"unknown_table")
        allowed={t}
        if "relation" in w:
            rel=c["relations"].get(w["relation"])
            require(rel is not None and rel["from_table"]==t and rel["to_table"]!=t,"join_relation")
            allowed.add(rel["to_table"])
        require(w["op"] in ("count","sum","mean"),"query_op")
        require(type(w["group_by"]) is list and len(w["group_by"])<=8,"group_spec")
        if w["group_by"]:list_unique(w["group_by"],8)
        integer(w["weight"],1,100)
        require(("measure" in w)==(w["op"]!="count"),"measure_required")
        for f in w["group_by"]+([w["measure"]] if "measure" in w else []):
            require(type(f) is str and f.count(".")==1,"qualified_field")
            tab,n=f.split(".");require(tab in allowed,"query_table")
            col=field(c,tab,n)
            if f==w.get("measure"):require(col["data_type"] in ("integer","decimal"),"measure_type")
    if "search" in spec:
        s=spec["search"];keys(s,["axes","max_utility_loss"])
        probability(s["max_utility_loss"])
        require(type(s["axes"]) is list and 1<=len(s["axes"])<=4,"axes_limit")
        seen=set();size=1
        keyfields={(t,n) for t,tab in c["tables"].items() for n in tab["primary_key"]}
        for rel in c["relations"].values():
            keyfields.update((rel["from_table"],n) for n in rel["from_columns"])
        for a in s["axes"]:
            keys(a,["field","widths"]);f=a["field"]
            require(type(f) is str and f.count(".")==1 and f not in seen,"axis_field")
            seen.add(f);t,n=f.split(".");col=field(c,t,n)
            require(col["sensitivity"]=="quasi_identifier" and col["data_type"]=="integer" and (t,n) not in keyfields,"axis_not_nonkey_integer_qi")
            require(any(r["table"]==t and n in r["qi"] for r in rp),"axis_not_modeled")
            require(not any(r["table"]==t and r.get("sensitive")==n for r in rp),"axis_sensitive_attribute")
            ws=a["widths"];require(type(ws) is list and 1<=len(ws)<=16,"widths_limit")
            for width in ws:integer(width,2,2**63-1)
            require(len(ws)==len(set(ws)),"duplicate_width")
            size*=len(ws);require(size<=MAX_CANDIDATES,"candidate_limit")
    return spec
