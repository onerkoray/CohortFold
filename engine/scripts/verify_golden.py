"""Independent stdlib-only oracle for the synthetic contract/policy golden vector."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"

def read(name):
    def reject_duplicates(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate key")
            result[key] = value
        return result
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"), object_pairs_hook=reject_duplicates)

def fixed(obj, keys):
    assert set(obj) == set(keys), "unexpected object keys"
    return {key: obj[key] for key in keys}

def contract_shape(c):
    result = fixed(c, ["schema_version", "dataset_id", "tables", "relations"])
    result["tables"] = {
        k: {
            "columns": {
                n: fixed(v, ["data_type", "nullable", "sensitivity"])
                for n, v in sorted(t["columns"].items())
            },
            "primary_key": t["primary_key"],
        }
        for k, t in sorted(c["tables"].items())
    }
    result["relations"] = {
        k: fixed(v, ["from_table", "from_columns", "to_table", "to_columns"])
        for k, v in sorted(c["relations"].items())
    }
    return result

def policy_shape(p):
    result = fixed(p, ["schema_version", "policy_id", "release_id", "contract_digest", "rules"])
    result["rules"] = {
        k: fixed(v, ["kind"] + (["namespace"] if v["kind"] == "pseudonymize"
                               else ["width"] if v["kind"] == "bucket" else []))
        for k, v in sorted(p["rules"].items())
    }
    return result

def digest(domain, value):
    compact = json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()
    return "sha256:" + hashlib.sha256(domain.encode() + b"\x00" + compact).hexdigest()

def components(contract, policy):
    # Deliberately distinct union-find implementation rather than Rust DFS.
    parent = {}
    def root(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            x = parent[x]
        return x
    for t, item in contract["tables"].items():
        for col in item["primary_key"]:
            root(f"{t}.{col}")
    for fk in contract["relations"].values():
        for a, b in zip(fk["from_columns"], fk["to_columns"]):
            origin = root(f"{fk['from_table']}.{a}")
            dest = root(f"{fk['to_table']}.{b}")
            if origin != dest:
                parent[origin] = dest
    groups = {}
    for f in sorted(parent):
        groups.setdefault(root(f), []).append(f)
    return [{"fields": fs, "action": policy["rules"][fs[0]]}
            for fs in sorted(groups.values())]

def main():
    c, p = read("contract.json"), read("policy.json")
    expected = read("expected-plan.json")
    version = "0.3.0-preview.1"
    assert expected["engine_version"] == version
    assert expected["status"] == "planned_not_executed"
    assert p["contract_digest"] == digest("zeroleak-contract-v1", contract_shape(c))
    assert expected["contract_digest"] == p["contract_digest"]
    assert expected["policy_digest"] == digest("zeroleak-policy-v1", policy_shape(p))
    assert expected["key_components"] == components(c, p)
    assert expected["rules"] == p["rules"]
    assert set(expected["rules"]) == {f"{t}.{col}" for t, v in c["tables"].items() for col in v["columns"]}
    exe = ROOT / "target" / "debug" / ("zeroleak.exe" if sys.platform == "win32" else "zeroleak")
    if len(sys.argv) > 1:
        exe = Path(sys.argv[1]).resolve()
    result = subprocess.run([str(exe), "plan", str(EXAMPLES / "contract.json"), str(EXAMPLES / "policy.json")],
                            check=True, capture_output=True, timeout=30)
    assert not result.stderr
    assert json.loads(result.stdout) == expected, "CLI differs from committed golden plan"
    print("PASS: independent SHA-256 vectors, relation components, full rule coverage, CLI golden parity")
if __name__ == "__main__":
    main()
