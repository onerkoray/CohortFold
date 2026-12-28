"""Offline Chromium and native vault cross-implementation acceptance."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import tempfile
import subprocess

from playwright.sync_api import sync_playwright,expect
from zeroleak_vault import Vault
from zeroleak_release.transform import pseudonym

CLI="target/release/zeroleak"
C=Path("examples/contract.json").read_text()
S=Path("examples/policy.json").read_text()
P="Synthetic α 中 🗝 2468"
N="Fresh synthetic credential 123"
V="東京 / İzmir • <script>sentinel</script>"
checks=[]


def check(label,ok):
    assert ok,label
    checks.append(label)
    print("PASS",label,flush=True)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--report",type=Path);ap.add_argument("--screen",type=Path)
    args=ap.parse_args()
    with tempfile.TemporaryDirectory() as td,sync_playwright() as pw:
        root=Path(td)
        key=os.urandom(32)
        token=pseudonym(key,"synthetic_orders","synthetic_release_a","customer",V)
        attachment=b"private-binary-blob\0"+bytes(range(256))
        def put(name,data):
            p=root/name;p.write_bytes(data);return p
        kp=put("token.key",key);att=put("private.bin",attachment)
        native=Vault(C,S,[["customer",token,V]],base64.b64encode(attachment).decode())
        original=put("native.zlv",native.save(P,CLI))
        b=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"),headless=True,args=["--no-sandbox"])
        ctx=b.new_context(offline=True,viewport={"width":1360,"height":920},accept_downloads=True,service_workers="block")
        page=ctx.new_page()
        req=[];errors=[];logs=[];downloads=[]
        page.on("request",lambda r:req.append(r.url.split(":")[0]))
        page.on("console",lambda m:logs.append(m.text))
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("download",lambda d:downloads.append(d.suggested_filename))
        page.goto(Path("dist/studio/ZeroLeak-Studio.html").resolve().as_uri())
        page.locator('[data-tab="vault"]').click()
        def el(id):return page.locator("#v-"+id)
        def fill(id,x):el(id).fill(x)
        def text(id):return el(id).text_content()
        def setup(mode,path=original,phrase=P,consent=True):
            el("mode").select_option(mode)
            if mode!="create":el("file").set_input_files(path)
            fill("pass",phrase)
            if mode in ["reveal","add","restore","extract","retire"] and consent:el("allow").check()
        def submit(ok=True):
            n=len(downloads)
            el("submit").click()
            expect(el("result")).to_contain_text("Revision " if ok else "Rejected",timeout=32000)
            assert len(downloads)==n
        def save(name):
            with page.expect_download(timeout=20000) as evt:el("submit").click()
            p=root/name;evt.value.save_as(p)
            return p
        if args.screen:page.screenshot(path=str(args.screen),full_page=True)
        setup("create");fill("confirm",P);el("att").set_input_files(att)
        created=save("browser.zlv")
        a=Vault.load(created.read_bytes(),P,CLI)
        check("WebCrypto output opens in native engine",a.revision==1 and json.loads(a.contract)==json.loads(C))
        check("browser-created attachment exact",base64.b64decode(a.attachment)==attachment)
        check("mapping disabled by default",a.rows==[])
        check("receipt digest independently checked",hashlib.sha256(created.read_bytes()).hexdigest() in text("digest"))
        check("input credentials cleared",el("pass").input_value()==el("confirm").input_value()=="")
        setup("verify");submit()
        check("native file accepted in WebCrypto","1 mappings" in text("result") and V not in page.content())
        setup("verify")
        page.evaluate("""async()=>{document.querySelector('#v-form').requestSubmit();
        while(!active) await new Promise(r=>setTimeout(r,1));
        document.querySelector('#cancel-job').click()}""")
        expect(el("result")).to_contain_text("Rejected")
        check("active worker cancellation",not text("digest") and not el("pass").input_value())
        setup("verify",phrase=N);submit(False)
        check("wrong password produces no output",not text("digest") and not text("output"))
        setup("verify");fill("pin","f"*64);submit(False)
        check("untrusted snapshot pin blocked",not text("output"))
        for offset in (10,27,30,44,56,69,115,116,-1):
            tampered=bytearray(original.read_bytes());tampered[offset]^=1
            setup("verify",put("modified.zlv",tampered));submit(False)
            check("tamper rejected at offset "+str(offset),not text("output"))
        setup("reveal",consent=False);fill("ns","customer");fill("token",token)
        check("explicit consent enforced by form",not page.locator("#v-form").evaluate("f=>f.checkValidity()"))
        el("allow").check();submit()
        check("selective Unicode reveal",text("output")==V and el("output").locator("script").count()==0)
        page.wait_for_timeout(30500)
        check("automatic reveal expiry after 30 seconds",not text("output"))
        el("clear").click();check("clear removes original",V not in page.content() and not text("output"))
        setup("reveal");fill("ns","wrong");fill("token",token);submit(False)
        check("namespace mismatch blocked",not text("output"))
        setup("add",created);fill("ns","customer");fill("value",V);el("key").set_input_files(kp)
        added=save("mapping.zlv")
        check("browser HMAC equals release transformer",text("output")==token)
        mapped=Vault.load(added.read_bytes(),P,CLI)
        check("native selectively resolves browser mapping",mapped.lookup("customer",token,consent=True)==V)
        pf=put("phrase",P.encode());pf.chmod(0o600);kp.chmod(0o600)
        independent=json.loads(subprocess.check_output(["node","scripts/verify-vault.mjs",added,pf,kp]))
        check("Node independently verifies browser envelope and token",independent["token_values_checked"]==1)
        check("mapping key and original absent from ciphertext",key not in added.read_bytes() and V.encode() not in added.read_bytes())
        setup("add",added);fill("ns","customer");fill("value","other");el("key").set_input_files(put("other.key",os.urandom(32)));submit(False)
        check("mapping key conflict rejected",not text("output"))
        setup("rotate",added);fill("next",N);fill("confirm",N)
        rotated=save("rotated.zlv")
        after=Vault.load(rotated.read_bytes(),N,CLI)
        check("browser re-encryption revision and identity",after.revision==3 and after.identity==mapped.identity and after.rows==mapped.rows)
        setup("verify",rotated);submit(False)
        check("former credential rejected on new file",not text("output"))
        setup("extract",rotated,N);extracted=save("file")
        check("explicit attachment export exact",extracted.read_bytes()==attachment)
        setup("retire",rotated,N);retired=save("retired.zlv")
        check("mappings retired with project and attachment retained",Vault.load(retired.read_bytes(),N,CLI).rows==[] and Vault.load(retired.read_bytes(),N,CLI).attachment==a.attachment)
        setup("restore");submit()
        check("project restored through WASM plan",page.evaluate("validPlan() && state.prior.length===0"))
        setup("reveal");fill("ns","customer");fill("token",token);submit()
        page.locator('[data-tab="overview"]').click()
        check("leaving vault clears receipt",not text("output"))
        page.locator('[data-tab="vault"]').click()
        setup("verify")
        page.evaluate("document.querySelector('#v-form').requestSubmit();document.querySelector('#v-lock').click()")
        page.wait_for_timeout(600)
        check("lock cancels pending operation and resets workspace",not text("digest") and not page.evaluate("validPlan()") and not el("pass").input_value())
        page.set_viewport_size({"width":390,"height":844})
        for mode in ["create","add","rotate","reveal"]:
            el("mode").select_option(mode)
            check("mobile layout "+mode,page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
        check("no web requests",set(req)<=set(["blob","file","data"]))
        check("no page errors",not errors)
        check("no private sentinel in console",all(x not in "\n".join(logs) for x in (P,V,N,token)))
        result={"chromium":b.version,"checks":len(checks),"passed":checks,"request_schemes":sorted(set(req))}
        b.close()
        if args.report:args.report.write_text(json.dumps(result,indent=2)+"\n")
        print(len(checks),"PASS")
if __name__=="__main__":main()
