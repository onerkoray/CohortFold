"""Generate a dependency evidence snapshot from local OSV, Cargo and PyPI inputs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tomllib
import zipfile
from datetime import date

ROOT=Path(__file__).resolve().parents[1]
AUDIT=ROOT/"benchmarks/hardening/dependencies.json"
LOCK=ROOT/"requirements-linux-py312.lock"


def require(ok):
    if not ok:
        raise ValueError("dependency evidence mismatch or unsupported input")


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def pins():
    out={}
    for line in LOCK.read_text().splitlines():
        if not line or line.startswith("#"):continue
        name,v,h=re.fullmatch(r"([a-z0-9-]+)==([0-9.]+) --hash=sha256:([a-f0-9]{64})",line).groups()
        require(name not in out)
        out[name]=(v,h)
    for file in ROOT.glob("requirements-*.txt"):
        for line in file.read_text().splitlines():
            if not line or line.startswith(("#","-r ")):continue
            name,version=line.split("==")
            require(out[name][0]==version)
    return out


def cargo():
    return {x["name"]:(x["version"],x["checksum"]) for x in
            tomllib.loads((ROOT/"Cargo.lock").read_text())["package"] if "source" in x}


def version(value):
    # Only the stable numeric boundaries in this snapshot are supported.
    if value in ("0","0.0.0-0"):return (0,0,0)
    require(re.fullmatch(r"\d+\.\d+\.\d+",value))
    return tuple(map(int,value.split(".")))


def affected(pin,entry):
    if pin in entry.get("versions",[]):return True
    require(entry.get("versions") or entry.get("ranges"))
    for r in entry.get("ranges",[]):
        require(r["type"] in ("SEMVER","ECOSYSTEM"))
        active=False
        for event in r["events"]:
            (op,v),=event.items()
            require(op in ("introduced","fixed","last_affected","limit"))
            if op=="introduced":
                require(not active)
                active=version(pin)>=version(v)
            else:
                if active and (version(pin)<version(v) or op=="last_affected" and version(pin)==version(v)):
                    return True
                active=False
        if active:return True
    return False


def notices():
    files=list((ROOT/"dist/third-party-notices").rglob("*"))+list((ROOT/"studio/fonts").glob("*"))
    return {p.relative_to(ROOT).as_posix():digest(p) for p in files if p.is_file()}


def collect(inputs,as_of):
    registry=Path(os.environ.get("CARGO_HOME",Path.home()/".cargo"))/"registry"
    crates={}
    for name,(v,h) in cargo().items():
        stem=name+"-"+v
        archive,=(registry/"cache").glob("*/"+stem+".crate")
        require(digest(archive)==h)
        src,=(registry/"src").glob("*/"+stem)
        license=tomllib.loads((src/"Cargo.toml").read_text())["package"]["license"]
        require(license and (ROOT/"dist/third-party-notices"/stem).is_dir())
        crates[name]=dict(version=v,sha256=h,license=license,purl=f"pkg:cargo/{name}@{v}",reviews=[])
    db=inputs/"crates.zip"
    count=0
    with zipfile.ZipFile(db) as z:
        for f in z.namelist():
            record=json.loads(z.read(f))
            count+=1
            if record.get("withdrawn"):continue
            for entry in record["affected"]:
                package=entry.get("package",{})
                name=package.get("name")
                if name not in crates or package["ecosystem"]!="crates.io":continue
                flagged=affected(crates[name]["version"],entry)
                crates[name]["reviews"].append(dict(id=record["id"],affected=flagged,
                    ranges=entry.get("ranges",[]),listed=crates[name]["version"] in entry.get("versions",[])))
    require(count>1000)
    python={}
    for name,(v,h) in pins().items():
        file=inputs/"pypi"/(name+".json")
        response=json.loads(file.read_bytes())
        meta=response["info"]
        require(meta["version"]==v and meta["name"].lower().replace("_","-")==name)
        wheel,=[item for item in response["urls"] if item["digests"]["sha256"]==h]
        require(not wheel["yanked"] and digest(inputs/"wheels"/wheel["filename"])==h)
        python[name]=dict(version=v,sha256=h,license=meta.get("license_expression") or meta["license"],
                          purl=f"pkg:pypi/{name}@{v}",wheel=wheel["filename"],response_sha256=digest(file),
                          advisories=[x["id"] for x in response["vulnerabilities"] if not x.get("withdrawn")])
    return dict(as_of=as_of,cargo=crates,python=python,osv_sha256=digest(db),osv_entries=count,
                osv_source="https://osv-vulnerabilities.storage.googleapis.com/crates.io/all.zip",
                pypi_source="https://pypi.org/pypi/{name}/{version}/json",notices_and_fonts=notices())


def verify(data):
    require(data["notices_and_fonts"]==notices())
    for group,expected in (("cargo",cargo()),("python",pins())):
        require(set(data[group])==set(expected))
        for name,(v,h) in expected.items():
            item=data[group][name]
            require((item["version"],item["sha256"])==(v,h) and item["license"])
            if group=="cargo":
                for a in item["reviews"]:
                    require(not a["affected"] and not a["listed"])
                    if a["ranges"]:require(not affected(v,a))
            else:require(not item["advisories"])
    print("PASS",len(cargo()),"registry crates,",len(pins()),"wheels,",len(notices()),"notice/font files")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--inputs",type=Path)
    parser.add_argument("--as-of",type=date.fromisoformat)
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    if args.inputs:
        require(args.as_of and args.out)
        report=collect(args.inputs,str(args.as_of))
        with args.out.open("x") as f:json.dump(report,f,sort_keys=True,indent=2);f.write("\n")
    else:
        report=json.loads(AUDIT.read_bytes())
    verify(report)
