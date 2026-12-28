"""Headless Chromium integration: actual file:// offline jobs and live CSP checks."""
import argparse
import base64
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright, expect
from make_evidence import make

ROOT=Path(__file__).resolve().parents[2]
HTML=ROOT/"dist/ZeroLeak-Offline.html"
NATIVE=ROOT/"target/release/zeroleak"
def b64(b):return base64.b64encode(b).decode()
def main():
    parser=argparse.ArgumentParser();parser.add_argument("--report",type=Path);args=parser.parse_args()
    checks=[]
    def check(name,condition):
        assert condition,name
        checks.append(name)
        print("PASS:",name,flush=True)
    with tempfile.TemporaryDirectory() as t,sync_playwright() as p:
        temp=Path(t);make(temp)
        browser=p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or (shutil.which("chromium") if not os.environ.get("CI") else None),headless=True,args=["--no-sandbox"])
        context=browser.new_context(offline=True,accept_downloads=False,service_workers="block")
        page=context.new_page();requests=[];errors=[]
        page.on("request",lambda req:requests.append(req.url));page.on("pageerror",lambda error:errors.append(str(error)))
        page.goto(HTML.as_uri(),wait_until="load")
        check("file URL with browser network offline",page.locator("#status").inner_text().startswith("Ready"))
        page.locator("#demo").click()
        expect(page.locator("#status")).to_have_text(re.compile(r"^Completed"),timeout=32000)
        check("synthetic demo actual Rust WASM",json.loads(page.locator("#result").inner_text())==json.loads((ROOT/"examples/expected-plan.json").read_text()))
        def job(op,files,exp="",scope=""):
            page.locator("#operation").select_option(op)
            # Recreate file inputs even if selecting the same operation.
            page.locator("#clear").click()
            for i,f in enumerate(files):
                local=temp/f"browser-input-{i}.bin";local.write_bytes(f)
                page.locator(f"#input-{i}").set_input_files(str(local))
            if op in ("public","opening","chunk"):
                page.locator("#expected").fill(exp);page.locator("#scope").select_option(scope)
            page.locator("#run").click()
            expect(page.locator("#run")).to_be_enabled(timeout=32000)
            status=page.locator("#status").inner_text()
            result=page.locator("#result").inner_text()
            return status,json.loads(result) if result else None
        for op,files in [
            ("validate",[(ROOT/"examples/contract.json").read_bytes()]),
            ("plan",[(ROOT/"examples/contract.json").read_bytes(),(ROOT/"examples/policy.json").read_bytes()]),
            ("csv",[b'email,amount\nexample@example.invalid,10\n']),
            ("tsv",[b'email\tamount\nexample@example.invalid\t10\n']),
            ("semicolon",[b'email;amount\nexample@example.invalid;10\n']),
            ("jsonl",[b'{"email":"example@example.invalid"}\n']),
            ("text",["αβγ 한국어 example@example.invalid\n".encode()]),
            ("csv",[b'a,a\n1,2\n']),
            ("jsonl",[b'{"x":1,"x":2}\n']),
            ("text",[b'\xff'])
        ]:
            fpaths=[]
            for i,data in enumerate(files):
                f=temp/f"data-{i}";f.write_bytes(data);fpaths.append(str(f))
            command=[str(NATIVE)]+([op,*fpaths] if op in ("validate","plan") else ["scan",op,*fpaths,"--max-bytes","8388608","--max-rows","250000"])
            n=subprocess.run(command,capture_output=True,check=False)
            expected=json.loads(n.stdout if n.returncode==0 else n.stderr)
            status,got=job(op,files)
            check(f"browser/native semantic parity {op} #{len(checks)}",got==expected)
        status,got=job("text",[b"zero-leak-canary@example.invalid <img src=x onerror=alert(1)>"])
        check("scan output excludes raw canary and injected HTML",got is not None and "zero-leak-canary" not in page.locator("#result").inner_text() and page.locator("#result img").count()==0)
        large=("name,email,amount\n"+"".join(f"synthetic-{i},person{i}@example.invalid,{i%1000}\n" for i in range(100000))).encode()
        status,got=job("csv",[large])
        check("100,000-row bounded browser scan",got is not None and got.get("rows")==100000 and got["input_bytes"]==len(large))
        large_ms=float(re.search(r"Worker compute: ([0-9.]+) ms",status).group(1))
        pub=(temp/"envelope.json").read_bytes();key=(temp/"test.pub").read_bytes()
        manifest=(temp/"manifest.json").read_bytes();proof=(temp/"proof.json").read_bytes();chunk=(temp/"chunk").read_bytes()
        evidence_id=json.loads(pub)["body"]["evidence_id"]
        for op,files,expected in [
            ("public",[pub,key],"trusted_signature_verified_commitment_unopened"),
            ("opening",[pub,key,manifest],"private_commitment_opened_not_file_verification"),
            ("chunk",[pub,key,manifest,proof,chunk],"private_chunk_membership_verified_not_release_approval")
        ]:
            status,got=job(op,files,evidence_id,"release_replayed")
            check(f"browser Ed25519/Merkle {op}",got and got["status"]==expected)
        mutations=[
            ("public",[pub,b"\0"*32],"","", "wrong pinned key"),
            ("public",[pub+b"\n",key],"","","noncanonical wire"),
            ("public",[pub.replace(b'"body":',b'"body":null,"body":',1),key],"","","duplicate JSON key"),
            ("public",[pub.replace(b'"signature":"',b'"signature":"0',1),key],"","","signature length"),
            ("public",[pub,key],"0"*64,"","expected evidence ID mismatch"),
            ("public",[pub,key],"","release_and_analysis_replayed","scope mismatch"),
            ("opening",[pub,key,manifest.replace(b'"opening_nonce":"',b'"opening_nonce":"0',1)],"","","manifest mutation"),
            ("chunk",[pub,key,manifest,proof,chunk+b"x"],"","","chunk length"),
            ("chunk",[pub,key,manifest,proof,bytes([chunk[0]^1])+chunk[1:]],"","","chunk mutation"),
            ("chunk",[pub,key,manifest,proof.replace(b'"index":2',b'"index":0'),chunk],"","","proof index"),
            ("text",[b"x"*(8*1024*1024+1)],"","","oversized file"),
        ]
        for op,files,exp,scope,name in mutations:
            status,got=job(op,files,exp,scope)
            check(name,got is None and ("Rejected" in status or "exceeds" in status))
        # Verify real transfer detachment, protocol reject, worker no DOM,
        # and actual browser worker lifecycle (not a JS mock).
        facts=page.evaluate("""async () => {
          const raw=Uint8Array.from(atob(WORKER_BASE64),c=>c.charCodeAt(0));
          const url=URL.createObjectURL(new Blob([raw],{type:'text/javascript'}));
          const w=new Worker(url);
          try {
            const data=new Uint8Array([65]).buffer;
            const response=new Promise((resolve,reject)=>{w.onmessage=e=>resolve(e.data);w.onerror=reject;});
            w.postMessage({v:2,id:'a'.repeat(32),op:'text',inputs:[data],expected:'',scope:''},[data]);
            const detached=data.byteLength===0;
            return {detached,response:await response};
          }finally{w.terminate();URL.revokeObjectURL(url);}
        }""")
        check("transfer detached and worker protocol failed closed",facts["detached"] and not facts["response"]["ok"])
        page.evaluate("()=>{document.getElementById('demo').click();document.getElementById('cancel').click();}")
        page.wait_for_timeout(400)
        check("cancellation discards late result",page.locator("#status").inner_text().startswith("Cancelled") and not page.locator("#result").inner_text())
        page.locator("#demo").click();expect(page.locator("#status")).to_have_text(re.compile(r"^Completed"),timeout=32000)
        check("fresh worker succeeds after cancellation",bool(page.locator("#result").inner_text()))
        # Local blob requests are worker script loads, not network egress.
        check("no unexpected network requests",all(u==HTML.as_uri() or u.startswith("blob:") for u in requests))
        # Force a genuinely unresponsive dedicated worker in the test harness.
        # The production timer and cancellation path are unmodified.
        page.evaluate("""() => {
          const Original=window.Worker;
          window.__testWorkerTerminated=false;
          window.__testOriginalWorker=Original;
          window.__testSlowURL=URL.createObjectURL(new Blob(['self.onmessage=()=>{};'],{type:'text/javascript'}));
          window.Worker=class extends Original {
            constructor(){super(window.__testSlowURL);}
            terminate(){window.__testWorkerTerminated=true;super.terminate();}
          };
        }""")
        page.locator("#demo").click()
        expect(page.locator("#status")).to_have_text(re.compile(r"^Stopped: job exceeded"),timeout=33000)
        check("30-second deadline terminates unresponsive test worker",page.evaluate("()=>window.__testWorkerTerminated") and not page.locator("#result").inner_text())
        page.evaluate("()=>{window.Worker=window.__testOriginalWorker;URL.revokeObjectURL(window.__testSlowURL);}")
        page.set_viewport_size({"width":390,"height":844})
        check("mobile viewport does not overflow",page.evaluate("()=>document.documentElement.scrollWidth<=innerWidth"))

        check("no uncaught page errors",not errors)
        context.close()
        # Separate online, same-origin sentinel; CSP, not offline mode or CORS, must block.
        hits=[]
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path=="/":
                    self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.end_headers();self.wfile.write(HTML.read_bytes())
                else:
                    hits.append(self.path);self.send_response(200);self.end_headers();self.wfile.write(b"sentinel")
            def log_message(self,*_):pass
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            ctx=browser.new_context(service_workers="block");page=ctx.new_page()
            base=f"http://127.0.0.1:{server.server_port}";page.goto(base+"/")
            result=page.evaluate("""async (url)=>{
              const windowFetch=await fetch(url+'/window-probe').then(()=>false,()=>true);
              const wsrc=`self.onmessage=async e=>{
                const blocked=await fetch(e.data+'/worker-probe').then(()=>false,()=>true);
                let xhr=false;try{const x=new XMLHttpRequest();x.open('GET',e.data+'/xhr',false);x.send();}catch{ xhr=true; }
                let script=false;try{importScripts(e.data+'/script-probe');}catch{script=true;}
                self.postMessage({blocked,xhr,script,dom:typeof document==='undefined'});
              }`;
              const blob=URL.createObjectURL(new Blob([wsrc],{type:'text/javascript'}));
              const w=new Worker(blob);
              try{const answer=new Promise((resolve,reject)=>{w.onmessage=e=>resolve(e.data);w.onerror=reject;});w.postMessage(url);return {windowFetch,...await answer};}
              finally{w.terminate();URL.revokeObjectURL(blob);}
            }""",base)
            check("CSP blocks same-origin window fetch while online",result["windowFetch"])
            check("CSP inherited by blob worker: fetch and XHR blocked",result["blocked"] and result["xhr"])
            check("CSP inherited by blob worker: importScripts blocked",result["script"])
            check("worker has no document",result["dom"])
            check("network sentinel received no probe",not [x for x in hits if "probe" in x or x=="/xhr"])
            # Deliberately use script elements instead of automation eval (CDP eval bypasses CSP).
            executed=page.evaluate("""()=>{const s=document.createElement('script');s.textContent='window.__zl_injected=1';document.body.append(s);return window.__zl_injected===1;}""")
            check("CSP blocks unapproved inline script",not executed)
            ctx.close()
        finally:server.shutdown();server.server_close()
        browser_version=browser.version;browser.close()
    summary={"browser":browser_version,"checks":len(checks),"passed":checks,"large_scan":{"rows":100000,"bytes":len(large),"worker_compute_ms":large_ms},"offline_request_schemes":sorted({u.split(":")[0] for u in requests})}
    print(json.dumps(summary,indent=2))
    if args.report:args.report.write_text(json.dumps(summary,indent=2)+"\n")
if __name__=="__main__":main()
