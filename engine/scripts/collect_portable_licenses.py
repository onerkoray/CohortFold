"""Collect original license notices for the locked Rust dependency closure.

Run after cargo fetch with the Rust toolchain installed. No network calls.
The conservative closure includes build/target-specific dependencies not
necessarily linked into the produced module. Review before public distribution.
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--output", type=Path, default=ROOT/"dist/third-party-notices")
args=parser.parse_args()
target=args.output
target.mkdir(parents=True,exist_ok=True)
cargo=Path(os.environ.get("CARGO_HOME", str(Path.home()/".cargo")))
pkgs=tomllib.loads((ROOT/"Cargo.lock").read_text())["package"]
count=0
for p in pkgs:
    if not p.get("source","").startswith("registry+"):
        continue
    name=p["name"]+"-"+p["version"]
    sources=list((cargo/"registry/src").glob("*/"+name))
    if len(sources)!=1:
        raise SystemExit("Missing/ambiguous crate source: "+name)
    docs=[f for f in sources[0].iterdir() if f.is_file() and f.name.lower().startswith(("license","copyright","copying","notice"))]
    if not docs:
        raise SystemExit("Missing license documents: "+name)
    dest=target/name;dest.mkdir(exist_ok=True)
    for f in docs:
        shutil.copyfile(f,dest/f.name)
    count+=1
sysroot=Path(subprocess.check_output(["rustc","--print","sysroot"],text=True).strip())
rust=target/"rust-1.85.1";rust.mkdir(exist_ok=True)
for name in ["COPYRIGHT","LICENSE-APACHE","LICENSE-MIT"]:
    shutil.copyfile(sysroot/"share/doc/rust"/name,rust/name)
(target/"README.txt").write_text(f"Original notices copied from {count} locked registry crates and Rust 1.85.1.\n"
    "Conservative dependency closure; not a claim that every crate is linked.\n"
    "See Cargo.lock and docs/DEPENDENCIES.md for dependency identities.\n"
    "No browser, Node, Python, Playwright or native libraries are bundled.\n"
    "Not a legal opinion or an independent license audit.\n",encoding="utf-8")
print(f"Collected {count} crate notices and Rust notices.")
