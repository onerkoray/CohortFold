"""Check a trusted distribution inventory, optionally rejecting extra files."""
import argparse
import hashlib
from pathlib import Path
import re


def require(ok):
    if not ok:
        raise ValueError("invalid package inventory or content")


def check(root, strict=False):
    root=Path(root)
    manifest=root/"SHA256SUMS"
    require(manifest.is_file() and not manifest.is_symlink() and 0<manifest.stat().st_size<=1024**2)
    seen=set()
    for line in manifest.read_text(encoding="ascii").splitlines():
        found=re.fullmatch(r"([a-f0-9]{64})  ([a-zA-Z0-9_./+@-]+)",line)
        require(found)
        expected,name=found.groups()
        parts=name.split("/")
        require(not any(p in ("",".","..") for p in parts))
        require(name!="SHA256SUMS" and name.casefold() not in seen)
        seen.add(name.casefold())
        current=root
        for part in parts:
            current=current/part
            require(not current.is_symlink())
        require(current.is_file() and current.stat().st_size<=128*1024**2)
        with current.open("rb") as f:
            require(hashlib.file_digest(f,"sha256").hexdigest()==expected)
    require(seen)
    if strict:
        files=[]
        for p in root.rglob("*"):
            require(not p.is_symlink())
            if not p.is_dir() and p!=manifest:
                files.append(p.relative_to(root).as_posix().casefold())
        require(len(files)==len(seen) and set(files)==seen)
    return len(seen)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--strict",action="store_true",help="verify immediately after extraction")
    here=Path(__file__).resolve().parent
    try:
        n=check(here.parent if here.name=="scripts" else here,cli.parse_args().strict)
    except (OSError,ValueError):
        raise SystemExit("Package verification failed")
    print("PASS",n,"files matched. Publisher authentication requires an independent trust anchor.")
