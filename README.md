# StyleGate

A QA gate for research documents. It checks each document against a style guide,
a tag taxonomy and a set of document rules, and it tests one question:
**where does an AI step actually help, and where does it just add noise?**

Plain rules handle the checks that have a right answer (retired terms, banned words,
number style, tags, required sections). The AI step is kept for the one check that
needs judgment: spotting claims that need a source but don't have one.

## What it checks

| Check | Category | How |
|---|---|---|
| Retired terms ("Big Data" → "data and analytics") | `retired_term` | rules |
| Banned marketing words ("revolutionary") | `banned_word` | rules |
| Numbers below 10 written as digits | `number_style` | rules |
| "40 percent" instead of "40%" | `percent_style` | rules |
| Tags not in the taxonomy, or retired tags | `invalid_tag`, `retired_tag` | rules |
| Missing Summary / Methodology / Sources | `missing_section` | rules |
| Title too long, wrong number of tags | `title_length`, `tag_count` | rules |
| Forecast with no forecast period | `missing_period` | rules |
| Claim with no citation | `unsupported_claim` | heuristic or LLM |

All rules live in `config/` as JSON, so an editor can change them without touching code.

## Setup

Python 3.11+. The core uses only the standard library.

```bash
python -m unittest discover -s tests -v      # 11 tests
python scripts/make_corpus.py                # 400 synthetic docs + labels
python -m stylegate.gate data/corpus/doc_001.md
python scripts/evaluate.py                   # compares setups
```

To include the LLM setups, set your key first (calls are cached in `results/llm_cache.json`):

```bash
export ANTHROPIC_API_KEY=sk-...
python scripts/evaluate.py
```

## The test corpus

`scripts/make_corpus.py` builds 400 short research documents (forecasts, vendor
profiles, survey briefs) and plants known errors in them, so the right answers are
known exactly. It also adds sentences that look like claims but aren't, such as
"This document updates the 2025 edition of the study." Those are what trip up a
simple heuristic.

Unsupported claims come in two kinds: easy ones with a number ("will grow 14% a year")
and hard ones with no number ("Buyers have largely stopped funding new projects").

## Setups compared

- `rules_only`: rules, no claim check
- `rules_heuristic`: rules + flag any uncited sentence with a number or forecast word
- `hybrid_llm`: rules + LLM only for the claim check
- `llm_all`: the LLM does every check, no rules

Rule issues are scored per document and category. Claims are scored per sentence,
because an editor has to look at every flagged sentence. Editor time uses the
assumptions in `config/time_model.json`, which you can change.

## Results

See `RESULTS.md`. Run numbers there come from `results/eval_results.json`.

## Limits

- The corpus is synthetic and built from the same rule set, so the rules score
  perfectly on it by design. Real documents will have messier cases.
- Editor time is an estimate from editable assumptions, not a measured study.
- The LLM results depend on the model and prompt; rerun them before quoting numbers.
