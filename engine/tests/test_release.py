"""Synthetic integration tests; no live records, external services or credentials."""
import copy
import hashlib
import hmac
import json
import os
from pathlib import Path
import subprocess
import sys
import sqlite3
import tempfile
import unittest
import datetime
from decimal import Decimal
import pyarrow as pa
import pyarrow.parquet as pq
from zeroleak_release.formats import EXT, writer
from zeroleak_release.transform import pseudonym

ROOT=Path(__file__).resolve().parents[1]
EXE=Path(os.environ.get("ZEROLEAK_PLANNER",ROOT/"target"/"debug"/("zeroleak.exe" if os.name=="nt" else "zeroleak")))
def save(path,table,fmt):
    with writer(path,fmt,table.schema) as write:
        for batch in table.to_batches(max_chunksize=2): write(batch)
def load(path,fmt):
    if fmt=="parquet":return pq.read_table(path)
    with pa.OSFile(str(path),"rb") as f:return pa.ipc.open_file(f).read_all()

class Release(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name);self.src=self.base/"source";self.src.mkdir()
        self.dst=self.base/"release";self.key=self.base/"key";self.key.write_bytes(bytes(range(32)));self.key.chmod(0o600)
        self.c=self.base/"contract.json";self.p=self.base/"policy.json"
        self.c.write_bytes((ROOT/"examples/contract.json").read_bytes())
        self.p.write_bytes((ROOT/"examples/policy.json").read_bytes())
        self.customers=pa.table({"customer_id":["A","B","Ç"],"email":["a@example.test",None,"c@example.test"],"age":pa.array([29,-1,None],pa.int64()),"token":["synthetic-canary",None,"synthetic-secret"]})
        self.orders=pa.table({"order_id":pa.array([1,2,3,4],pa.int64()),"customer_id":["A","B","A","Ç"],"total_cents":pa.array([99,101,200,400],pa.int64())})
    def write(self,fmt="parquet"):
        save(self.src/("customers"+EXT[fmt]),self.customers,fmt)
        save(self.src/("orders"+EXT[fmt]),self.orders,fmt)
    def exec(self,cmd="transform",inf="parquet",outf="arrow",ok=True,code=None):
        args=[sys.executable,"-m","zeroleak_release",cmd,"--planner",str(EXE),"--contract",str(self.c),"--policy",str(self.p),"--key",str(self.key),"--source",str(self.src),"--destination",str(self.dst),"--input-format",inf,"--output-format",outf]
        r=subprocess.run(args,capture_output=True,cwd=ROOT,timeout=60)
        if ok:
            self.assertEqual(r.returncode,0,r.stderr);self.assertFalse(r.stderr);return json.loads(r.stdout)
        self.assertNotEqual(r.returncode,0);self.assertFalse(r.stdout)
        if code:self.assertEqual(json.loads(r.stderr)["error"],code)
        self.assertNotIn(b"synthetic-canary",r.stderr);self.assertNotIn(str(self.base).encode(),r.stderr)
    def binding(self,c,p):
        self.c.write_text(json.dumps(c))
        r=subprocess.run([str(EXE),"validate",str(self.c)],capture_output=True,check=True)
        p["contract_digest"]=json.loads(r.stdout)["contract_digest"];self.p.write_text(json.dumps(p))
    def test_parquet_arrow_roundtrip(self):
        self.write();r=self.exec();self.assertEqual(r["rows"],{"customers":3,"orders":4})
        a=load(self.dst/"customers.arrow","arrow");b=load(self.dst/"orders.arrow","arrow")
        self.assertNotIn("token",a.column_names);self.assertEqual(a["age"].to_pylist(),[25,-5,None])
        self.assertEqual(a["email"].to_pylist(),["[REDACTED]",None,"[REDACTED]"])
        self.assertEqual(b["customer_id"][0],a["customer_id"][0]);self.assertEqual(b["total_cents"].to_pylist(),[99,101,200,400])
        self.assertEqual(self.exec("verify"),r)
    def test_arrow_parquet_roundtrip(self):
        self.write("arrow");r=self.exec(inf="arrow",outf="parquet");self.assertEqual(self.exec("verify","arrow","parquet"),r)
        self.assertFalse(pq.ParquetFile(self.dst/"customers.parquet").metadata.row_group(0).column(0).is_stats_set)
    def test_parquet_parquet(self):
        self.write();self.exec(outf="parquet");self.exec("verify",outf="parquet")
    def test_arrow_arrow(self):
        self.write("arrow");self.exec(inf="arrow");self.exec("verify",inf="arrow")
    def test_duplicate_pk(self):
        self.customers=self.customers.set_column(0,"customer_id",pa.array(["A","A","Ç"]))
        self.write();self.exec(ok=False,code="duplicate_primary_key");self.assertFalse(self.dst.exists())
    def test_orphan(self):
        self.orders=self.orders.set_column(1,"customer_id",pa.array(["A","B","MISSING","Ç"]))
        self.write();self.exec(ok=False,code="orphan_foreign_key");self.assertFalse(self.dst.exists())
    def test_null_nonnullable(self):
        self.customers=self.customers.set_column(0,"customer_id",pa.array(["A",None,"Ç"]))
        self.write();self.exec(ok=False,code="nonnull_violation");self.assertFalse(self.dst.exists())
    def test_drift_type(self):
        self.orders=self.orders.set_column(0,"order_id",pa.array([1,2,3,4],pa.int32()))
        self.write();self.exec(ok=False,code="schema_type");self.assertFalse(self.dst.exists())
    def test_extra_column(self):
        self.orders=self.orders.append_column("unexpected",pa.array([1,2,3,4]))
        self.write();self.exec(ok=False,code="schema_columns")
    def test_stale_policy(self):
        p=json.loads(self.p.read_text());p["contract_digest"]="sha256:"+"0"*64;self.p.write_text(json.dumps(p))
        self.write();self.exec(ok=False,code="planner_rejected")
    def test_wrong_key(self):
        self.write();self.exec();self.key.write_bytes(b"x"*32);self.exec("verify",ok=False,code="output_value_mismatch")
    def test_tamper_output(self):
        self.write();self.exec();path=self.dst/"orders.arrow"
        a=load(path,"arrow");a=a.set_column(2,a.schema.field(2),pa.array([99,0,200,400],pa.int64()));save(path,a,"arrow")
        self.exec("verify",ok=False)
    def test_manifest_tamper(self):
        self.write();self.exec();path=self.dst/"private-manifest.json";x=json.loads(path.read_text());x["rows"]["orders"]=9;path.write_text(json.dumps(x))
        self.exec("verify",ok=False,code="manifest_mismatch")
    def test_existing_destination(self):
        self.write();self.dst.mkdir();(self.dst/"sentinel").write_text("keep")
        self.exec(ok=False,code="destination_exists_or_parent_missing");self.assertEqual((self.dst/"sentinel").read_text(),"keep")
    def test_extra_output_file(self):
        self.write();self.exec();(self.dst/"extra.bin").write_bytes(b"test")
        self.exec("verify",ok=False,code="unexpected_output_files")
    def test_source_metadata_removed(self):
        self.customers=self.customers.replace_schema_metadata({b"private":b"synthetic-canary"})
        self.write();self.exec();self.assertIsNone(load(self.dst/"customers.arrow","arrow").schema.metadata)
    def test_bucket_overflow(self):
        self.customers=self.customers.set_column(2,"age",pa.array([-2**63,0,1],pa.int64()))
        self.write();self.exec(ok=False,code="bucket_overflow")
    def test_domain_separation(self):
        a=pseudonym(b"k"*32,"d","r","n","a")
        self.assertEqual(a,pseudonym(b"k"*32,"d","r","n","a"))
        for args in [("e","r","n","a"),("d","s","n","a"),("d","r","m","a"),("d","r","n","b")]:self.assertNotEqual(a,pseudonym(b"k"*32,*args))
        self.assertEqual(len(a),68)
    def test_composite_cycle_and_null_fk(self):
        def col(typ,nullable=False,sensitivity="public"):
            return {"data_type":typ,"nullable":nullable,"sensitivity":sensitivity}
        c={"schema_version":1,"dataset_id":"cyclic","tables":{},"relations":{}}
        for t in ["alpha","beta"]:
            c["tables"][t]={"columns":{"tenant":col("text",False,"direct_identifier"),"id":col("integer"),"other_tenant":col("text",True,"direct_identifier"),"other_id":col("integer",True),"day":col("date"),"amount":col("decimal"),"flag":col("boolean")},"primary_key":["tenant","id"]}
        for a,b in [("alpha","beta"),("beta","alpha")]:
            c["relations"][a+"_to_"+b]={"from_table":a,"from_columns":["other_tenant","other_id"],"to_table":b,"to_columns":["tenant","id"]}
        p={"schema_version":1,"policy_id":"test","release_id":"cycle","rules":{}}
        for t in c["tables"]:
            for n in c["tables"][t]["columns"]:
                p["rules"][t+"."+n]={"kind":"pseudonymize","namespace":("A" if (t=="alpha")==(n=="tenant") else "B")} if n in ["tenant","other_tenant"] else {"kind":"keep"}
        self.binding(c,p)
        for t in c["tables"]:
            values=pa.table({"tenant":[t+"X",t+"Y"],"id":pa.array([1,2],pa.int64()),"other_tenant":[("beta" if t=="alpha" else "alpha")+"X",None],"other_id":pa.array([1,None],pa.int64()),"day":pa.array([datetime.date(2026,1,1)]*2,pa.date32()),"amount":pa.array([Decimal("1.01"),Decimal("2.02")],pa.decimal128(10,2)),"flag":[True,False]})
            save(self.src/(t+".parquet"),values,"parquet")
        self.exec();self.exec("verify")
        # Partial NULL is deliberately rejected (MATCH FULL).
        self.dst=self.base/"another"
        path=self.src/"alpha.parquet";v=load(path,"parquet");v=v.set_column(3,"other_id",pa.array([1,2],pa.int64()));save(path,v,"parquet")
        self.exec(ok=False,code="partial_null_foreign_key")
    def test_sql_oracle_join_and_totals(self):
        self.write();self.exec()
        a=load(self.dst/"customers.arrow","arrow");b=load(self.dst/"orders.arrow","arrow")
        def independent_join(customers,orders):
            with sqlite3.connect(":memory:") as db:
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("CREATE TABLE customers(id TEXT PRIMARY KEY)")
                db.execute("CREATE TABLE orders(id INTEGER PRIMARY KEY, customer TEXT REFERENCES customers(id), amount INTEGER)")
                db.executemany("INSERT INTO customers VALUES(?)",[(x,) for x in customers["customer_id"].to_pylist()])
                db.executemany("INSERT INTO orders VALUES(?,?,?)",zip(orders["order_id"].to_pylist(),orders["customer_id"].to_pylist(),orders["total_cents"].to_pylist()))
                return db.execute("SELECT COUNT(*),SUM(amount) FROM orders JOIN customers ON orders.customer=customers.id").fetchone()
        self.assertEqual(independent_join(self.customers,self.orders),independent_join(a,b))
        self.assertEqual(independent_join(a,b),(4,800))
    @unittest.skipUnless(os.name=="posix","POSIX permissions only")
    def test_insecure_key_rejected(self):
        self.write();self.key.chmod(0o644);self.exec(ok=False,code="key_permissions")
    def test_keygen_exclusive(self):
        target=self.base/"new.key"
        cmd=[sys.executable,"-m","zeroleak_release","keygen",str(target)]
        r=subprocess.run(cmd,capture_output=True,cwd=ROOT);self.assertEqual(r.returncode,0)
        before=target.read_bytes();self.assertEqual(len(before),32)
        r=subprocess.run(cmd,capture_output=True,cwd=ROOT);self.assertNotEqual(r.returncode,0);self.assertEqual(before,target.read_bytes())
    def test_empty_tables(self):
        self.customers=self.customers.slice(0,0);self.orders=self.orders.slice(0,0)
        self.write();self.assertEqual(self.exec()["rows"],{"customers":0,"orders":0})
    def test_truncated_parquet(self):
        self.write();p=self.src/"orders.parquet";p.write_bytes(p.read_bytes()[:32]);self.exec(ok=False);self.assertFalse(self.dst.exists())

if __name__=="__main__":unittest.main()
