# Modified 2026-12-28 for the standalone software distribution.
"""Rebuild the CLI, browser runtime and Studio twice from disjoint fresh trees."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FILES = ["target/release/zeroleak", "dist/zeroleak_wasm.wasm",
         "dist/ZeroLeak-Offline.html","dist/studio/ZeroLeak-Studio.html",
         "dist/studio/index.html","dist/studio/build-info.json"]


def build(root):
    for name in ["crates","portable","studio","scripts","examples"]:
        shutil.copytree(ROOT/name,root/name,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    for name in ("Cargo.toml","Cargo.lock","rust-toolchain.toml","VERSION"):
        shutil.copyfile(ROOT/name,root/name)
    env = dict(os.environ, CARGO_NET_OFFLINE="true", CARGO_INCREMENTAL="0",
               SOURCE_DATE_EPOCH="1798243200", TZ="UTC", LC_ALL="C")
    for key in ("CARGO_TARGET_DIR","RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS","RUSTC_WRAPPER",
                "RUSTC_WORKSPACE_WRAPPER","PYTHONPATH"):
        env.pop(key,None)
    for cmd in (["sh","scripts/build_native.sh"],["sh","scripts/build_portable.sh"],
                [sys.executable,"scripts/build_studio.py"]):
        subprocess.run(cmd,cwd=root,env=env,check=True)
    return inventory(root)


def inventory(root):
    result={}
    for name in FILES:
        data=(root/name).read_bytes()
        for private in (str(root),str(Path.home()),str(Path(os.environ.get("CARGO_HOME",Path.home()/".cargo")))):
            if len(private)>2 and private.encode() in data:
                raise ValueError("local path in artifact")
        result[name]={"sha256":hashlib.sha256(data).hexdigest(),"bytes":len(data)}
    return result


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("--out",type=Path)
    cli.add_argument("--compare-installed",action="store_true")
    args=cli.parse_args()
    with tempfile.TemporaryDirectory(prefix="zl-repro-") as t:
        first=build(Path(t)/"short")
        second=build(Path(t)/"different location"/"with spaces")
    if first!=second or (args.compare_installed and first!=inventory(ROOT)):
        raise ValueError("build mismatch")
    report=dict(platform=[platform.system(),platform.machine()],python=platform.python_version(),
                rustc=subprocess.check_output(["rustc","--version"],text=True).strip(),
                cache="shared locked Cargo dependency cache, Cargo offline",
                fresh_trees=2,local_match=args.compare_installed,artifacts=first)
    if args.out:
        with args.out.open("x") as f:json.dump(report,f,indent=2,sort_keys=True);f.write("\n")
    print("PASS: two clean builds match on all six artifacts")


if __name__=="__main__":
    main()
