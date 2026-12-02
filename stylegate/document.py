"""Parse a research document: front matter plus '## ' sections."""
import re
from dataclasses import dataclass, field

SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z\[])")


@dataclass
class Document:
    doc_id: str
    meta: dict
    sections: dict = field(default_factory=dict)  # name -> text

    @property
    def title(self):
        return self.meta.get("title", "")

    @property
    def tags(self):
        raw = self.meta.get("tags", "")
        return [t.strip() for t in raw.split(",") if t.strip()]

    def body_sections(self):
        """Sections that hold prose (Sources is a list, not prose)."""
        return {k: v for k, v in self.sections.items() if k != "Sources"}

    def sentences(self):
        out = []
        for name, text in self.body_sections().items():
            for s in SENT_SPLIT.split(" ".join(text.split())):
                if s.strip():
                    out.append((name, s.strip()))
        return out


def parse(text, doc_id="doc"):
    meta, body = {}, text
    if text.startswith("---"):
        _, fm, body = text.split("---", 2)
        for line in fm.strip().splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
    sections, current = {}, None
    for line in body.splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = ""
        elif current is not None:
            sections[current] += line + "\n"
    return Document(doc_id=doc_id, meta=meta, sections={k: v.strip() for k, v in sections.items()})
