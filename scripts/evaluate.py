"""Compare setups on the labeled corpus.

Setups:
  rules_only       rules, no judgment step
  rules_heuristic  rules + offline heuristic judge
  hybrid_llm       rules + LLM only for unsupported claims   (needs ANTHROPIC_API_KEY)
  llm_all          LLM checks everything, no rules           (needs ANTHROPIC_API_KEY)

Scoring is per (document, category) pair. A flag on a category the document
does not have is a false flag. Editor time uses config/time_model.json.

python scripts/evaluate.py [--setups rules_only,rules_heuristic,hybrid_llm,llm_all]
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from stylegate.document import parse          # noqa: E402
from stylegate.judge import LLMJudge, heuristic_judge  # noqa: E402
from stylegate.rules import load_config, run_rules     # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def predict(setup, doc, raw, config, judges):
    if setup == "rules_only":
        return run_rules(doc, config)
    if setup == "rules_heuristic":
        return run_rules(doc, config) + heuristic_judge(doc)
    if setup == "hybrid_llm":
        return run_rules(doc, config) + judges["judgment"](doc)
    if setup == "llm_all":
        return judges["all"](doc, raw)
    raise ValueError(setup)


def score(preds, labels):
    """Rule categories: scored per (document, category).
    unsupported_claim: scored per sentence, because one document can hold
    several claims and the editor has to review each flagged sentence."""
    per_cat = {}

    def add(c, k, n=1):
        per_cat.setdefault(c, {"tp": 0, "fp": 0, "fn": 0})[k] += n

    for doc_id, lab in labels.items():
        truth = set(lab["categories"]) - {"unsupported_claim"}
        cats, sents = preds[doc_id]
        pred = set(cats) - {"unsupported_claim"}
        for c in pred & truth: add(c, "tp")
        for c in pred - truth: add(c, "fp")
        for c in truth - pred: add(c, "fn")
        true_s = set(lab["unsupported_sentences"])
        if "unsupported_claim" in cats and not sents:
            sents = {"<document-level flag>"}  # llm_all may flag without naming a sentence
        add("unsupported_claim", "tp", len(sents & true_s))
        add("unsupported_claim", "fp", len(sents - true_s))
        add("unsupported_claim", "fn", len(true_s - sents))
    tp = sum(d["tp"] for d in per_cat.values())
    fp = sum(d["fp"] for d in per_cat.values())
    fn = sum(d["fn"] for d in per_cat.values())
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    return {"tp": tp, "false_flags": fp, "missed": fn, "precision": round(prec, 3),
            "recall": round(rec, 3), "per_category": dict(sorted(per_cat.items()))}


def editor_hours(result, n_docs, tm):
    manual = tm["manual_minutes_per_doc"] * n_docs
    assisted = ((result["tp"] + result["false_flags"]) * tm["minutes_per_flag_reviewed"]
                + result["missed"] * tm["minutes_per_missed_issue"]
                + tm["skim_minutes_per_doc"] * n_docs)
    return round(manual / 60, 1), round(assisted / 60, 1), round((manual - assisted) / 60, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data"))
    ap.add_argument("--setups", default="rules_only,rules_heuristic,hybrid_llm,llm_all")
    ap.add_argument("--out", default=str(ROOT / "results" / "eval_results.json"))
    a = ap.parse_args()

    config = load_config()
    tm = json.loads((ROOT / "config" / "time_model.json").read_text())
    labels = json.loads((Path(a.data) / "labels.json").read_text())
    docs = {d: (Path(a.data) / "corpus" / f"{d}.md").read_text() for d in labels}

    judges, results = {}, {}
    for setup in a.setups.split(","):
        if setup in ("hybrid_llm", "llm_all"):
            try:
                scope = "judgment" if setup == "hybrid_llm" else "all"
                judges[scope] = LLMJudge(config, scope=scope,
                                         cache_path=str(ROOT / "results" / "llm_cache.json"))
            except RuntimeError as e:
                print(f"skipping {setup}: {e}")
                continue
        preds = {}
        for d, raw in docs.items():
            issues = predict(setup, parse(raw, d), raw, config, judges)
            preds[d] = ({i["category"] for i in issues},
                        {i["sentence"] for i in issues if i.get("sentence")})
        r = score(preds, labels)
        r["editor_hours_manual"], r["editor_hours_assisted"], r["editor_hours_saved"] = \
            editor_hours(r, len(docs), tm)
        results[setup] = r

    n_issues = sum(len(set(v["categories"]) - {"unsupported_claim"}) + len(v["unsupported_sentences"])
                   for v in labels.values())
    print(f"\n{len(docs)} documents, {n_issues} planted issues "
          f"(rule issues per document, claims per sentence)\n")
    print(f"{'setup':<17}{'precision':>10}{'recall':>8}{'false flags':>13}{'missed':>8}{'hours saved':>13}")
    for s, r in results.items():
        print(f"{s:<17}{r['precision']:>10.3f}{r['recall']:>8.3f}{r['false_flags']:>13}"
              f"{r['missed']:>8}{r['editor_hours_saved']:>13}")
    print("\nunsupported_claim only:")
    for s, r in results.items():
        c = r["per_category"].get("unsupported_claim", {"tp": 0, "fp": 0, "fn": 0})
        print(f"  {s:<17} caught {c['tp']}, false flags {c['fp']}, missed {c['fn']}")
    Path(a.out).parent.mkdir(exist_ok=True)
    Path(a.out).write_text(json.dumps(results, indent=2))
    print(f"\nsaved {a.out}")


if __name__ == "__main__":
    main()
