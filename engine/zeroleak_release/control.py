"""Trust boundary: Rust planner must accept the exact contract and policy bytes."""
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import stat
from .formats import require, regular, Rejected

VERSION = "0.3.0-preview.1"
def unique(pairs):
    out = {}
    for k,v in pairs:
        require(k not in out, "duplicate_json")
        out[k]=v
    return out

def bounded_read(path, limit, *, private=False, limit_code="file_limit"):
    """Check and read one open file. Callers must control the parent directories."""
    p = regular(path)
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(p, flags | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, "rb") as f:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and os.path.samestat(info, p.lstat()), "file_changed")
        require(info.st_size <= limit, limit_code)
        if private:
            require(info.st_nlink == 1, "key_links")
            if os.name == "posix":
                require(info.st_uid == os.geteuid() and not info.st_mode & 0o077, "key_permissions")
        data = f.read(limit + 1)
        after = os.fstat(fd)
        require(len(data) == info.st_size == after.st_size and info.st_mtime_ns == after.st_mtime_ns
                and info.st_ctime_ns == after.st_ctime_ns and os.path.samestat(after,p.lstat()), "file_changed")
        return data


def finite(value):
    parsed = float(value)
    require(math.isfinite(parsed), "nonfinite_number")
    return parsed


def read_json(path):
    data = bounded_read(path, 4*1024**2, limit_code="metadata_limit")
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique,
                      parse_constant=finite, parse_float=finite)


def same_json(left, right):
    # Python treats True, 1 and 1.0 as equal. The manifest contract distinguishes them.
    return json.dumps(left,sort_keys=True,allow_nan=False)==json.dumps(right,sort_keys=True,allow_nan=False)


def digest_file(path):
    regular(path)
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for b in iter(lambda:f.read(1024**2), b""):
            h.update(b)
    return h.hexdigest()

def validated(exe, contract_path, policy_path):
    require(all(regular(p).stat().st_size<=4*1024**2 for p in (contract_path,policy_path)), "metadata_limit")
    c0,p0=digest_file(contract_path),digest_file(policy_path)
    r=subprocess.run([str(Path(exe).resolve()),"plan",str(contract_path),str(policy_path)],
                     capture_output=True,timeout=30)
    require(r.returncode==0,"planner_rejected")
    c,p=read_json(contract_path),read_json(policy_path)
    plan=json.loads(r.stdout,object_pairs_hook=unique)
    require(plan["engine_version"]==VERSION and plan["status"]=="planned_not_executed" and
            same_json(plan["rules"],p["rules"]) and plan["contract_digest"]==p["contract_digest"],"planner_version_or_binding")
    require((c0,p0)==(digest_file(contract_path),digest_file(policy_path)),"metadata_changed")
    return c,p,plan

def read_key(path):
    data = bounded_read(path, 32, private=True, limit_code="key_length")
    require(len(data)==32, "key_length")
    return data


def create_key(path):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"wb") as f:
        f.write(os.urandom(32))
