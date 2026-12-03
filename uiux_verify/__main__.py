import argparse
import json
from pathlib import Path
from . import verify, reference, validate

def main():
    parser = argparse.ArgumentParser(description="Verify trusted local static UI prototypes")
    sub = parser.add_subparsers(dest="command", required=True)
    v = sub.add_parser("verify")
    v.add_argument("brief", type=Path)
    v.add_argument("candidate", type=Path)
    v.add_argument("output", type=Path)
    v.add_argument("--browser")
    v.add_argument("--trusted-local", action="store_true", required=True)
    p = sub.add_parser("demo")
    p.add_argument("output", type=Path)
    p.add_argument("--browser")
    args = parser.parse_args()
    if args.command == "demo":
        brief = {"product":"Review queue","audience":"Operator","outcome":"Review an item",
                 "checks":[{"kind":"visible","selector":"h1"},
                           {"kind":"click_visible","selector":"#review","expect":"#done"},
                           {"kind":"keyboard_visible","selector":"#review","key":"Enter","expect":"#done"}]}
        args.output.mkdir(parents=True, exist_ok=False)
        candidate = args.output / "candidate"
        candidate.mkdir()
        reference(brief, candidate)
        (args.output / "brief.json").write_text(json.dumps(brief, indent=2))
        result = verify(brief,candidate,args.output/"evidence",args.browser)
    else:
        brief = validate(json.loads(args.brief.read_text()))
        result = verify(brief,args.candidate,args.output,args.browser)
    print(json.dumps({"passed":result["passed"],"candidate_sha256":result["candidate_sha256"],
                      "viewports":len(result["viewports"]),"browser":result["browser"]}))
    return 0 if result["passed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
