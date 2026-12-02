"""Build a synthetic corpus of research documents with seeded errors.

Every error is planted on purpose, so the ground truth is known exactly.
Writes data/corpus/doc_###.md and data/labels.json.

python scripts/make_corpus.py --n 400 --seed 7
"""
import argparse
import json
import random
from pathlib import Path

TOPICS = ["cloud infrastructure", "endpoint security", "data platforms", "edge networking",
          "IT services", "enterprise applications", "AI infrastructure", "PC devices"]
TAGS = ["Cloud Infrastructure", "Data and Analytics", "Artificial Intelligence", "Security",
        "Devices", "Enterprise Applications", "Networking", "IT Services"]
TYPES = ["Market Forecast", "Vendor Profile", "Survey Brief"]

SOURCED = [
    "Spending on {t} reached $48.2 billion in 2026 [S1].",
    "The market for {t} grew 11.4% in 2026 [S1].",
    "About 62% of surveyed IT leaders plan to raise {t} budgets [S2].",
    "Three vendors now hold more than half of {t} revenue [S2].",
]
DESCRIPTIVE = [  # clean, no citation needed, but contain digits or forecast words
    "This document updates the 2025 edition of the study.",
    "All figures are in US dollars at 2026 exchange rates.",
    "The next update of this report will be published in 2027.",
    "This report looks at {t} across North America and Europe.",
    "Vendors are listed in alphabetical order.",
]
UNSUPPORTED_EASY = [
    "Spending on {t} will grow 14% a year through 2030.",
    "The top vendor in {t} controls 40% of the market.",
    "{T} is the fastest growing segment in enterprise IT.",
]
UNSUPPORTED_HARD = [  # no digits or signal words, so the heuristic misses these
    "Buyers have largely stopped funding new projects in {t}.",
    "Smaller vendors are quietly losing ground to platform players.",
    "Nearly every large enterprise has already moved off legacy {t} tools.",
]
RETIRED = ["Big Data", "AI-powered", "the cloud", "e-commerce", "on-prem"]
BANNED = ["revolutionary", "game-changing", "best-in-class"]
METHOD = ("This study combines vendor briefings, public filings and a survey of 1,200 IT leaders "
          "fielded in March 2026. Estimates were checked against prior editions.")


def make_doc(i, rng, p):
    t = rng.choice(TOPICS)
    truth, claims = set(), []
    dtype = rng.choice(TYPES)
    tags = rng.sample(TAGS, rng.randint(1, 3))
    title = f"{t.title()} {dtype}, 2026"
    period = "2026-2030" if dtype == "Market Forecast" else ""

    src, desc = rng.sample(SOURCED, 2), rng.sample(DESCRIPTIVE, 2)
    summary = [src[0].format(t=t), desc[0].format(t=t)]
    analysis = [src[1].format(t=t), desc[1].format(t=t),
                f"Buyers weigh price, support and integration when choosing {t} vendors."]

    if rng.random() < p["unsupported_easy"]:
        claims.append(rng.choice(UNSUPPORTED_EASY).format(t=t, T=t.capitalize()))
    if rng.random() < p["unsupported_hard"]:
        claims.append(rng.choice(UNSUPPORTED_HARD).format(t=t))
    if claims:
        analysis += claims; truth.add("unsupported_claim")
    if rng.random() < p["retired_term"]:
        analysis.append(f"Many teams now pair {t} with {rng.choice(RETIRED)} tools."); truth.add("retired_term")
    if rng.random() < p["banned_word"]:
        summary.append(f"Vendors call their {t} offerings {rng.choice(BANNED)}."); truth.add("banned_word")
    if rng.random() < p["number_style"]:
        analysis.append(f"The report profiles {rng.randint(2, 9)} vendors in detail."); truth.add("number_style")
    if rng.random() < p["percent_style"]:
        summary.append(f"Adoption reached {rng.randint(20, 80)} percent in 2026 [S2]."); truth.add("percent_style")
    if rng.random() < p["retired_tag"]:
        tags[-1] = rng.choice(["Big Data", "Mobility", "Cognitive Systems"]); truth.add("retired_tag")
    elif rng.random() < p["invalid_tag"]:
        tags[-1] = rng.choice(["Cloud", "AI", "Cyber Security", "Analytics"]); truth.add("invalid_tag")
    if rng.random() < p["tag_count"]:
        tags = tags + [x for x in TAGS if x not in tags][: 4 - len(tags)]; truth.add("tag_count")
    if rng.random() < p["title_length"]:
        title = f"A Detailed Look at How Buyers Evaluate, Select and Renew {t.title()} Contracts in 2026"
        truth.add("title_length")
    if dtype == "Market Forecast" and rng.random() < p["missing_period"]:
        period = ""; truth.add("missing_period")

    rng.shuffle(analysis)
    sections = {"Summary": " ".join(summary), "Analysis": " ".join(analysis),
                "Methodology": METHOD,
                "Sources": "[S1] Vendor filings, 2026\n[S2] IT leader survey, March 2026"}
    if rng.random() < p["missing_section"]:
        sections.pop(rng.choice(["Methodology", "Sources"])); truth.add("missing_section")

    fm = [f"title: {title}", f"type: {dtype}", f"tags: {', '.join(tags)}"]
    if period:
        fm.append(f"period: {period}")
    text = "---\n" + "\n".join(fm) + "\n---\n" + "".join(f"## {k}\n{v}\n\n" for k, v in sections.items())
    return text, {"categories": sorted(truth), "unsupported_sentences": claims}


RATES = {"unsupported_easy": 0.15, "unsupported_hard": 0.12, "retired_term": 0.12,
         "banned_word": 0.08, "number_style": 0.10, "percent_style": 0.08, "retired_tag": 0.06,
         "invalid_tag": 0.06, "tag_count": 0.04, "title_length": 0.04, "missing_period": 0.25,
         "missing_section": 0.05}


def build(n=400, seed=7, out_dir="data"):
    rng = random.Random(seed)
    out = Path(out_dir); (out / "corpus").mkdir(parents=True, exist_ok=True)
    labels = {}
    for i in range(1, n + 1):
        text, truth = make_doc(i, rng, RATES)
        doc_id = f"doc_{i:03d}"
        (out / "corpus" / f"{doc_id}.md").write_text(text)
        labels[doc_id] = truth
    (out / "labels.json").write_text(json.dumps(labels, indent=1))
    return labels


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default="data")
    a = ap.parse_args()
    labels = build(a.n, a.seed, a.out)
    print(f"wrote {len(labels)} docs, {sum(1 for v in labels.values() if v["categories"])} with at least one issue")
