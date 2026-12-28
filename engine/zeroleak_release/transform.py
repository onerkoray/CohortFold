"""Batch transformation; the independent verifier does not import this module."""
import hmac
import struct
import pyarrow as pa
from .formats import require

def frame(*parts):
    return b"".join(struct.pack(">I",len(p))+p for p in parts)

def pseudonym(key, dataset, release, namespace, value):
    msg=frame(b"ZeroLeak/token/v1",*(x.encode("utf-8") for x in (dataset,release,namespace,value)))
    return "zl1_"+hmac.digest(key,msg,"sha256").hex()

def output_schema(schema, table, rules):
    fields=[f for f in schema if rules[table+"."+f.name]["kind"]!="drop"]
    require(bool(fields),"empty_output_schema")
    return pa.schema(fields)

def apply(batch, schema, table, contract, policy, key):
    arrays=[]
    for f in schema:
        a=batch.column(batch.schema.get_field_index(f.name))
        action=policy["rules"][table+"."+f.name]
        k=action["kind"]
        if k=="keep":
            arrays.append(a);continue
        out=[]
        for v in a.to_pylist():
            if v is None: out.append(None)
            elif k=="redact": out.append("[REDACTED]")
            elif k=="bucket":
                w=action["width"]; n=(v//w)*w
                require(-(2**63)<=n<2**63,"bucket_overflow")
                out.append(n)
            elif k=="pseudonymize":
                out.append(pseudonym(key,contract["dataset_id"],policy["release_id"],action["namespace"],v))
            else: raise ValueError("unexpected rule")
        arrays.append(pa.array(out,type=f.type))
    return pa.RecordBatch.from_arrays(arrays,schema=schema)
