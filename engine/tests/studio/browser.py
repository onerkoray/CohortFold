"""Actual Chromium Studio acceptance and no-egress controls, synthetic inputs only."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[2]
DIST=ROOT/"dist/studio"
CLI=ROOT/"target/release/zeroleak"

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--report",type=Path);ap.add_argument("--screenshots",type=Path);args=ap.parse_args()
    checks=[]
    def check(name,condition=True):
        assert condition,name;checks.append(name);print("PASS:",name,flush=True)
    def snap(page,name):
        if args.screenshots:args.screenshots.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(args.screenshots/(name+".png")),full_page=True,animations="disabled")
    with tempfile.TemporaryDirectory() as td,sync_playwright() as p:
        tmp=Path(td)
        b=p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or (shutil.which("chromium") if not os.environ.get("CI") else None),headless=True,args=["--no-sandbox"])
        c=b.new_context(offline=True,accept_downloads=True,color_scheme="dark",viewport={"width":1440,"height":1000},service_workers="block")
        page=c.new_page();errors=[];requests=[]
        page.on("pageerror",lambda e:errors.append(str(e)));page.on("request",lambda req:requests.append(req.url))
        def tab(name):page.locator(f'[data-tab="{name}"]').click()
        def waitjob():
            expect(page.locator("#jobbar")).to_be_hidden(timeout=33000)
        def notice(regex):expect(page.locator("#global-status")).to_contain_text(re.compile(regex),timeout=33000)
        def txt(id):return page.locator("#"+id).text_content()
        def click(id):page.locator("#"+id).click()
        def fill(id,val):page.locator("#"+id).fill(val)
        def select(id,val):page.locator("#"+id).select_option(val)
        def expecttxt(id,val):expect(page.locator("#"+id)).to_have_text(val,timeout=33000)
        def download(id):
            with page.expect_download(timeout=15000) as d:click(id)
            out=tmp/d.value.suggested_filename;d.value.save_as(out);return json.loads(out.read_text())
        def field(name,datatype,sensitivity,rule,pk=False):
            click("new-field");fill("col-name",name);select("col-type",datatype);select("col-sensitivity",sensitivity);select("col-rule",rule)
            if pk:page.locator("#col-pk").check()
            page.locator("#column-form button[type=submit]").click()
        def relation(id,child,parent,mapping):
            click("new-relation");fill("relation-id",id);select("rel-from",child);select("rel-to",parent)
            for i,col in enumerate(mapping):select("rel-map-"+str(i),col)
            page.locator("#relation-form button[type=submit]").click()
        page.goto((DIST/"index.html").as_uri(),wait_until="load")
        check("homepage directly opens offline",page.title().startswith("CohortFold —"))
        check("portfolio palette and embedded Inter",page.evaluate("()=>getComputedStyle(document.body).backgroundColor==='rgb(11, 13, 16)' && document.fonts.check('14px Inter')"))
        snap(page,"home")
        page.get_by_text("Launch offline Studio").click()
        check("local homepage to Studio navigation",page.title().startswith("CohortFold Studio"))
        check("dashboard synthetic metrics",txt("metric-tables")=="2" and txt("metric-coverage")=="7/7")
        click("theme");check("light theme toggle",page.locator("html").get_attribute("data-theme")=="light");click("theme")
        page.locator("#preview-releases button").nth(1).click()
        check("overview changes wave",txt("preview-linked")=="14" and txt("preview-single")=="4")
        click("preview-play");page.keyboard.press("Escape")
        check("playback stops on escape",page.locator("#preview-play").get_attribute("data-running")=="false")
        click("preview-open");expect(page.locator("#h-export")).to_be_enabled()
        check("first entry keeps preview selection","R2" in txt("h-detail-title") and "10 of 14" in txt("h-explain"))
        tab("overview")
        page.locator('#policy-filters [data-rule="bucket"]').click()
        check("policy filter returns only age",page.locator("#policy-fields button").count()==1 and "customers.age" in txt("policy-fields"))
        page.locator("#policy-fields button").click()
        check("field opens correct editor",page.locator("#col-name").input_value()=="age" and page.locator("#col-rule").input_value()=="bucket")
        page.locator("#trace").check()
        check("related table and edge highlighted",page.locator("#dag .adjacent").count()==1 and page.locator("#dag .traced").count()==1)
        page.locator("#trace").uncheck()
        click("jump");fill("jump-query","overview");page.keyboard.press("Enter")
        expect(page.locator("#panel-overview")).to_be_visible()
        click("policy-all")
        check("filters clear",page.locator("#policy-fields button").count()==7)
        click("overview-compile");expecttxt("metric-gate","Compiled");waitjob()
        check("real WASM plan compiled",txt("metric-gate")=="Compiled")
        snap(page,"overview")
        tab("graph")
        check("compiled JSON matches golden Rust plan",json.loads(txt("plan-json"))==json.loads((ROOT/"examples/expected-plan.json").read_bytes()))
        check("initial graph has both nodes and one edge",page.locator("#dag [data-node]").count()==2 and page.locator("#dag .edge").count()==1)
        snap(page,"dag")
        node=page.locator('#dag [data-node="orders"]');before=node.get_attribute("transform");node.focus();node.press("ArrowRight")
        check("keyboard graph layout adjustment",node.get_attribute("transform")!=before and txt("metric-gate")=="Compiled")
        click("zoom-in");check("graph zoom",txt("zoom-value")=="120%");click("fit");check("graph reset",txt("zoom-value")=="100%")
        # Download a real compiled result.
        tab("artifacts");check("export real compiled plan",download("export-plan")==json.loads((ROOT/"examples/expected-plan.json").read_bytes()))
        tab("graph");fill("new-table","products");select("new-pk-type","integer");page.locator("#table-form button[type=submit]").click()
        check("add table changes model and rule coverage",txt("metric-tables")=="3" and txt("metric-coverage")=="7/8")
        check("edit invalidates prior plan export",page.locator("#export-plan").is_disabled() and txt("metric-gate")=="Draft")
        click("compile");expecttxt("plan-tag","Rejected");waitjob()
        check("stale binding or missing rule fails closed",json.loads(txt("plan-json"))["status"] in ("rejected","error"))
        select("table-select","products");select("col-sensitivity","public");select("col-rule","keep");page.locator("#column-form button[type=submit]").click()
        select("table-select","orders");field("product_id","integer","public","keep")
        relation("order_product","orders","products",["product_id"])
        check("new FK edge persisted",txt("metric-relations")=="2" and page.locator("#dag .edge").count()==2)
        relation("reverse_cycle","products","orders",["id"])
        notice("cycle rejected")
        check("cycle rejected atomically",txt("metric-relations")=="2" and "reverse_cycle" not in page.locator("#relation-list").inner_text())
        click("undo");check("undo restores previous graph",txt("metric-relations")=="1");click("redo");check("redo restores edge",txt("metric-relations")=="2")
        # Actual compound-key creation and ordered mapping.
        fill("new-table","warehouses");fill("new-pk","region");select("new-pk-type","text");page.locator("#table-form button[type=submit]").click()
        select("col-sensitivity","public");select("col-rule","keep");page.locator("#column-form button[type=submit]").click()
        field("code","integer","public","keep",True);select("table-select","orders");field("warehouse_region","text","public","keep");field("warehouse_code","integer","public","keep")
        relation("order_warehouse","orders","warehouses",["warehouse_region","warehouse_code"])
        check("compound FK ordered mapping edit",txt("metric-relations")=="3" and "warehouse_region, warehouse_code" in page.locator("#relation-list").inner_text())
        click("bind");notice("digest reviewed and bound");waitjob();click("compile");expecttxt("plan-tag","Planned");waitjob()
        check("edited compound graph compiles in Rust WASM",json.loads(txt("plan-json"))["status"]=="planned_not_executed")
        tab("artifacts");edited=download("export-contract");policy=download("export-policy")
        check("compound graph export metadata",edited["relations"]["order_warehouse"]["to_columns"]==["region","code"] and edited["relations"]["order_warehouse"]["from_columns"]==["warehouse_region","warehouse_code"])
        # Atomic import duplicate key / mismatched pair, preserve existing state.
        bad=tmp/"duplicate.json";bad.write_text('{"schema_version":1,"schema_version":2}')
        page.locator("#import-contract").set_input_files(str(bad));page.locator("#import-policy").set_input_files(str(ROOT/"examples/policy.json"));page.locator("#import-form button[type=submit]").click();notice("import pair rejected")
        check("malformed import preserves draft",txt("metric-tables")=="4" and txt("metric-gate")=="Compiled")
        page.locator("#import-contract").set_input_files(str(ROOT/"examples/contract.json"));page.locator("#import-policy").set_input_files(str(ROOT/"examples/policy.json"));page.locator("#import-form button[type=submit]").click();notice("imported atomically")
        check("validated pair imported and previous history cleared",txt("metric-tables")=="2" and txt("metric-gate")=="Compiled" and page.locator("#undo").is_disabled())
        # Cyclic but otherwise native-valid contract is not mislabeled as a DAG.
        cyclic={"schema_version":1,"dataset_id":"cyclic_demo","tables":{n:{"columns":{"id":{"data_type":"integer","nullable":False,"sensitivity":"public"}},"primary_key":["id"]} for n in ["a","b"]},
            "relations":{n:{"from_table":x,"from_columns":["id"],"to_table":y,"to_columns":["id"]} for n,x,y in [("a_b","a","b"),("b_a","b","a")]}}
        cf=tmp/"cyclic.json";cf.write_text(json.dumps(cyclic));digest=json.loads(subprocess.check_output([str(CLI),"validate",str(cf)]))["contract_digest"]
        pp={"schema_version":1,"policy_id":"cycle","release_id":"cycle","contract_digest":digest,"rules":{"a.id":{"kind":"keep"},"b.id":{"kind":"keep"}}};pf=tmp/"cyclic-policy.json";pf.write_text(json.dumps(pp))
        page.locator("#import-contract").set_input_files(str(cf));page.locator("#import-policy").set_input_files(str(pf));page.locator("#import-form button[type=submit]").click();expecttxt("side-dataset","cyclic_demo");notice("imported atomically");waitjob();tab("graph")
        check("native-valid cycle rendered honestly",txt("metric-dag")=="Cyclic graph" and "Cyclic relation graph" in txt("graph-label"))
        click("reset-demo");check("reset clears private workspace and history",txt("metric-tables")=="2" and txt("metric-gate")=="Draft" and page.locator("#undo").is_disabled())
        # Pareto default, exact report, chart and compare.
        tab("pareto");expecttxt("sim-count","6");waitjob();check("synthetic default exact two feasible Pareto points",txt("sim-feasible")=="2" and txt("sim-frontier")=="2")
        snap(page,"pareto")
        check("all six points rendered",page.locator("#pareto-chart .chart-point").count()==6)
        page.locator('#pareto-chart [data-candidate="candidate_006"]').click()
        check("chart point selection updates candidate inspector","30 years" in txt("candidate-detail"))
        click("set-b")
        page.locator('#pareto-chart [data-candidate="candidate_004"]').click()
        click("set-a");click("view-comparison")
        check("comparison shortcut keeps both picks",page.locator("#compare-a").input_value()=="candidate_004" and page.locator("#compare-b").input_value()=="candidate_006")
        select("compare-a","candidate_004");select("compare-b","candidate_006")
        check("candidate side-by-side comparison","15 years" in txt("comparison") and "30 years" in txt("comparison") and "B − A" in txt("comparison"))
        page.locator("#only-feasible").check();check("feasible filter affects graph and table",page.locator("#candidate-table tr").count()==2 and page.locator("#pareto-chart .chart-point").count()==2);page.locator("#only-feasible").uncheck()
        click("sort-candidate");check("utility ordering control",txt("sort-candidate")=="Sort by candidate ID")
        # Actual synthetic report and native spec downloads.
        tab("artifacts");r=download("export-sim");s=download("export-spec")
        check("download exact simulation result",r["pareto_frontier"]==["candidate_004","candidate_006"] and len(r["candidates"])==6 and r["candidates"][0]["objective_exact"])
        check("export matching Phase 4 spec",s["search"]["max_utility_loss"]=="0.45" and s["search"]["axes"][0]["widths"]==[2,5,10,15,20,30])
        tab("pareto");fill("sim-k","6");check("changed simulation controls invalidate apply until rerun",page.locator("#apply-candidate").is_disabled() and "previous settings" in txt("sim-source"))
        click("restore-simulation");expecttxt("sim-frontier","2");waitjob();page.locator('#candidate-table button[aria-label$="Inspect candidate_006"]').click()
        check("feasible compatible candidate can update draft",page.locator("#apply-candidate").is_enabled())
        click("apply-candidate");notice("applied to the draft");check("candidate application invalidates plan",txt("metric-gate")=="Draft")
        tab("artifacts");pout=download("export-policy");check("applied width is real exported rule",pout["rules"]["customers.age"]["width"]==30)
        tab("graph");click("compile");expecttxt("plan-tag","Planned");waitjob();check("applied candidate compiles",json.loads(txt("plan-json"))["rules"]["customers.age"]["width"]==30)
        tab("pareto");fill("sim-k","100");click("simulate");expecttxt("sim-frontier","0");waitjob();check("infeasible scenario has no frontier",txt("sim-feasible")=="0" and page.locator("#apply-candidate").is_disabled())
        page.locator("#native-file").set_input_files(str(ROOT/"examples/studio-native-report.json"));notice("objective and frontier consistency checked");waitjob()
        check("real native report inspection and exact frontier","Imported native objective report" in txt("sim-source") and txt("sim-frontier")=="2" and page.locator("#apply-candidate").is_disabled())
        bad_native=json.loads((ROOT/"examples/studio-native-report.json").read_text());bad_native["pareto_frontier"]=["candidate_001"];nfile=tmp/"bad-native.json";nfile.write_text(json.dumps(bad_native));page.locator("#native-file").set_input_files(str(nfile));notice("inconsistent frontier")
        check("forged native frontier fails closed",txt("sim-frontier")=="2")
        # Candidate scanner and evidence (actual original worker operations).
        tab("scan");click("scan-demo");expecttxt("scan-tag","Completed");waitjob()
        cli=json.loads(subprocess.check_output([str(CLI),"scan","jsonl",str(ROOT/"examples/synthetic-scan.jsonl"),"--max-bytes","8388608","--max-rows","250000"]))
        check("real scanner output matches native",json.loads(txt("scan-json"))==cli)
        data=tmp/"canary.txt";data.write_bytes(b"private-canary@example.invalid <img src=x onerror=alert(1)>")
        select("scan-format","text");page.locator("#scan-file").set_input_files(str(data));page.locator("#scan-form button[type=submit]").click();notice("Local scan completed");waitjob()
        check("raw canary and markup excluded from output","private-canary" not in txt("scan-json") and page.locator("#scan-result img").count()==0)
        badscan=tmp/"bad.jsonl";badscan.write_text('{"x":1,"x":2}\n');select("scan-format","jsonl");page.locator("#scan-file").set_input_files(str(badscan));page.locator("#scan-form button[type=submit]").click();expecttxt("scan-tag","Rejected");waitjob()
        check("duplicate JSON record rejected by Rust scanner",json.loads(txt("scan-json"))["code"]=="invalid_or_duplicate_jsonl")
        tab("evidence");click("evidence-demo");expecttxt("evidence-tag","Verified");waitjob();check("golden pinned Ed25519 vector verified",json.loads(txt("evidence-json"))["status"]=="trusted_signature_verified_commitment_unopened")
        # Synthetic generated Phase 5 opening and non-power-of-two chunk proof.
        ev=tmp/"evidence";subprocess.run([os.sys.executable,str(ROOT/"tests/portable/make_evidence.py"),str(ev)],cwd=ROOT,env={**os.environ,"PYTHONPATH":"."},check=True)
        select("evidence-op","chunk")
        for i,n in enumerate(["envelope.json","test.pub","manifest.json","proof.json","chunk"]):page.locator("#evidence-file-"+str(i)).set_input_files(str(ev/n))
        page.locator("#evidence-form button[type=submit]").click();notice("Evidence verification completed");waitjob()
        check("real private commitment and Merkle chunk verified",json.loads(txt("evidence-json"))["status"]=="private_chunk_membership_verified_not_release_approval")
        wrong=tmp/"wrong.pub";wrong.write_bytes(bytes(32));page.locator("#evidence-file-1").set_input_files(str(wrong));page.locator("#evidence-form button[type=submit]").click();expecttxt("evidence-tag","Rejected");waitjob()
        check("wrong pinned key rejected",json.loads(txt("evidence-json"))["code"]=="untrusted signer")
        # Cancellation and epoch protection.
        click("reset-demo");tab("scan");page.evaluate("()=>{document.getElementById('scan-demo').click();document.getElementById('cancel-job').click();}");page.wait_for_timeout(400)
        check("cancelled job cannot update result",txt("scan-tag")=="Not run")
        page.evaluate("()=>{document.getElementById('scan-demo').click();document.getElementById('reset-demo').click();}");page.wait_for_timeout(400)
        check("reset prevents stale job output",txt("scan-tag")=="Not run")
        tab("vault");fill("v-pass","synthetic-only-test-input")
        click("jump");fill("jump-query","overview");page.keyboard.press("Enter")
        check("jump navigation clears vault inputs",not page.locator("#v-pass").input_value())
        check("jump query not retained",not page.locator("#jump-query").input_value())
        # Chromium may leave a partially clipped tab focused after Tab or Shift+Tab.
        page.set_viewport_size({"width":320,"height":844})
        tabs=page.locator("#navigation [data-tab]")
        tabs.first.focus()
        for key,order in [("Tab",range(1,tabs.count())),("Shift+Tab",range(tabs.count()-2,-1,-1))]:
            for index in order:
                page.keyboard.press(key)
                expect(tabs.nth(index)).to_be_focused()
                assert tabs.nth(index).evaluate("""button=>{
                    const nav=button.parentElement.getBoundingClientRect();
                    const rect=button.getBoundingClientRect();
                    return rect.left>=nav.left-1 && rect.right<=nav.right+1;
                }"""), (key,index)
            check("320px section navigation fully visible with "+key)
        # Responsive across all sections and light palette.
        page.set_viewport_size({"width":390,"height":844})
        for name in ["overview","graph","pareto","scan","evidence","artifacts"]:
            tab(name);waitjob();check("mobile layout no viewport overflow "+name,page.evaluate("()=>document.documentElement.scrollWidth<=innerWidth"))
        tab("pareto");snap(page,"pareto-mobile")
        check("offline only local file/blob/data requests",all(url.startswith(("file:","blob:","data:")) for url in requests))
        check("no uncaught page errors",not errors)
        c.close()
        # Online same-origin negative control; no offline/CORS confound.
        hits=[]
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path=="/":
                    self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.end_headers();self.wfile.write((DIST/"ZeroLeak-Studio.html").read_bytes())
                else:
                    hits.append(self.path);self.send_response(200);self.end_headers();self.wfile.write(b"sentinel")
            def log_message(self,*_):pass
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            context=b.new_context(service_workers="block");page=context.new_page();base=f"http://127.0.0.1:{server.server_port}";page.goto(base+"/")
            result=page.evaluate("""async (url)=>{
              let main=await fetch(url+'/window-probe').then(()=>false,()=>true);
              const src=`self.onmessage=async e=>{const fetchBlocked=await fetch(e.data+'/worker-probe').then(()=>false,()=>true);
              let xhr=false;try{const x=new XMLHttpRequest();x.open('GET',e.data+'/xhr-probe',false);x.send()}catch{xhr=true}
              let script=false;try{importScripts(e.data+'/script-probe')}catch{script=true}
              self.postMessage({fetchBlocked,xhr,script,dom:typeof document==='undefined'})}`;
              const u=URL.createObjectURL(new Blob([src],{type:'text/javascript'}));const w=new Worker(u);try{const x=new Promise((resolve,reject)=>{w.onmessage=e=>resolve(e.data);w.onerror=reject});w.postMessage(url);return {main,...await x}}finally{w.terminate();URL.revokeObjectURL(u)}
            }""",base)
            check("online CSP blocks window fetch",result["main"]);check("online CSP blocks worker fetch and XHR",result["fetchBlocked"] and result["xhr"])
            check("online CSP blocks worker script import",result["script"]);check("dedicated worker has no DOM",result["dom"])
            check("same-origin server received no probe",not [x for x in hits if "probe" in x])
            executed=page.evaluate("()=>{const s=document.createElement('script');s.textContent='window.__injected=1';document.body.append(s);return window.__injected===1}")
            check("unapproved inline script blocked",not executed);context.close()
        finally:server.shutdown();server.server_close()
        version=b.version;b.close()
    summary={"chromium":version,"checks":len(checks),"passed":checks,"offline_request_schemes":sorted({x.split(":")[0] for x in requests})}
    if args.report:args.report.write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps(summary,indent=2))
if __name__=="__main__":main()
