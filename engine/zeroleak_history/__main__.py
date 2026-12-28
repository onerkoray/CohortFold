"""One trusted, local history manifest. No raw records or paths in diagnostics."""
import argparse
import json
import sys
from zeroleak_release.control import read_json
from zeroleak_vault import commit
from .engine import run


def main():
    ap=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    ap.add_argument("--manifest",required=True)
    ap.add_argument("--planner",required=True)
    output=ap.add_mutually_exclusive_group(required=True)
    output.add_argument("--out")
    output.add_argument("--replay")
    args=ap.parse_args()
    try:
        report=run(args.manifest,args.planner)
        def wire(obj):
            return (json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        data=wire(report)
        if len(data)>2*1024**2:
            raise ValueError
        if args.out:
            commit(args.out,data)
        elif wire(read_json(args.replay))!=data:
            raise ValueError
        print('{"status":"history_replayed"}' if args.replay else '{"status":"history_written"}')
        return 0
    except Exception:
        print('{"status":"history_rejected"}',file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
