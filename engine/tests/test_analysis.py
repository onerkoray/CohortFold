import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from fractions import Fraction as F
from collections import Counter
import itertools
import random
import pyarrow as pa
from zeroleak_analysis.metrics import risk,loss,aggregate,workload,tv,wasserstein
from zeroleak_analysis.dataset import Dataset, checked_tables
from zeroleak_analysis.spec import validate,probability
from zeroleak_analysis.engine import dominates,frontier,assessment
from zeroleak_release.formats import Rejected,writer

ROOT=Path(__file__).resolve().parents[1]
EXE=Path(os.environ.get("ZEROLEAK_PLANNER",ROOT/"target"/"debug"/("zeroleak.exe" if os.name=="nt" else "zeroleak")))
C=json.loads((ROOT/"examples/contract.json").read_text());P=json.loads((ROOT/"examples/policy.json").read_text())
SPEC=json.loads((ROOT/"examples/analysis-spec.json").read_text())
def sample(rows):
    return SimpleNamespace(rows={"t":rows},columns={"t":set(rows[0]) if rows else {"q","s"}})
def rp(**kw):
    return dict({"id":"r","table":"t","qi":["q"],"min_k":2,"sensitive":"s","min_l":2,"distance":"categorical","max_t":"0.5"},**kw)

