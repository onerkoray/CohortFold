"""Verify input releases, freeze the first policy and compute private aggregates."""
from argparse import Namespace
from datetime import date
from fractions import Fraction
import hashlib
import json
from pathlib import Path

from zeroleak_analysis.dataset import Dataset,checked_tables,transform_tables
from zeroleak_analysis.metrics import workload
from zeroleak_analysis.spec import keys,integer,validate
from zeroleak_release.control import validated,read_json,digest_file,read_key
from zeroleak_release.formats import require,EXT
from zeroleak_release.verify import hashes
from zeroleak_release.__main__ import run as verify_release
from .metrics import Wave,summarize
from . import VERSION

MAX_UNITS=200_000
MAX_HISTORY_BYTES=128*1024**2


def exact(v):
    if isinstance(v,Fraction):
        return str(v)
    if isinstance(v,dict):
        return {k:exact(x) for k,x in v.items()}
    if isinstance(v,list):
        return list(map(exact,v))
    return v


def local(root,name,directory=False):
    require(type(name) is str and name and not Path(name).is_absolute() and
            ".." not in Path(name).parts,"invalid_path")
    p=root
    for part in Path(name).parts:
        p=p/part
        require(not p.is_symlink(),"symlink")
    require(p.resolve().is_relative_to(root) and (p.is_dir() if directory else p.is_file()),"path")
    return p


def losses(source,target,queries):
    return [q.get("loss") for q in workload(source,target,queries)["queries"]]


def load_wave(root,item,planner,contract,spec,first,budget):
    keys(item,["date","policy","key","source","destination","input_format","output_format"])
    inf,outf=item["input_format"],item["output_format"]
    require(inf in EXT and outf in EXT,"format")
    policy=local(root,item["policy"])
    keyfile=local(root,item["key"])
    src,dst=(local(root,item[k],True) for k in ("source","destination"))
    md=(digest_file(contract),digest_file(policy))
    c,p,plan=validated(planner,contract,policy)
    key=read_key(keyfile)
    validate(spec,c,p)
    profile=spec["risk_profiles"][0]
    tab=profile["table"]
    pk=c["tables"][tab]["primary_key"]
    qi=profile["qi"]
    require(pk and not set(qi).intersection(pk),"invalid_unit")
    require(all(c["tables"][tab]["columns"][n]["sensitivity"]=="quasi_identifier"
                and p["rules"][tab+"."+n]["kind"] in ("keep","bucket","redact")
                for n in qi),"qi_profile")
    if "sensitive" in profile:
        require(profile["sensitive"] not in pk,"attribute_is_key")
    before=hashes(c,src,inf),hashes(c,dst,outf)
    source_tables=checked_tables(c,src,inf)
    target_tables=checked_tables(c,dst,outf,p)
    budget[0]+=source_tables[tab].num_rows
    budget[1]+=sum(t.nbytes for tables in [source_tables,target_tables] for t in tables.values())
    require(budget[0]<=MAX_UNITS and budget[1]<=MAX_HISTORY_BYTES,"history_limit")
    # The verifier checks exact row-by-row order, relational constraints and manifests.
    result=verify_release(Namespace(command="verify",planner=planner,contract=contract,
                    policy=policy,key=keyfile,source=src,destination=dst,input_format=inf,output_format=outf))
    require(before==(result["private_input_sha256"],result["private_output_sha256"]) and
            result["contract_digest"]==plan["contract_digest"] and
            result["policy_digest"]==plan["policy_digest"],"binding")
    source=Dataset(c,source_tables)
    target=Dataset(c,target_tables)
    records={}
    def pick(row,names):
        return tuple(row[n] for n in names)
    for x,y in zip(source.rows[tab],target.rows[tab],strict=True):
        records[pick(x,pk)]=(pick(y,qi),pick(y,pk),y.get(profile.get("sensitive")))
    actual=losses(source,target,spec["workload"])
    del target,target_tables
    if first is None:
        frozen=actual.copy()
    else:
        baseline=Dataset(c,transform_tables(c,first,key,source_tables))
        frozen=losses(source,baseline,spec["workload"])
    require(md==(digest_file(contract),digest_file(policy)) and read_key(keyfile)==key and
            result["private_input_sha256"]==hashes(c,src,inf) and
            result["private_output_sha256"]==hashes(c,dst,outf),"changed")
    encoding=tuple(json.dumps(p["rules"][tab+"."+n],sort_keys=True) for n in qi)
    fingerprint=hashlib.sha256(json.dumps(result,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    rule=p["rules"][tab+"."+qi[0]]
    width=None
    if len(qi)==1 and c["tables"][tab]["columns"][qi[0]]["data_type"]=="integer" and rule["kind"] in ("keep","bucket"):
        width=rule.get("width",1)
    return Wave(records,encoding,actual,frozen,width),p,fingerprint


def run(path,planner):
    path=Path(path)
    root=path.resolve().parent
    digest=digest_file(path)
    manifest=read_json(path)
    keys(manifest,["schema_version","contract","spec","stable_source_pk","waves"],["max_change_per_wave"])
    if "max_change_per_wave" in manifest:
        integer(manifest["max_change_per_wave"],0,1000000)
    integer(manifest["schema_version"],1,1)
    require(manifest["stable_source_pk"] is True,"unit_attestation")
    items=manifest["waves"]
    require(type(items) is list and 2<=len(items)<=12,"waves")
    dates=[w["date"] for w in items]
    require(all(date.fromisoformat(x).isoformat()==x for x in dates) and
            dates==sorted(set(dates)),"dates")
    contract=local(root,manifest["contract"])
    sp=local(root,manifest["spec"])
    guard=digest_file(contract),digest_file(sp)
    spec=read_json(sp)
    require(len(spec["risk_profiles"])==1,"one_profile")
    waves=[];fingerprints=[];first=None;budget=[0,0]
    for item in items:
        wave,policy,fp=load_wave(root,item,planner,contract,spec,first,budget)
        waves.append(wave);fingerprints.append(fp)
        if first is None:
            first=policy
    require(digest==digest_file(path) and guard==(digest_file(contract),digest_file(sp)),"changed")
    profile=spec["risk_profiles"][0]
    metrics=summarize(waves,profile["min_k"],[q["weight"] for q in spec["workload"]],"sensitive" in profile,manifest.get("max_change_per_wave"))
    return exact(dict(protocol="zeroleak-history-v1",version=VERSION,status="verified_inputs_private_analysis",
                      dates=dates,bindings=fingerprints,contract_sha256=guard[0],spec_sha256=guard[1],
                      manifest_sha256=digest,metrics=metrics))
