"""Check synthetic scan golden and fail-closed output without third-party Python dependencies."""
import json
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
exe = Path(sys.argv[1] if len(sys.argv) > 1 else root / "target" / "debug" / ("zeroleak.exe" if sys.platform == "win32" else "zeroleak")).resolve()
fixture = root / "examples" / "synthetic-scan.jsonl"
run = subprocess.run([str(exe), "scan", "jsonl", str(fixture)], capture_output=True, check=True)
out = json.loads(run.stdout)
assert out == json.loads((root / "examples" / "expected-scan.json").read_text())
assert (out["rows"], out["value_cells"], out["null_cells"], out["fields_scanned"]) == (2, 5, 1, 11)
assert out["candidates"]["email"]["pattern"] == 2
assert out["candidates"]["spreadsheet_formula"]["pattern"] == 1
assert not run.stderr
for canary in [b"demo@example.test", b"second@example.test", b"=SUM(1,2)", b"synthetic-scan.jsonl"]:
    assert canary not in run.stdout
bad = subprocess.run([str(exe), "scan", "jsonl", str(fixture), "--max-rows", "1"], capture_output=True)
assert bad.returncode != 0 and not bad.stdout and b"row_limit" in bad.stderr
print("PASS: scan golden, independent counts, output minimization and fail-closed row limit.")
