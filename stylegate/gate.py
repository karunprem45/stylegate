"""CLI: check one or more documents and print a report.

python -m stylegate.gate docs/doc_001.md [--judge heuristic|llm|none] [--json]
Exit code 1 if any document fails the gate.
"""
import argparse
import json
import sys
from pathlib import Path

from .document import parse
from .judge import LLMJudge, heuristic_judge
from .rules import load_config, run_rules

BLOCKING = {"retired_term", "banned_word", "invalid_tag", "retired_tag",
            "missing_section", "missing_period", "unsupported_claim"}


def check(text, doc_id, config, judge=None):
    doc = parse(text, doc_id)
    issues = run_rules(doc, config)
    if judge is not None:
        issues += judge(doc)
    passed = not any(i["category"] in BLOCKING for i in issues)
    return {"doc_id": doc_id, "passed": passed, "issues": issues}


def main(argv=None):
    ap = argparse.ArgumentParser(description="StyleGate document QA gate")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--judge", choices=["none", "heuristic", "llm"], default="heuristic")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    config = load_config()
    judge = {"none": None, "heuristic": heuristic_judge}.get(args.judge)
    if args.judge == "llm":
        judge = LLMJudge(config, scope="judgment")
    reports = [check(Path(f).read_text(), Path(f).stem, config, judge) for f in args.files]
    if args.json:
        print(json.dumps(reports, indent=2))
    else:
        for r in reports:
            print(f"{'PASS' if r['passed'] else 'FAIL'}  {r['doc_id']}  ({len(r['issues'])} issues)")
            for i in r["issues"]:
                print(f"    [{i['category']}] {i['message']}  ({i['where']})")
    return 0 if all(r["passed"] for r in reports) else 1


if __name__ == "__main__":
    sys.exit(main())
