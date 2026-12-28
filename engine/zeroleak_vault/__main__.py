"""One operation per process. Secrets never accepted as argument values."""
import argparse
import base64
from getpass import getpass, GetPassWarning
import hashlib
import json
import os
import sys
import warnings

from . import Vault, read_private, commit, require, password, ATTACHMENT, DOCUMENT


def prompt(path, confirm=False):
    if path:
        s = read_private(path,1024,True).decode()
    else:
        warnings.simplefilter("error",GetPassWarning)
        s = getpass("New passphrase: " if confirm else "Vault passphrase: ")
        if confirm:
            require(s==getpass("Repeat passphrase: "),"confirmation")
    password(s)
    return s


def main():
    ap = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    ops = ap.add_subparsers(dest="op",required=True)
    for op in ("keygen","create","verify","index","rotate","rekey-tokens","retire","reveal","extract","restore"):
        q = ops.add_parser(op,allow_abbrev=False)
        if op!="verify":
            q.add_argument("--out",required=True,help="New private path. Restore uses a new directory.")
        if op=="keygen":
            continue
        q.add_argument("--planner",required=True,help="Trusted native zeroleak CLI")
        q.add_argument("--pass-file",help="Private UTF-8 file, no newline. Default is hidden prompt.")
        if op=="create":
            q.add_argument("--contract",required=True)
            q.add_argument("--policy",required=True)
            q.add_argument("--attachment")
        else:
            q.add_argument("--vault",required=True)
            q.add_argument("--expect-sha256",help="Trusted exact snapshot digest")
        if op=="rotate":
            q.add_argument("--new-pass-file")
        if op in ("index","rekey-tokens"):
            q.add_argument("--token-key",required=True)
            q.add_argument("--allow-reversible",action="store_true",required=True)
        if op=="index":
            q.add_argument("--source",required=True)
            q.add_argument("--field",action="append",required=True)
            q.add_argument("--format",choices=["arrow","parquet"],required=True)
        if op in ("extract","restore","reveal"):
            q.add_argument("--allow-plaintext",action="store_true",required=True)
        if op=="reveal":
            q.add_argument("--namespace",required=True)
            q.add_argument("--token-file",required=True)
    a = ap.parse_args()
    if a.op=="keygen":
        commit(a.out,os.urandom(32))
        return {"status":"token_key_created"}
    phrase = prompt(a.pass_file,a.op=="create")
    if a.op=="create":
        doc = Vault(read_private(a.contract,DOCUMENT).decode(),read_private(a.policy,DOCUMENT).decode(),[],
                    base64.b64encode(read_private(a.attachment,ATTACHMENT)).decode() if a.attachment else None)
    else:
        blob = read_private(a.vault)
        doc = Vault.load(blob,phrase,a.planner,a.expect_sha256)
    if a.op=="rotate":
        new = prompt(a.new_pass_file,True)
        require(phrase!=new,"same_passphrase")
        phrase = new
    elif a.op=="index":
        doc.index(a.planner,a.source,a.format,a.field,read_private(a.token_key,32,True),consent=a.allow_reversible)
    elif a.op=="rekey-tokens":
        doc.retokenize(a.planner,read_private(a.token_key,32,True),consent=a.allow_reversible)
    elif a.op=="retire":
        doc.rows = []
    elif a.op=="extract":
        require(doc.attachment is not None,"no_attachment")
        commit(a.out,base64.b64decode(doc.attachment,validate=True))
    elif a.op=="restore":
        os.mkdir(a.out,0o700)
        commit(os.path.join(a.out,"contract.json"),doc.contract.encode())
        commit(os.path.join(a.out,"policy.json"),doc.policy.encode())
    elif a.op=="reveal":
        value = doc.lookup(a.namespace,read_private(a.token_file,68).decode(),consent=a.allow_plaintext)
        commit(a.out,value.encode())
    if a.op in ("create","index","rekey-tokens","rotate","retire"):
        blob = doc.save(phrase,a.planner)
        Vault.load(blob,phrase,a.planner)
        commit(a.out,blob)
    return {"status":"ok","operation":a.op,"snapshot_sha256":hashlib.sha256(blob).hexdigest(),
            "revision":int.from_bytes(blob[24:28],"big"),"entries":len(doc.rows),"attachment":doc.attachment is not None}


if __name__=="__main__":
    try:
        print(json.dumps(main()))
    except (Exception,KeyboardInterrupt):
        print('{"status":"rejected","reason":"check credentials, input, permissions and destination"}',file=sys.stderr)
        sys.exit(2)
