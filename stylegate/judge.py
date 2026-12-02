"""Judgment checks: is a sentence a claim that needs a source but has none?

Two judges:
- heuristic_judge: offline baseline. Flags sentences with numbers or forecast
  words and no [S#] citation. Cheap, but it cannot tell a claim from a
  plain description.
- LLMJudge: calls the Claude API. Needs ANTHROPIC_API_KEY. Responses are
  cached in results/llm_cache.json so reruns cost nothing.

LLMJudge can run in two scopes:
- "judgment": only unsupported claims (the hybrid setup)
- "all": also asked to find every style, taxonomy and structure issue,
  to test whether the LLM can replace the rules
"""
import hashlib
import json
import os
import re
import urllib.request
from pathlib import Path

CITATION = re.compile(r"\[S\d+\]")
CLAIM_SIGNAL = re.compile(r"\d|%|\bwill\b|\blargest\b|\bleading\b|\bfastest\b|\bmost\b", re.I)

CATEGORIES = ["retired_term", "banned_word", "number_style", "percent_style",
              "invalid_tag", "retired_tag", "missing_section", "title_length",
              "tag_count", "missing_period", "unsupported_claim"]


def heuristic_judge(doc):
    issues = []
    for section, sent in doc.sentences():
        if section == "Methodology":
            continue
        if CLAIM_SIGNAL.search(sent) and not CITATION.search(sent):
            issues.append({"category": "unsupported_claim", "message": sent[:120],
                           "sentence": sent, "where": section, "source": "heuristic"})
    return issues


JUDGMENT_PROMPT = """You review research documents for an analyst firm.
Below are numbered sentences from one document. Citations look like [S1].

A sentence is an UNSUPPORTED CLAIM if it states a market fact, statistic,
forecast, ranking or broad generalization about the market or buyers, and it
has no citation. Do NOT flag:
- sentences that describe this report itself (its scope, period, structure)
- methodology statements about how this study was done
- sentences that already have a citation

Sentences:
{sentences}

Reply with JSON only, no other text: {{"unsupported": [list of sentence numbers]}}"""

ALL_PROMPT = """You review research documents for an analyst firm against this style guide,
taxonomy and set of document rules.

STYLE GUIDE: {style}
TAXONOMY: {taxonomy}
DOCUMENT RULES: {rules}
Also flag any sentence that states a market fact, statistic, forecast or broad
generalization without a [S#] citation (category "unsupported_claim").

Allowed categories: {categories}

DOCUMENT:
{document}

Reply with JSON only, no other text:
{{"issues": [{{"category": "...", "message": "..."}}]}}"""


class LLMJudge:
    def __init__(self, config, scope="judgment", model=None,
                 cache_path="results/llm_cache.json"):
        self.key = os.environ.get("ANTHROPIC_API_KEY")
        if not self.key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set")
        self.config, self.scope = config, scope
        self.model = model or os.environ.get("STYLEGATE_MODEL", "claude-sonnet-4-6")
        self.cache_path = Path(cache_path)
        self.cache = json.loads(self.cache_path.read_text()) if self.cache_path.exists() else {}

    def _call(self, prompt):
        h = hashlib.sha256((self.model + prompt).encode()).hexdigest()
        if h in self.cache:
            return self.cache[h]
        body = json.dumps({"model": self.model, "max_tokens": 1000,
                           "messages": [{"role": "user", "content": prompt}]}).encode()
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages", data=body,
            headers={"x-api-key": self.key, "anthropic-version": "2023-06-01",
                     "content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.loads(r.read())
        text = "".join(b.get("text", "") for b in data["content"] if b["type"] == "text")
        self.cache[h] = text
        self.cache_path.parent.mkdir(exist_ok=True)
        self.cache_path.write_text(json.dumps(self.cache))
        return text

    @staticmethod
    def _parse(text):
        text = re.sub(r"```(?:json)?", "", text).strip()
        try:
            return json.loads(text[text.find("{"): text.rfind("}") + 1])
        except (ValueError, json.JSONDecodeError):
            return {}

    def __call__(self, doc, raw_text=None):
        if self.scope == "judgment":
            sents = [s for sec, s in doc.sentences()]
            numbered = "\n".join(f"{i}. {s}" for i, s in enumerate(sents))
            out = self._parse(self._call(JUDGMENT_PROMPT.format(sentences=numbered)))
            return [{"category": "unsupported_claim", "message": sents[i][:120],
                     "sentence": sents[i], "where": "body", "source": "llm"}
                    for i in out.get("unsupported", []) if isinstance(i, int) and i < len(sents)]
        prompt = ALL_PROMPT.format(style=json.dumps(self.config["style_guide"]),
                                   taxonomy=json.dumps(self.config["taxonomy"]),
                                   rules=json.dumps(self.config["doc_rules"]),
                                   categories=", ".join(CATEGORIES), document=raw_text)
        out = self._parse(self._call(prompt))
        return [{"category": i.get("category"), "message": i.get("message", ""),
                 "where": "", "source": "llm"}
                for i in out.get("issues", []) if i.get("category") in CATEGORIES]