class Metrics(unittest.TestCase):
    def test_known_k_l_t(self):
        d=sample([{"q":0,"s":"a"},{"q":0,"s":"b"},{"q":1,"s":"a"},{"q":2,"s":"a"}])
        r=risk(d,rp())
        self.assertEqual((r["min_k"],r["distinct_l"],r["unique_fraction"],r["mean_match_risk"],r["max_match_risk"],r["max_t"]),(1,1,F(1,2),F(3,4),F(1),F(1,4)))
    def test_balanced_distribution(self):
        d=sample([{"q":g,"s":s} for g in range(3) for s in ["a","b"]])
        r=risk(d,rp());self.assertEqual((r["min_k"],r["distinct_l"],r["max_t"]),(2,2,0))
    def test_homogeneous_sensitive(self):
        d=sample([{"q":0,"s":"a"}]*10)
        r=risk(d,rp());self.assertEqual(r["distinct_l"],1);self.assertEqual(r["max_t"],0)
    def test_null_qi_and_sensitive(self):
        d=sample([{"q":None,"s":None},{"q":None,"s":"a"},{"q":1,"s":"a"}])
        r=risk(d,rp());self.assertEqual(r["classes"],2);self.assertEqual(r["distinct_l"],1);self.assertEqual(r["sensitive_missing_fraction"],F(1,3))
    def test_ordered_distance(self):
        d=sample([{"q":0,"s":0},{"q":0,"s":0},{"q":1,"s":10},{"q":1,"s":10}])
        self.assertEqual(risk(d,rp(distance="ordered"))["max_t"],F(1,2))
        self.assertEqual(wasserstein(Counter({0:1}),Counter({0:1,2:1,10:1}),1,3,[0,2,10]),F(2,5))
    def test_ordered_null_unknown(self):
        self.assertEqual(risk(sample([{"q":0,"s":None}]),rp(distance="ordered"))["status"],"unknown")
    def test_ordered_constant_zero(self):
        self.assertEqual(risk(sample([{"q":0,"s":5}]),rp(distance="ordered"))["max_t"],0)
    def test_empty_and_dropped_unknown(self):
        self.assertEqual(risk(sample([]),rp())["reason"],"empty_population")
        self.assertEqual(risk(sample([{"s":1}]),rp())["reason"],"required_field_dropped")
    def test_brute_tv_random(self):
        rng=random.Random(4)
        for _ in range(50):
            rows=[{"q":rng.randrange(5),"s":rng.randrange(4)} for _ in range(30)]
            r=risk(sample(rows),rp())
            expected=[]
            for g in {x["q"] for x in rows}:
                a=[x["s"] for x in rows if x["q"]==g]
                expected.append(sum(abs(F(a.count(v),len(a))-F(sum(x["s"]==v for x in rows),len(rows))) for v in range(4))/2)
            self.assertEqual(r["max_t"],max(expected))
    def test_ordered_direct_integral(self):
        self.assertEqual(wasserstein(Counter({2:2}),Counter({0:1,2:2,10:1}),2,4,[0,2,10]),F(1,4))
    def test_loss_signed_zero(self):
        self.assertEqual(loss({():F(-2)},{():F(2)}),1)
        self.assertEqual(loss({():F(0)},{():F(0)}),0)
        self.assertEqual(loss({("a",):F(1)},{("b",):F(1)}),1)
    def test_loss_symmetry_and_bounded(self):
        for a,b in itertools.product(range(-5,6),repeat=2):
            x=loss({():F(a)},{():F(b)});self.assertTrue(0<=x<=1);self.assertEqual(x,loss({():F(b)},{():F(a)}))
    def test_pareto_ties_infeasible(self):
        pts=[("a",[F(1,2),F(1,2)],True),("b",[F(1,2),F(1,2)],True),("c",[F(3,4),F(1,2)],True),("d",[F(0),F(0)],False),("e",None,False),("f",[F(0),F(1)],True)]
        self.assertEqual(frontier(pts),["a","b","f"])
    def test_pareto_exhaustive_oracle(self):
        rng=random.Random(7)
        for _ in range(40):
            a=[(str(i),[F(rng.randrange(5)),F(rng.randrange(5)),F(rng.randrange(5))],i%4!=0) for i in range(20)]
            expected=[i for i,x,ok in a if ok and not any(j!=i and yes and all(u<=v for u,v in zip(y,x)) and y!=x for j,y,yes in a)]
            self.assertEqual(frontier(a),expected)
    def test_spec_rejects_unknown_and_secret(self):
        s=copy.deepcopy(SPEC);s["risk_profiles"][0]["qi"]=["token"]
        with self.assertRaises(Rejected):validate(s,C,P)
        s=copy.deepcopy(SPEC);s["wrong"]=True
        with self.assertRaises(Rejected):validate(s,C,P)
    def test_spec_rejects_invalid_probability(self):
        for v in ["1e99999999",True,"-1","1.1",float("nan")]:
            with self.assertRaises(Rejected):probability(v)
    def test_spec_rejects_nonkey_search(self):
        s=copy.deepcopy(SPEC);s["search"]["axes"][0]["field"]="customers.customer_id"
        with self.assertRaises(Rejected):validate(s,C,P)
    def test_spec_rejects_transformed_sensitive_attribute(self):
        s=copy.deepcopy(SPEC)
        s["risk_profiles"][0].update(sensitive="email",distance="categorical",min_l=1,max_t="1")
        with self.assertRaises(Rejected):validate(s,C,P)
    def test_histogram_support_and_tv(self):
        def d(vals):
            return SimpleNamespace(contract={"relations":{}},rows={"t":[{"a":v} for v in vals]},columns={"t":{"a"}})
        q={"id":"hist","table":"t","group_by":["t.a"],"op":"count","weight":1}
        r=workload(d([1,1,2,2]),d([1,1,1,3]),[q])["queries"][0]
        self.assertEqual(r["histogram_tv"],F(1,2));self.assertEqual(r["group_support_jaccard"],F(1,3))
    def test_spec_rejects_unrelated_join(self):
        s=copy.deepcopy(SPEC);s["workload"][0]["relation"]="order_customer"
        with self.assertRaises(Rejected):validate(s,C,P)
    def test_unknown_query_does_not_renormalize(self):
        d=SimpleNamespace(contract={"relations":{}},rows={"t":[{"a":1}]},columns={"t":{"a"}})
        q=[{"id":"yes","table":"t","group_by":[],"op":"count","weight":1},{"id":"no","table":"t","group_by":[],"op":"sum","measure":"t.b","weight":99}]
        self.assertIsNone(workload(d,d,q)["weighted_loss"])
    def test_mean_all_null_unknown(self):
        d=SimpleNamespace(contract={"relations":{}},rows={"t":[{"a":None}]},columns={"t":{"a"}})
        q={"id":"mean","table":"t","group_by":[],"op":"mean","measure":"t.a","weight":1}
        self.assertEqual(aggregate(d,q),(None,"undefined_mean"))

