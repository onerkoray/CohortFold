# Modified 2026-12-28 for the standalone software distribution.
"""Deterministic offline Studio and homepage build. No network calls."""
import argparse,base64,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def b64(data):return base64.b64encode(data).decode("ascii")
def digest(s):return b64(hashlib.sha256(s.encode("utf-8")).digest())
def read(name):return (ROOT/"studio"/name).read_text(encoding="utf-8")
def build(wasm_path,out):
 wasm=wasm_path.read_bytes()
 if not wasm.startswith(b"\0asm\x01\0\0\0") or len(wasm)>8*1024*1024:raise SystemExit("Invalid WASM")
 fonts='\n'.join(f'@font-face{{font-family:{family};font-weight:{weights};font-display:swap;src:url(data:font/woff2;base64,{b64((ROOT/"studio/fonts"/file).read_bytes())}) format("woff2")}}' for family,weights,file in [('Inter','100 900','inter.woff2'),('"JetBrains Mono"','100 800','jetbrains.woff2')])
 style=read("style.css").replace("{{FONTS}}",fonts)
 worker='"use strict";\nconst WASM_BASE64='+json.dumps(b64(wasm))+';\n'+(ROOT/"portable/engine.js").read_text(encoding="utf-8")+read("simulation.js")+read("history.js")+read("vault.js")+read("worker.js")
 examples={"contract":"contract.json","policy":"policy.json","spec":"analysis-spec.json","scan":"synthetic-scan.jsonl","envelope":"evidence-wire-vector/public-envelope.json","key":"evidence-wire-vector/test-public.pub"}
 demo={key:b64((ROOT/"examples"/p).read_bytes()) for key,p in examples.items()}
 script='"use strict";\nconst WORKER_BASE64='+json.dumps(b64(worker.encode()))+';\nconst DEMO='+json.dumps(demo,separators=(",",":"))+';\nconst SIM_PROTOCOL="zeroleak-studio-simulation-v1";const SCENARIOS='+json.dumps({"balanced":"Balanced retail cohort","clustered":"Clustered customer ages","sparse":"Sparse customer ages"})+';\n'+read("model.js")+read("app.js")+read("vault-ui.js")+read("history-ui.js")+"\n"+read("workspace.js")
 studio_style=style+"\n"+read("workspace.css")
 if "</script" in script.lower() or "</style" in studio_style.lower():raise SystemExit("Unsafe embed")
 base="default-src 'none'; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'; img-src 'none'; font-src data:; media-src 'none'; manifest-src 'none'; frame-src 'none';"
 csp=base+f" script-src 'sha256-{digest(script)}' 'wasm-unsafe-eval'; style-src 'sha256-{digest(studio_style)}'; worker-src blob:;"
 html=read("template.html").replace("{{HISTORY}}",read("history.html")).replace("{{CSP}}",csp).replace("{{STYLE}}",studio_style).replace("{{SCRIPT}}",script)
 out.mkdir(parents=True,exist_ok=True)
 (out/"ZeroLeak-Studio.html").write_bytes(html.encode())
 home_style=style+read("home.css")
 home_csp=base+f" script-src 'none'; style-src 'sha256-{digest(home_style)}'; worker-src 'none';"
 (out/"index.html").write_bytes(read("home.html").replace("{{CSP}}",home_csp).replace("{{STYLE}}",home_style).encode())
 artifacts={}
 for name in ("ZeroLeak-Studio.html","index.html"):
  data=(out/name).read_bytes();artifacts[name]={"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()};print(name,len(data),artifacts[name]["sha256"])
 def metadata(data):return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
 info={"version":(ROOT/"VERSION").read_text().strip(),"studio_profile":"zeroleak-studio-simulation-v1","portable_engine":"0.6.0-preview.1","wasm":metadata(wasm),"artifacts":artifacts,"fonts":{p.name:metadata(p.read_bytes()) for p in sorted((ROOT/"studio/fonts").glob("*.woff2"))},"runtime_dependencies":"Supporting browser only; network disabled by CSP"}
 (out/"build-info.json").write_text(json.dumps(info,indent=2)+"\n",encoding="utf-8",newline="\n")
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--wasm",type=Path,default=ROOT/"dist/zeroleak_wasm.wasm");p.add_argument("--output",type=Path,default=ROOT/"dist/studio");a=p.parse_args();build(a.wasm,a.output)
