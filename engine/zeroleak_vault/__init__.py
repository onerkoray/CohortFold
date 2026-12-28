"""ZeroLeak local vault v1. All cryptographic operations use established libraries."""
import base64
from dataclasses import dataclass
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
from zeroleak_release.control import unique, VERSION, bounded_read
from zeroleak_release.formats import require, reader, table_path
from zeroleak_release.transform import pseudonym

MAGIC = b"ZLVAULT1"
LIMIT = 8 * 1024**2
DOCUMENT = 1024**2
ATTACHMENT = 4 * DOCUMENT
MAX_MAP = 20000
ITERATIONS = 600000
HEADER = struct.Struct(">8s16sI16s12s12s")
WRAP = b"ZeroLeak/vault/v1/wrap\0"
DATA = b"ZeroLeak/vault/v1/data\0"


def read_private(path, cap=LIMIT, secret=False):
    """Bounded regular files. Reject links, devices and public key material."""
    return bounded_read(path, cap, private=secret)


def commit(path, data):
    """Write and fsync a private sibling, then publish without replacing any path."""
    path = Path(path)
    require(not path.is_symlink() and not path.exists(), "destination_exists")
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".zl-private-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp, path)
    finally:
        os.unlink(tmp)
    if os.name == "posix":
        dfd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)


def password(s):
    require(isinstance(s, str) and len(s) >= 16 and len(s.encode()) <= 1024 and
            not any(ord(c) < 32 or ord(c) == 127 for c in s) and s.strip().strip("\ufeff").strip(), "passphrase_policy")
    return s.encode()


def derive(s, salt):
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt,
                      iterations=ITERATIONS).derive(password(s))


def seal(payload, phrase, identity=None, revision=1):
    require(0 < revision <= 0xffffffff and 0 < len(payload) <= LIMIT-132, "size_or_revision")
    if identity is None:
        identity = os.urandom(16)
    require(len(identity) == 16, "identity_length")
    salt, wn, dn = os.urandom(16), os.urandom(12), os.urandom(12)
    header = HEADER.pack(MAGIC, identity, revision, salt, wn, dn)
    dek = AESGCM.generate_key(bit_length=256)
    wrapped = AESGCM(derive(phrase, salt)).encrypt(wn, dek, WRAP + header)
    return header + wrapped + AESGCM(dek).encrypt(dn, payload, DATA + header + wrapped)


def unseal(blob, phrase, pin=None):
    require(132 < len(blob) <= LIMIT, "vault_length")
    if pin is not None:
        require(hmac.compare_digest(hashlib.sha256(blob).hexdigest(), pin), "snapshot_mismatch")
    header, wrapped = blob[:68], blob[68:116]
    magic, identity, revision, salt, wn, dn = HEADER.unpack(header)
    require(magic == MAGIC and revision, "vault_format")
    dek = AESGCM(derive(phrase, salt)).decrypt(wn, wrapped, WRAP + header)
    payload = AESGCM(dek).decrypt(dn, blob[116:], DATA + header + wrapped)
    return payload, identity, revision


def validate_pair(contract, policy, planner):
    require(all(type(s) is str and 0 < len(s.encode()) <= DOCUMENT for s in (contract, policy)), "metadata_limit")
    frames = b"".join(struct.pack(">I",len(raw))+raw for raw in (contract.encode(),policy.encode()))
    result = subprocess.run([str(Path(planner).resolve()), "plan-stdin"],
                            input=frames, capture_output=True, timeout=30)
    require(result.returncode == 0, "planner_rejected")
    c,p,plan = (json.loads(x,object_pairs_hook=unique) for x in (contract,policy,result.stdout))
    require(plan["engine_version"]==VERSION and plan["status"]=="planned_not_executed" and
            plan["rules"]==p["rules"] and plan["contract_digest"]==p["contract_digest"], "plan_binding")
    return c,p


