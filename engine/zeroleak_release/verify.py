"""Independent replay and relational audit. Does not import transformation code."""
import hashlib
import hmac
import json
import sqlite3
from pathlib import Path
from contextlib import closing
import pyarrow as pa
from .formats import reader, table_path, require
from .control import digest_file

def oracle_value(value, rule, c, p, key):
    if value is None or rule["kind"]=="keep":
        return value
    if rule["kind"]=="redact":
        return "[REDACTED]"
    if rule["kind"]=="bucket":
        width=rule["width"]
        return value - value % width
    if rule["kind"]=="pseudonymize":
        fields=["ZeroLeak/token/v1",c["dataset_id"],p["release_id"],rule["namespace"],value]
        encoded=bytearray()
        for f in fields:
            b=f.encode("utf-8")
            encoded.extend(len(b).to_bytes(4,"big"))
            encoded.extend(b)
        return "zl1_"+hmac.new(key,encoded,hashlib.sha256).hexdigest()
    raise ValueError("unexpected rule")

def key_digest(key, vals):
    # Schema types are checked separately; string representations of date/decimal
    # are canonical at the agreed scale. No raw keys are written to the index.
    encoded=json.dumps([str(v) for v in vals],ensure_ascii=False,separators=(",",":")).encode()
    return hmac.digest(key,b"ZeroLeak/index/v1\x00"+encoded,"sha256")

def tuples(batch, names):
    return zip(*(batch.column(batch.schema.get_field_index(n)).to_pylist() for n in names))

class Index:
    def __init__(self, db, key):
        self.db=db
        self.key=hmac.digest(key,b"ZeroLeak/private-index-key/v1","sha256")
        db.executescript("""
        PRAGMA cache_size=-8192;
        PRAGMA temp_store=FILE;
        PRAGMA journal_mode=DELETE;
        PRAGMA max_page_count=1048576;
        CREATE TABLE pk(side INTEGER, tab TEXT, k BLOB, PRIMARY KEY(side,tab,k)) WITHOUT ROWID;
        CREATE TABLE ref(side INTEGER, rel TEXT, tab TEXT, k BLOB, PRIMARY KEY(side,rel,tab,k)) WITHOUT ROWID;
        """)
    def insert(self,side,table,batch,c):
        pk=c["tables"][table]["primary_key"]
        if pk:
            def primary():
                for vals in tuples(batch,pk):
                    require(all(v is not None for v in vals),"null_primary_key")
                    yield side,table,key_digest(self.key,vals)
            try:
                self.db.executemany("INSERT INTO pk VALUES(?,?,?)",primary())
            except sqlite3.IntegrityError:
                require(False,"duplicate_primary_key")
        for rel,r in c["relations"].items():
            if r["from_table"]!=table: continue
            def foreign():
                for vals in tuples(batch,r["from_columns"]):
                    if all(v is None for v in vals): continue
                    require(all(v is not None for v in vals),"partial_null_foreign_key")
                    yield side,rel,r["to_table"],key_digest(self.key,vals)
            self.db.executemany("INSERT OR IGNORE INTO ref VALUES(?,?,?,?)",foreign())
        self.db.commit()
    def complete(self):
        require(self.db.execute("SELECT 1 FROM ref r WHERE NOT EXISTS (SELECT 1 FROM pk p WHERE p.side=r.side AND p.tab=r.tab AND p.k=r.k) LIMIT 1").fetchone() is None,"orphan_foreign_key")

def aligned(left,right):
    a=b=None
    ia=ib=0
    while True:
        if a is None or ia==a.num_rows:
            a=next(left,None);ia=0
            while a is not None and not a.num_rows: a=next(left,None)
        if b is None or ib==b.num_rows:
            b=next(right,None);ib=0
            while b is not None and not b.num_rows: b=next(right,None)
        if a is None or b is None:
            require(a is None and b is None,"row_count_mismatch")
            return
        n=min(a.num_rows-ia,b.num_rows-ib)
        yield a.slice(ia,n),b.slice(ib,n)
        ia+=n;ib+=n

def verify(c,p,key,src,dst,in_fmt,out_fmt,index_file):
    counts={}
    types={}
    with closing(sqlite3.connect(index_file)) as db:
        index=Index(db,key)
        for table,t in sorted(c["tables"].items()):
            ins=table_path(src,table,in_fmt); outs=table_path(dst,table,out_fmt)
            columns={n:s for n,s in t["columns"].items() if p["rules"][table+"."+n]["kind"]!="drop"}
            count=0
            with reader(ins,in_fmt,t["columns"]) as (si,ib), reader(outs,out_fmt,columns,True) as (so,ob):
                types[table]={f.name:f.type for f in si}
                require(all(so.field(f.name).type==f.type for f in si if f.name in columns),"output_type_changed")
                for a,b in aligned(iter(ib),iter(ob)):
                    for n in so.names:
                        rule=p["rules"][table+"."+n]
                        x=a.column(a.schema.get_field_index(n)); y=b.column(b.schema.get_field_index(n))
                        if rule["kind"]=="keep": expected=x
                        else: expected=pa.array([oracle_value(v,rule,c,p,key) for v in x.to_pylist()],type=y.type)
                        require(expected.equals(y),"output_value_mismatch")
                    index.insert(0,table,a,c)
                    index.insert(1,table,b,c)
                    count+=a.num_rows
            counts[table]=count
        for r in c["relations"].values():
            for x,y in zip(r["from_columns"],r["to_columns"]):
                require(types[r["from_table"]][x]==types[r["to_table"]][y],"foreign_key_physical_type_mismatch")
        index.complete()
    return counts

def hashes(c,directory,fmt):
    return {t:digest_file(table_path(directory,t,fmt)) for t in sorted(c["tables"])}
