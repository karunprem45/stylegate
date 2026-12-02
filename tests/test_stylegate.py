import json
import os
import tempfile
import unittest
from pathlib import Path

from stylegate.document import parse
from stylegate.gate import check
from stylegate.judge import LLMJudge, heuristic_judge
from stylegate.rules import load_config, run_rules

CONFIG = load_config()

CLEAN = """---
title: Endpoint Security Market Forecast, 2026
type: Market Forecast
tags: Security, Devices
period: 2026-2030
---
## Summary
Spending on endpoint security grew 11.4% in 2026 [S1]. This document updates the 2025 edition of the study.

## Analysis
About 62% of surveyed IT leaders plan to raise budgets [S2]. Vendors are listed in alphabetical order.

## Methodology
This study combines vendor briefings and a survey of 1,200 IT leaders fielded in March 2026.

## Sources
[S1] Vendor filings, 2026
[S2] IT leader survey, March 2026
"""


def cats(text):
    return {i["category"] for i in run_rules(parse(text), CONFIG)}


class TestRules(unittest.TestCase):
    def test_clean_doc_has_no_rule_issues(self):
        self.assertEqual(cats(CLEAN), set())

    def test_retired_term_and_banned_word(self):
        bad = CLEAN.replace("Vendors are listed", "Big Data vendors are revolutionary and listed")
        self.assertEqual(cats(bad), {"retired_term", "banned_word"})

    def test_number_and_percent_style(self):
        bad = CLEAN.replace("Vendors are listed in alphabetical order.",
                            "The report profiles 6 vendors. Adoption hit 40 percent [S2].")
        self.assertEqual(cats(bad), {"number_style", "percent_style"})

    def test_decimals_years_and_citations_are_not_number_issues(self):
        doc = parse(CLEAN)
        self.assertFalse([i for i in run_rules(doc, CONFIG) if i["category"] == "number_style"])

    def test_taxonomy_tags(self):
        self.assertEqual(cats(CLEAN.replace("Security, Devices", "Mobility, Cloud")),
                         {"retired_tag", "invalid_tag"})

    def test_doc_rules(self):
        bad = CLEAN.replace("period: 2026-2030\n", "").split("## Sources")[0]
        self.assertEqual(cats(bad), {"missing_period", "missing_section"})


class TestJudgeAndGate(unittest.TestCase):
    def test_heuristic_flags_uncited_number_but_not_methodology(self):
        doc = parse(CLEAN.replace("Vendors are listed in alphabetical order.",
                                  "Spending will grow 14% a year through 2030."))
        flagged = [i["sentence"] for i in heuristic_judge(doc)]
        self.assertIn("Spending will grow 14% a year through 2030.", flagged)
        self.assertFalse(any("1,200" in s for s in flagged))

    def test_gate_pass_and_fail(self):
        self.assertTrue(check(CLEAN, "ok", CONFIG)["passed"])
        self.assertFalse(check(CLEAN.replace("Security, Devices", "Mobility"), "bad", CONFIG)["passed"])

    def test_llm_judge_needs_key(self):
        saved = os.environ.pop("ANTHROPIC_API_KEY", None)
        try:
            with self.assertRaises(RuntimeError):
                LLMJudge(CONFIG)
        finally:
            if saved:
                os.environ["ANTHROPIC_API_KEY"] = saved

    def test_llm_judge_parses_cached_reply_offline(self):
        """Uses a fake key and a pre-filled cache, so no network call is made."""
        os.environ["ANTHROPIC_API_KEY"] = "test"
        try:
            with tempfile.TemporaryDirectory() as d:
                cache = Path(d) / "cache.json"
                judge = LLMJudge(CONFIG, cache_path=str(cache))
                judge._call = lambda prompt: '```json\n{"unsupported": [1]}\n```'
                doc = parse(CLEAN)
                out = judge(doc)
                self.assertEqual(len(out), 1)
                self.assertEqual(out[0]["sentence"], doc.sentences()[1][1])
        finally:
            del os.environ["ANTHROPIC_API_KEY"]


class TestCorpus(unittest.TestCase):
    def test_corpus_is_reproducible_and_labels_match_rules(self):
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
        from make_corpus import build
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            a, b = build(60, 3, d1), build(60, 3, d2)
            self.assertEqual(a, b)
            for doc_id, lab in a.items():
                text = (Path(d1) / "corpus" / f"{doc_id}.md").read_text()
                self.assertEqual(cats(text), set(lab["categories"]) - {"unsupported_claim"}, doc_id)


if __name__ == "__main__":
    unittest.main()
