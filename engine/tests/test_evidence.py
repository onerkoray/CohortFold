"""Independent cryptographic vectors, structural mutations and real release evidence."""
import argparse
import copy
import hashlib
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.exceptions import InvalidSignature
from zeroleak_evidence.protocol import *
from zeroleak_evidence.merkle import Accumulator,describe,proof,chunk_leaf,artifact_root
from zeroleak_evidence.audit_merkle import root,inclusion,file_check,bundle_root
from zeroleak_evidence.verify_cli import verify_public,verify_private,verify_chunk,open_private
from zeroleak_evidence.__main__ import create,keygen,prove,replay

ROOT=Path(__file__).resolve().parents[1]
EXE=Path(os.environ.get("ZEROLEAK_PLANNER",ROOT/"target"/"debug"/("zeroleak.exe" if os.name=="nt" else "zeroleak")))
class Crypto(unittest.TestCase):
    def test_rfc8032_vector1(self):
        seed=bytes.fromhex("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60")
        # RFC 8032 section 7.1 test 1; the seed is a public test vector, not a real key.
        key=Ed25519PrivateKey.from_private_bytes(seed)
        self.assertEqual(key.public_key().public_bytes_raw().hex(),"d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a")
        sig=bytes.fromhex("e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b")
        self.assertEqual(key.sign(b""),sig);key.public_key().verify(sig,b"")
    def test_ed25519_wrong_message(self):
        k=Ed25519PrivateKey.generate()
        with self.assertRaises(InvalidSignature):k.public_key().verify(k.sign(b"a"),b"b")
    def test_canonical_golden(self):
        self.assertEqual(canonical({"z":[True,None,15],"a":"x"}),b'{"a":"x","z":[true,null,15]}')
    def test_float_rejected(self):
        with self.assertRaises(Rejected):canonical({"x":1.0})
    def test_unicode_rejected(self):
        with self.assertRaises(Rejected):canonical({"x":"é"})
    def test_integer_range(self):
        for n in [-1,2**53]:
            with self.assertRaises(Rejected):canonical({"n":n})
    def test_strict_wire(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"doc"
            for data in [b'{"x":1,"x":2}',b'{"x": 1}',b'{"x":1.0}',b'{"x":NaN}',b'{"z":1,"a":2}',b'{"x":1}\n']:
                p.write_bytes(data)
                with self.assertRaises(Rejected):load_wire(p)
    def test_merkle_empty(self):
        self.assertEqual(Accumulator(FILE_NODE,FILE_EMPTY).root(),hashlib.sha256(FILE_EMPTY).digest())
    def test_merkle_known_two(self):
        a,b=b"a",b"b"
        leaves=[hashlib.sha256(CHUNK_DOMAIN+i.to_bytes(8,"big")+(1).to_bytes(8,"big")+x).digest() for i,x in enumerate([a,b])]
        acc=Accumulator(FILE_NODE,FILE_EMPTY)
        for x in leaves:acc.add(x)
        self.assertEqual(acc.root(),hashlib.sha256(FILE_NODE+leaves[0]+leaves[1]).digest())
    def test_merkle_stack_recursive_parity(self):
        rng=random.Random(2026)
        for n in range(0,258):
            leaves=[rng.randbytes(32) for _ in range(n)]
            a=Accumulator(FILE_NODE,FILE_EMPTY)
            for l in leaves:a.add(l)
            self.assertEqual(a.root(),root(leaves,FILE_NODE,FILE_EMPTY))
    def test_inclusion_exhaustive_small(self):
        for n in range(1,50):
            blocks=[f"block-{i}".encode() for i in range(n)]
            leaves=[chunk_leaf(i,b) for i,b in enumerate(blocks)];r=root(leaves,FILE_NODE,FILE_EMPTY).hex()
            for i,b in enumerate(blocks):
                s=[bytes.fromhex(x) for x in proof(leaves,i)]
                self.assertEqual(inclusion(b,i,n,s),r)
                self.assertNotEqual(inclusion(b+b"x",i,n,s),r)
    def test_proof_short_long(self):
        ls=[chunk_leaf(i,b"x") for i in range(3)];s=[bytes.fromhex(x) for x in proof(ls,0)]
        for x in (s[:-1],s+[b"0"*32]):
            with self.assertRaises(Rejected):inclusion(b"x",0,3,x)
    def test_repeated_chunk_position_bound(self):
        self.assertNotEqual(chunk_leaf(0,b"x"),chunk_leaf(1,b"x"))
    def test_cross_domain(self):
        x=b"abc";self.assertNotEqual(sha(CHUNK_DOMAIN+x),sha(ARTIFACT_DOMAIN+x))
    def test_partial_chunk_real_file(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"data";p.write_bytes(b"x"*(2*CHUNK)+b"last")
            d,ls=describe(p,"planner",retain=True);self.assertEqual(d["chunk_count"],3)
            file_check(p,d);self.assertEqual(inclusion(b"last",2,3,[bytes.fromhex(x) for x in proof(ls,2)]),d["merkle_root"])
            p.write_bytes(b"x"*(2*CHUNK)+b"lost")
            with self.assertRaises(Rejected):file_check(p,d)
    def test_empty_file_descriptor(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"empty";p.touch();d=describe(p,"planner");self.assertEqual(d["chunk_count"],0);file_check(p,d)
    def test_key_generation_exclusive(self):
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/"keys";keygen(path)
            before=(path/"signing.key").read_bytes()
            with self.assertRaises(Rejected):keygen(path)
            self.assertEqual((path/"signing.key").read_bytes(),before)
            self.assertEqual(len((path/"signing.pub").read_bytes()),32)
    def test_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            a=Path(t)/"a";b=Path(t)/"b";a.touch()
            try:b.symlink_to(a)
            except OSError:self.skipTest("symlinks unavailable")
            with self.assertRaises(Rejected):describe(b,"planner")

class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.base=Path(cls.tmp.name)
        cls.c=ROOT/"examples/contract.json";cls.p=ROOT/"examples/policy.json";cls.s=ROOT/"examples/analysis-spec.json"
        cls.src=cls.base/"input";cls.dst=cls.base/"output";cls.key=cls.base/"token.key"
        subprocess.run([sys.executable,str(ROOT/"scripts/generate_release_demo.py"),str(cls.src),"--format","parquet"],check=True,capture_output=True)
        from zeroleak_release.control import create_key
        from zeroleak_release.__main__ import run
        create_key(cls.key)
        cls.args=dict(planner=str(EXE),contract=str(cls.c),policy=str(cls.p),key=str(cls.key),source=str(cls.src),destination=str(cls.dst),input_format="parquet",output_format="arrow")
        run(argparse.Namespace(command="transform",**cls.args))
        cls.sign=cls.base/"sign";keygen(cls.sign);cls.pub=cls.sign/"signing.pub";cls.priv=cls.sign/"signing.key"
        cls.bundle=cls.base/"bundle";create(argparse.Namespace(bundle=str(cls.bundle),signing_key=str(cls.priv),spec=str(cls.s),**cls.args))
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.work=Path(self.t.name)
        self.b=self.work/"bundle";shutil.copytree(self.bundle,self.b)
        self.d=self.work/"output";shutil.copytree(self.dst,self.d)
    def check(self,b=None,d=None,spec=True):
        return verify_private(b or self.b,self.pub,self.c,self.p,EXE,self.src,d or self.d,self.s if spec else None)
    def body(self):return verify_public(self.b/"public-envelope.json",self.pub)
    def mutate(self,name,fun):
        p=self.b/name;v,_=load_wire(p);fun(v);p.write_bytes(canonical(v))
    def test_public_and_private_pass(self):
        b,m=self.check();self.assertEqual(b["scope"],"release_and_analysis_replayed")
        self.assertEqual(len(m["artifacts"]),12)
    def test_semantic_replay(self):
        r=replay(argparse.Namespace(bundle=str(self.b),trusted_key=str(self.pub),expected_id=None,spec=str(self.s),**{**self.args,"destination":str(self.d)}))
        self.assertEqual(r["status"],"semantic_replay_completed_not_release_approval")
    def test_public_minimization(self):
        b=self.body();raw=(self.b/"public-envelope.json").read_bytes()
        self.assertEqual(set(b),{"protocol","version","purpose","evidence_id","signer_id","private_commitment","scope"})
        for v in (b"customers",b"orders",b"opening_nonce",b"artifact_root",b"sha256",b"weighted_loss",b"private_input",str(self.base).encode()):
            self.assertNotIn(v,raw)
    def test_wrong_trusted_key(self):
        k=self.work/"wrong.pub";k.write_bytes(Ed25519PrivateKey.generate().public_key().public_bytes_raw())
        with self.assertRaisesRegex(Rejected,"untrusted_signer"):verify_public(self.b/"public-envelope.json",k)
    def test_signature_tamper(self):
        self.mutate("public-envelope.json",lambda x:x.update(signature="00"*64))
        with self.assertRaisesRegex(Rejected,"invalid_signature"):self.body()
    def test_scope_tamper(self):
        self.mutate("public-envelope.json",lambda x:x["body"].update(scope="release_replayed"))
        with self.assertRaisesRegex(Rejected,"invalid_signature"):self.body()
    def test_expected_id(self):
        with self.assertRaisesRegex(Rejected,"unexpected_evidence_id"):verify_public(self.b/"public-envelope.json",self.pub,"00"*32)
    def test_private_nonce_tamper(self):
        self.mutate("private-manifest.json",lambda x:x.update(opening_nonce="00"*32))
        with self.assertRaisesRegex(Rejected,"commitment_mismatch"):self.check()
    def test_artifact_order_tamper(self):
        self.mutate("private-manifest.json",lambda x:x["artifacts"].reverse())
        with self.assertRaises(Rejected):self.check()
    def test_report_tamper(self):
        p=self.b/"analysis-report.json";p.write_bytes(p.read_bytes()+b" ")
        with self.assertRaises(Rejected):self.check()
    def test_runtime_tamper(self):
        p=self.b/"runtime-manifest.json";p.write_bytes(p.read_bytes()+b" ")
        with self.assertRaises(Rejected):self.check()
    def test_output_tamper(self):
        p=self.d/"orders.arrow";data=bytearray(p.read_bytes());data[len(data)//2]^=1;p.write_bytes(data)
        with self.assertRaisesRegex(Rejected,"artifact_digest_mismatch"):self.check()
    def test_extra_output(self):
        (self.d/"extra").touch()
        with self.assertRaisesRegex(Rejected,"unexpected_output_files"):self.check()
    def test_extra_bundle(self):
        (self.b/"extra").touch()
        with self.assertRaisesRegex(Rejected,"unexpected_bundle_files"):self.check()
    def test_missing_spec(self):
        with self.assertRaisesRegex(Rejected,"spec_required_or_unexpected"):self.check(spec=False)
    def test_contract_tamper(self):
        c=self.work/"contract";c.write_bytes(self.c.read_bytes()+b" ")
        with self.assertRaises(Rejected):verify_private(self.b,self.pub,c,self.p,EXE,self.src,self.d,self.s)
    def test_chunk_proof_authenticated(self):
        p=prove(argparse.Namespace(bundle=str(self.b),trusted_key=str(self.pub),expected_id=None,artifact_id="planner",file=str(EXE),index=(EXE.stat().st_size-1)//CHUNK))
        pf=self.work/"proof";pf.write_bytes(canonical(p));chunk=self.work/"chunk";chunk.write_bytes(EXE.read_bytes()[p["index"]*CHUNK:(p["index"]+1)*CHUNK])
        verify_chunk(self.b,self.pub,pf,chunk)
        data=bytearray(chunk.read_bytes());data[0]^=1;chunk.write_bytes(data)
        with self.assertRaisesRegex(Rejected,"chunk_merkle_mismatch"):verify_chunk(self.b,self.pub,pf,chunk)
    def test_chunk_proof_wrong_id(self):
        p=prove(argparse.Namespace(bundle=str(self.b),trusted_key=str(self.pub),expected_id=None,artifact_id="planner",file=str(EXE),index=0))
        p["evidence_id"]="00"*32
        pf=self.work/"proof";pf.write_bytes(canonical(p));chunk=self.work/"chunk";chunk.write_bytes(EXE.read_bytes()[:CHUNK])
        with self.assertRaisesRegex(Rejected,"proof_binding"):verify_chunk(self.b,self.pub,pf,chunk)
    def test_independent_public_no_pyarrow(self):
        code='import sys;sys.modules["pyarrow"]=None;sys.modules["zeroleak_release"]=None;sys.modules["zeroleak_analysis"]=None;from zeroleak_evidence.verify_cli import verify_public;verify_public(sys.argv[1],sys.argv[2])'
        r=subprocess.run([sys.executable,"-c",code,str(self.b/"public-envelope.json"),str(self.pub)],cwd=ROOT,capture_output=True)
        self.assertEqual(r.returncode,0,r.stderr)
    def test_scope_pin_cli(self):
        r=subprocess.run([sys.executable,"-m","zeroleak_evidence.verify_cli","public","--trusted-key",str(self.pub),"--envelope",str(self.b/"public-envelope.json"),"--required-scope","release_replayed"],cwd=ROOT,capture_output=True)
        self.assertNotEqual(r.returncode,0);self.assertFalse(r.stdout);self.assertIn(b"unexpected_scope",r.stderr)
    def test_release_only(self):
        b=self.work/"release-only";create(argparse.Namespace(bundle=str(b),signing_key=str(self.priv),spec=None,**self.args))
        pub,m=verify_private(b,self.pub,self.c,self.p,EXE,self.src,self.dst)
        self.assertEqual(pub["scope"],"release_replayed");self.assertFalse((b/"analysis-report.json").exists())
    def test_reuse_key_rejected(self):
        with self.assertRaisesRegex(Rejected,"key_role_reuse"):create(argparse.Namespace(bundle=str(self.work/"new"),signing_key=str(self.key),spec=str(self.s),**self.args))
    def test_no_overwrite(self):
        with self.assertRaisesRegex(Rejected,"destination_exists"):create(argparse.Namespace(bundle=str(self.b),signing_key=str(self.priv),spec=str(self.s),**self.args))
    def test_unverified_release_rejected(self):
        p=self.d/"private-manifest.json";p.write_text("{}");new=self.work/"new"
        with self.assertRaises(Exception):create(argparse.Namespace(bundle=str(new),signing_key=str(self.priv),spec=str(self.s),**{**self.args,"destination":str(self.d)}))
        self.assertFalse(new.exists())
    def resign(self,m):
        m["artifact_root"]=artifact_root(m["artifacts"])
        private=canonical(m);(self.b/"private-manifest.json").write_bytes(private)
        envelope,_=load_wire(self.b/"public-envelope.json")
        envelope["body"]["private_commitment"]=sha(COMMIT_DOMAIN+private).hex()
        key=Ed25519PrivateKey.from_private_bytes(self.priv.read_bytes())
        envelope["signature"]=key.sign(SIG_DOMAIN+canonical(envelope["body"])).hex()
        (self.b/"public-envelope.json").write_bytes(canonical(envelope))
    def test_valid_signature_false_result_semantic_replay_rejects(self):
        report=self.b/"analysis-report.json";v=json.loads(report.read_bytes())
        v["assessment"]["status"]="constraints_met_not_approval"
        report.write_bytes(json.dumps(v,sort_keys=True,separators=(",",":")).encode())
        m,_=load_wire(self.b/"private-manifest.json")
        m["artifacts"]=[describe(report,"analysis_report") if x["id"]=="analysis_report" else x for x in m["artifacts"]]
        self.resign(m);self.check()
        with self.assertRaisesRegex(Rejected,"analysis_replay_mismatch"):
            replay(argparse.Namespace(bundle=str(self.b),trusted_key=str(self.pub),expected_id=None,spec=str(self.s),**{**self.args,"destination":str(self.d)}))
    @unittest.skipUnless(shutil.which("node"),"Node.js unavailable")
    def test_node_cross_language_private_and_public(self):
        base=["node",str(ROOT/"scripts/verify-evidence.mjs")]
        key=["--trusted-key",str(self.pub)]
        cmd=base+["public","--envelope",str(self.b/"public-envelope.json")]+key
        r=subprocess.run(cmd,capture_output=True);self.assertEqual(r.returncode,0,r.stderr)
        args=["--bundle",str(self.b),"--contract",str(self.c),"--policy",str(self.p),"--planner",str(EXE),"--source",str(self.src),"--destination",str(self.d),"--spec",str(self.s)]
        r=subprocess.run(base+["private"]+args+key,capture_output=True);self.assertEqual(r.returncode,0,r.stderr)
        (self.d/"orders.arrow").write_bytes(b"bad")
        r=subprocess.run(base+["private"]+args+key,capture_output=True);self.assertNotEqual(r.returncode,0);self.assertFalse(r.stdout)
        self.mutate("public-envelope.json",lambda x:x.update(signature="00"*64))
        r=subprocess.run(cmd,capture_output=True);self.assertNotEqual(r.returncode,0);self.assertFalse(r.stdout)
    @unittest.skipUnless(shutil.which("node"),"Node.js unavailable")
    def test_node_cross_language_chunk(self):
        i=(EXE.stat().st_size-1)//CHUNK
        p=prove(argparse.Namespace(bundle=str(self.b),trusted_key=str(self.pub),expected_id=None,artifact_id="planner",file=str(EXE),index=i))
        pf=self.work/"proof";pf.write_bytes(canonical(p));chunk=self.work/"chunk";chunk.write_bytes(EXE.read_bytes()[i*CHUNK:(i+1)*CHUNK])
        cmd=["node",str(ROOT/"scripts/verify-evidence.mjs"),"chunk","--bundle",str(self.b),"--trusted-key",str(self.pub),"--proof",str(pf),"--chunk",str(chunk)]
        r=subprocess.run(cmd,capture_output=True);self.assertEqual(r.returncode,0,r.stderr)
        p["siblings"].append("00"*32);pf.write_bytes(canonical(p))
        r=subprocess.run(cmd,capture_output=True);self.assertNotEqual(r.returncode,0)
    @unittest.skipUnless(shutil.which("openssl"),"OpenSSL CLI unavailable")
    def test_openssl_external_signature_verification(self):
        env,_=load_wire(self.b/"public-envelope.json")
        public=self.work/"pub.der";public.write_bytes(bytes.fromhex("302a300506032b6570032100")+self.pub.read_bytes())
        msg=self.work/"msg";msg.write_bytes(SIG_DOMAIN+canonical(env["body"]))
        sig=self.work/"sig";sig.write_bytes(bytes.fromhex(env["signature"]))
        cmd=["openssl","pkeyutl","-verify","-rawin","-pubin","-inkey",str(public),"-keyform","DER","-in",str(msg),"-sigfile",str(sig)]
        self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
        msg.write_bytes(msg.read_bytes()+b"x")
        self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)
    def test_signed_table_omission_rejected(self):
        m,_=load_wire(self.b/"private-manifest.json")
        m["artifacts"]=[d for d in m["artifacts"] if d["table"]!="orders"]
        self.resign(m);(self.d/"orders.arrow").unlink()
        with self.assertRaisesRegex(Rejected,"contract_table_coverage"):self.check()
    def test_nonce_unlinkability(self):
        b=self.work/"second";create(argparse.Namespace(bundle=str(b),signing_key=str(self.priv),spec=str(self.s),**self.args))
        first=self.body();other=verify_public(b/"public-envelope.json",self.pub)
        self.assertNotEqual(first["private_commitment"],other["private_commitment"]);self.assertNotEqual(first["evidence_id"],other["evidence_id"])
        self.assertEqual(first["signer_id"],other["signer_id"])

if __name__=="__main__":unittest.main()
