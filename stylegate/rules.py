"""Deterministic checks: style guide, taxonomy and document rules.

Each check returns a list of issue dicts:
{"category": ..., "message": ..., "where": ...}
"""
import json
import re
from pathlib import Path

CONFIG = Path(__file__).resolve().parent.parent / "config"


def load_config(config_dir=CONFIG):
    config_dir = Path(config_dir)
    return {name: json.loads((config_dir / f"{name}.json").read_text())
            for name in ("style_guide", "taxonomy", "doc_rules")}


def _issue(category, message, where):
    return {"category": category, "message": message, "where": where, "source": "rules"}


# A lone digit 1-9 that is not part of a number, decimal, range, percent or citation
LONE_DIGIT = re.compile(r"(?<![\w.,\[\-–/$])([1-9])(?![\w.,%\]\-–/])")
PERCENT_WORD = re.compile(r"\d+(?:\.\d+)?\s+percent\b", re.I)


def check_style(doc, style):
    issues = []
    for name, text in doc.body_sections().items():
        for old, new in style["retired_terms"].items():
            if re.search(r"\b" + re.escape(old) + r"\b", text, re.I if old.islower() else 0):
                issues.append(_issue("retired_term", f'"{old}" is retired, use "{new}"', name))
        for word in style["banned_words"]:
            if re.search(r"\b" + re.escape(word) + r"\b", text, re.I):
                issues.append(_issue("banned_word", f'"{word}" is not allowed', name))
        for m in LONE_DIGIT.finditer(text):
            issues.append(_issue("number_style", f'spell out "{m.group(1)}" (numbers below '
                                 f'{style["spell_out_below"]})', name))
        for m in PERCENT_WORD.finditer(text):
            issues.append(_issue("percent_style", f'"{m.group(0)}" should use %', name))
    return issues


def check_taxonomy(doc, taxonomy):
    issues = []
    for tag in doc.tags:
        if tag in taxonomy["retired_tags"]:
            issues.append(_issue("retired_tag", f'tag "{tag}" is retired, use '
                                 f'"{taxonomy["retired_tags"][tag]}"', "tags"))
        elif tag not in taxonomy["allowed_tags"]:
            issues.append(_issue("invalid_tag", f'tag "{tag}" is not in the taxonomy', "tags"))
    return issues


def check_doc_rules(doc, rules):
    issues = []
    for sec in rules["required_sections"]:
        if sec not in doc.sections or not doc.sections[sec]:
            issues.append(_issue("missing_section", f'missing section "{sec}"', "structure"))
    if len(doc.title.split()) > rules["max_title_words"]:
        issues.append(_issue("title_length", f'title is over {rules["max_title_words"]} words', "title"))
    n = len(doc.tags)
    if n < rules["min_tags"] or n > rules["max_tags"]:
        issues.append(_issue("tag_count", f"{n} tags, expected {rules['min_tags']}-{rules['max_tags']}", "tags"))
    if doc.meta.get("type") in rules["forecast_types_need_period"] and not doc.meta.get("period"):
        issues.append(_issue("missing_period", "forecast has no forecast period", "front matter"))
    return issues


def run_rules(doc, config=None):
    config = config or load_config()
    return (check_style(doc, config["style_guide"])
            + check_taxonomy(doc, config["taxonomy"])
            + check_doc_rules(doc, config["doc_rules"]))
