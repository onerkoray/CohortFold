"""Deterministic standalone HTML builder; consumes the compiled Rust WASM."""
import argparse
import base64
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def b64(data):
    return base64.b64encode(data).decode("ascii")

def digest(s):
    return b64(hashlib.sha256(s.encode("utf-8")).digest())

def build(wasm_path, output):
    wasm = wasm_path.read_bytes()
    if not wasm.startswith(b"\x00asm\x01\x00\x00\x00") or len(wasm) > 8 * 1024 * 1024:
        raise SystemExit("Invalid or oversized WASM artifact")
    read = lambda name: (ROOT / "portable" / name).read_text(encoding="utf-8")
    worker = '"use strict";\nconst WASM_BASE64='+json.dumps(b64(wasm))+';\n'+read("engine.js")+read("worker.js")
    demo = [b64((ROOT/"examples"/p).read_bytes()) for p in ("contract.json","policy.json")]
    script = '"use strict";\nconst WORKER_BASE64='+json.dumps(b64(worker.encode()))+';\nconst DEMO='+json.dumps(demo,separators=(",",":"))+";\n"+read("app.js")
    style = read("style.css")
    if "</script" in script.lower() or "</style" in style.lower():
        raise SystemExit("Invalid embedded source")
    csp = ("default-src 'none'; "
           f"script-src 'sha256-{digest(script)}' 'wasm-unsafe-eval'; "
           f"style-src 'sha256-{digest(style)}'; "
           "worker-src blob:; connect-src 'none'; object-src 'none'; "
           "base-uri 'none'; form-action 'none'; img-src 'none'; font-src 'none'; "
           "media-src 'none'; manifest-src 'none'; frame-src 'none'")
    result = read("template.html").replace("{{CSP}}",csp).replace("{{STYLE}}",style).replace("{{SCRIPT}}",script)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_bytes(result.encode("utf-8"))
    print(f"HTML {len(result.encode()):,} bytes; WASM {len(wasm):,} bytes; sha256 {hashlib.sha256(wasm).hexdigest()}")

if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--wasm",type=Path,default=ROOT/"target/wasm32-unknown-unknown/release/zeroleak_wasm.wasm")
    parser.add_argument("--output",type=Path,default=ROOT/"dist/ZeroLeak-Offline.html")
    args=parser.parse_args()
    build(args.wasm,args.output)