def valid_value(value):
    require(type(value) is str and 0 < len(value.encode()) <= 4096, "value_limit")


@dataclass
class Vault:
    contract: str
    policy: str
    rows: list
    attachment: str | None
    identity: bytes | None = None
    revision: int = 0

    def validate(self, planner):
        c,p = validate_pair(self.contract, self.policy, planner)
        names = {r["namespace"] for r in p["rules"].values() if r["kind"] == "pseudonymize"}
        require(type(self.rows) is list and len(self.rows) <= MAX_MAP, "map_limit")
        tokens, values = set(), set()
        for row in self.rows:
            require(type(row) is list and len(row)==3, "entry")
            ns,token,value = row
            valid_value(value)
            require(ns in names and re.fullmatch(r"zl1_[a-f0-9]{64}",token) and
                    token not in tokens and (ns,value) not in values, "mapping")
            tokens.add(token)
            values.add((ns,value))
        if self.attachment is not None:
            require(type(self.attachment) is str, "attachment")
            raw = base64.b64decode(self.attachment,validate=True)
            require(len(raw) <= ATTACHMENT and base64.b64encode(raw).decode()==self.attachment, "attachment")
        return c,p

    def save(self, phrase, planner):
        self.validate(planner)
        body = json.dumps([self.contract,self.policy,self.rows,self.attachment],
                          ensure_ascii=False,separators=(",",":")).encode()
        return seal(body,phrase,self.identity,self.revision+1)

    @classmethod
    def load(cls, blob, phrase, planner, pin=None):
        payload,identity,revision = unseal(blob,phrase,pin)
        a = json.loads(payload.decode("utf-8"))
        require(type(a) is list and len(a)==4, "payload")
        obj = cls(*a,identity,revision)
        obj.validate(planner)
        return obj

    def lookup(self, ns, token, *, consent=False):
        require(consent is True, "explicit_consent")
        for n,t,v in self.rows:
            if n == ns and t == token:
                return v
        raise ValueError("no_match")

    def index(self, planner, source, fmt, fields, key, *, consent=False):
        require(consent is True and len(key)==32 and fields and len(fields)==len(set(fields)), "index_authorization")
        c,p = self.validate(planner)
        def token(ns,v):
            return pseudonym(key,c["dataset_id"],p["release_id"],ns,v)
        mapped = {t:(n,v) for n,t,v in self.rows}
        require(all(hmac.compare_digest(t,token(n,v)) for t,(n,v) in mapped.items()),"token_key_mismatch")
        budget = sum(len(n.encode())+len(v.encode())+68 for n,v in mapped.values())
        for field in fields:
            rule = p["rules"][field]
            require(rule["kind"]=="pseudonymize","unauthorized_field")
            table,col = field.split(".")
            ns = rule["namespace"]
            with reader(table_path(source,table,fmt),fmt,c["tables"][table]["columns"]) as (_,batches):
                for batch in batches:
                    for scalar in batch.column(batch.schema.get_field_index(col)):
                        v = scalar.as_py()
                        if v is None:
                            continue
                        valid_value(v)
                        t = token(ns,v)
                        if t in mapped:
                            require(mapped[t]==(ns,v),"token_conflict")
                        else:
                            budget += len(ns.encode()) + len(v.encode()) + 68
                            require(len(mapped)<MAX_MAP and budget <= LIMIT,"mapping_limit")
                            mapped[t]=(ns,v)
        self.rows = [[n,t,v] for t,(n,v) in mapped.items()]

    def retokenize(self, planner, new_key, *, consent=False):
        require(consent is True and self.rows and len(new_key)==32,"explicit_consent")
        c,p = self.validate(planner)
        new = [[n,pseudonym(new_key,c["dataset_id"],p["release_id"],n,v),v] for n,_,v in self.rows]
        require(not {r[1] for r in new}.intersection(r[1] for r in self.rows),"key_reuse")
        self.rows = new
