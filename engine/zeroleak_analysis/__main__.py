"""Local-only analysis CLI. All outputs are private aggregate reports."""
import argparse
import json
import sys
from zeroleak_release.formats import Rejected, EXT
from .engine import run,json_value

def main():
    ap=argparse.ArgumentParser(description="ZeroLeak privacy-utility research engine")
    sub=ap.add_subparsers(dest="command",required=True)
    for cmd in ("evaluate","optimize"):
        x=sub.add_parser(cmd)
        for param in ("planner","contract","policy","key","source","spec"):
            x.add_argument("--"+param,required=True)
        x.add_argument("--input-format",choices=EXT,required=True)
        if cmd=="evaluate":
            x.add_argument("--destination",required=True)
            x.add_argument("--output-format",choices=EXT,required=True)
    a=ap.parse_args()
    try:
        print(json.dumps(run(a),default=json_value,sort_keys=True,allow_nan=False))
        return 0
    except Rejected as e:
        print(json.dumps({"error":str(e)}),file=sys.stderr)
    except Exception:
        print('{"error":"analysis_operation_failed"}',file=sys.stderr)
    return 2
if __name__=="__main__":
    raise SystemExit(main())