class Integration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.src=self.root/"in";self.src.mkdir();self.dst=self.root/"out"
        self.key=self.root/"key";self.key.write_bytes(bytes(range(32)));self.key.chmod(0o600)
        self.spec=self.root/"spec.json";self.spec.write_text(json.dumps(SPEC))
        self.c=ROOT/"examples/contract.json";self.p=ROOT/"examples/policy.json"
        self.data={"customers":pa.table({"customer_id":["a","b","c","d","e","f"],"email":["canary@example.test"]*6,"age":pa.array([20,21,22,24,26,27],pa.int64()),"token":["secret-canary"]*6}),
                   "orders":pa.table({"order_id":pa.array([1,2,3,4,5,6],pa.int64()),"customer_id":["a","b","c","d","e","f"],"total_cents":pa.array([100,200,300,400,500,600],pa.int64())})}
        for t,tab in self.data.items():
            with writer(self.src/(t+".parquet"),"parquet",tab.schema) as w:
                for b in tab.to_batches():w(b)
    def args(self):
        return ["--planner",str(EXE),"--contract",str(self.c),"--policy",str(self.p),"--key",str(self.key),"--source",str(self.src),"--input-format","parquet"]
    def call(self,module,cmd,extra,ok=True):
        p=subprocess.run([sys.executable,"-m",module,cmd]+self.args()+extra,cwd=ROOT,capture_output=True,timeout=90)
        if ok:
            self.assertEqual(p.returncode,0,p.stderr);self.assertNotIn(b"secret-canary",p.stdout);self.assertNotIn(b"canary@example.test",p.stdout);return json.loads(p.stdout)
        self.assertNotEqual(p.returncode,0);self.assertFalse(p.stdout);self.assertNotIn(str(self.root).encode(),p.stderr)
    def release(self):
        self.call("zeroleak_release","transform",["--destination",str(self.dst),"--output-format","arrow"])
    def evaluate(self,ok=True):
        return self.call("zeroleak_analysis","evaluate",["--destination",str(self.dst),"--output-format","arrow","--spec",str(self.spec)],ok)
    def optimize(self):
        return self.call("zeroleak_analysis","optimize",["--spec",str(self.spec)])
    def test_evaluate_verified_release(self):
        self.release();r=self.evaluate();self.assertEqual(r["engine_version"],"0.4.0-preview.1");self.assertEqual(r["planner_version"],"0.3.0-preview.1")
        a=r["assessment"];self.assertEqual(a["risks"][0]["target"]["min_k"],2)
        u={q["id"]:q for q in a["utility"]["queries"]};self.assertEqual(u["orders_total"]["loss"],0)
    def test_manifest_tamper_fails(self):
        self.release();(self.dst/"private-manifest.json").write_text("{}");self.evaluate(False)
    def test_optimize_reproducible(self):
        a=self.optimize();b=self.optimize();self.assertEqual(a,b);self.assertEqual(len(a["candidates"]),6)
        self.assertFalse(self.dst.exists());self.assertTrue(a["pareto_frontier"])
        for c in a["candidates"]:
            if c["id"] in a["pareto_frontier"]:self.assertEqual(c["assessment"]["status"],"constraints_met_not_approval")
    def test_infeasible(self):
        s=copy.deepcopy(SPEC);s["risk_profiles"][0]["min_k"]=100;self.spec.write_text(json.dumps(s))
        r=self.optimize();self.assertEqual(r["search_status"],"no_feasible_candidate");self.assertEqual(r["pareto_frontier"],[])
    def test_independent_join_sql(self):
        import sqlite3
        d=Dataset(C,self.data)
        q={"id":"join","table":"orders","relation":"order_customer","group_by":["customers.age"],"op":"sum","measure":"orders.total_cents","weight":1}
        actual,error=aggregate(d,q);self.assertIsNone(error)
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE c(id TEXT, age INT)");db.execute("CREATE TABLE o(id TEXT, total INT)")
            db.executemany("INSERT INTO c VALUES(?,?)",zip(self.data["customers"]["customer_id"].to_pylist(),self.data["customers"]["age"].to_pylist()))
            db.executemany("INSERT INTO o VALUES(?,?)",zip(self.data["orders"]["customer_id"].to_pylist(),self.data["orders"]["total_cents"].to_pylist()))
            expected={(age,):F(total) for age,total in db.execute("SELECT age,SUM(total) FROM c JOIN o USING(id) GROUP BY age")}
        self.assertEqual(actual,expected)
    def test_analysis_resource_limit(self):
        from unittest.mock import patch
        with patch("zeroleak_analysis.dataset.MAX_ROWS",5):
            with self.assertRaisesRegex(Rejected,"analysis_resource_limit"):
                checked_tables(C,self.src,"parquet")
    def test_duplicate_primary_key_rejected(self):
        d=dict(self.data);d["customers"]=d["customers"].set_column(0,"customer_id",pa.array(["a"]*6))
        with self.assertRaisesRegex(Rejected,"duplicate_primary_key"):Dataset(C,d)
    def test_orphan_rejected(self):
        data=dict(self.data);data["orders"]=data["orders"].set_column(1,"customer_id",pa.array(["missing"]*6))
        with self.assertRaises(Rejected):Dataset(C,data)
if __name__=="__main__":unittest.main()
