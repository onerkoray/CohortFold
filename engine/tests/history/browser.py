"""Exercise the actual offline history pane and browser worker."""
import argparse
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--report",type=Path);ap.add_argument("--screen",type=Path)
    args=ap.parse_args()
    checks=[]
    def check(label,v):
        assert v,label
        checks.append(label);print("PASS",label,flush=True)
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=os.environ.get("CHROMIUM"),args=["--no-sandbox"])
        ctx=b.new_context(offline=True,accept_downloads=True,viewport={"width":1440,"height":1100},service_workers="block")
        page=ctx.new_page();errors=[];requests=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("request",lambda r:requests.append(r.url.split(":")[0]))
        page.goto(Path("dist/studio/ZeroLeak-Studio.html").resolve().as_uri())
        def el(id):return page.locator("#h-"+id)
        def txt(id):return el(id).text_content()
        def wait():expect(el("export")).to_be_enabled(timeout=33000)
        def download():
            with page.expect_download() as event:el("export").click()
            return json.loads(event.value.path().read_text())
        def upload(raw):el("file").set_input_files(dict(name="local.json",mimeType="application/json",buffer=raw))
        page.locator('[data-tab="history"]').click()
        wait()
        reference=json.loads(Path("examples/history-report.json").read_text())
        check("native synthetic exact match",download()["metrics"]==reference["metrics"])
        check("final risk displayed","27.78%" in txt("metrics") and "18.52 pp" in txt("metrics"))
        check("composition count", "41" in txt("detail"))
        check("counterfactual split", "-2.86 pp" in txt("loss") and "+0.20 pp" in txt("loss"))
        check("interval candidates shown","7464" in txt("links") and "116" in txt("links") and "6 units" in txt("caption"))
        check("all pairs",el("pair").locator("option").count()==6)
        check("complete chart",el("graph").locator("circle").count()==12)
        if args.screen:page.screenshot(path=str(args.screen),full_page=True)
        el("select").locator("button").first.click()
        check("selection recomputes summary","R1" in txt("detail-title") and "0.00 pp" in txt("metrics"))
        el("pair").select_option("2")
        check("non-adjacent comparison","108 shared" in txt("overlap"))
        el("repeat").click();wait()
        check("repeated labels","0.00 pp" in txt("metrics") and "100.00%" in txt("links"))
        el("disjoint").click();wait()
        check("empty cohort stays unknown","No person" in txt("detail") and "—" in txt("metrics"))
        el("widths").fill("3, 6, 9")
        check("edits invalidate export",el("export").is_disabled() and not txt("metrics"))
        el("shift").fill("6");el("run").click();wait()
        check("custom history",el("select").locator("button").count()==3)
        el("widths").fill("0,2");el("run").click()
        expect(el("source")).to_contain_text("Rejected")
        check("out of range refused",el("export").is_disabled())
        upload(json.dumps(reference).encode());wait()
        check("native inspection boundary","Arithmetic checked only" in txt("source") and "2026-04-01" in txt("table"))
        check("inspection export marked",download()["status"]=="history_inspected_only")
        for label,raw in [("duplicate",b'{"a":1,"a":2}'),("extra field",json.dumps({**reference,"raw":"HISTORY-CANARY"}).encode()),
                          ("oversize",b" "*2097153),("malformed",b"bad")]:
            upload(raw);expect(el("source")).to_contain_text("Rejected")
            check(label+" rejected",el("export").is_disabled() and "HISTORY-CANARY" not in page.content())
        el("reset").click();wait()
        page.set_viewport_size({"width":390,"height":850})
        check("mobile viewport",page.evaluate("document.documentElement.scrollWidth<=innerWidth"))
        page.locator("#theme").click()
        check("light theme",page.evaluate("document.documentElement.dataset.theme==='light'"))
        el("clear").click()
        check("clear removes metrics",el("export").is_disabled() and not txt("table"))
        page.evaluate("hPreset({...hDefault,size:5000,widths:Array(12).fill(5)});hClear()")
        page.wait_for_timeout(300)
        check("cancel drops stale results",not txt("metrics") and el("export").is_disabled())
        check("offline",set(requests)<={"blob","file","data"})
        check("no page errors",not errors)
        result=dict(chromium=b.version,checks=len(checks),passed=checks,schemes=sorted(set(requests)))
        if args.report:args.report.write_text(json.dumps(result,indent=2)+"\n")
        b.close()
if __name__=="__main__":main()
