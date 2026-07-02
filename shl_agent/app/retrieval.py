"""
Retrieval layer.

Design choice: BM25 (rank_bm25) over a per-entry text blob, not embeddings.
Why:
  - The catalog is small (a few hundred entries) — BM25 over that is instant
    and needs no vector DB, no model download, no cold-start latency on a
    free-tier host with a 30s per-call timeout.
  - Assessment names/descriptions are keyword-dense (job titles, skill
    names, competency words like "Java", "stakeholder management",
    "numerical reasoning") — exactly the regime where lexical search is
    strong and semantic embeddings add little for the added cost/latency.
  - It's trivially explainable in an interview: you can point at the exact
    term overlap that produced a score.
Trade-off (documented in approach.md): BM25 misses pure synonym gaps
("individual contributor" vs "IC"). We partially compensate with a light
query-expansion step in agent.py (LLM rewrites the user's ask into
catalog-flavoured search terms before we hit BM25) rather than switching
the whole retrieval stack to embeddings.
"""
import json
import re
from pathlib import Path

from rank_bm25 import BM25Okapi

DATA_PATH = Path(__file__).parent.parent / "data" / "catalog.json"

_token_re = re.compile(r"[a-z0-9\+\#\.]+")


def _tokenize(text: str) -> list[str]:
    return _token_re.findall(text.lower())


class CatalogIndex:
    def __init__(self, catalog_path: Path = DATA_PATH):
        self.entries = json.loads(catalog_path.read_text(encoding="utf-8"))
        if not self.entries:
            raise ValueError(
                f"{catalog_path} is empty. Run scraper/scrape_catalog.py first."
            )
        self._corpus_tokens = [self._blob_tokens(e) for e in self.entries]
        self.bm25 = BM25Okapi(self._corpus_tokens)
        self.by_url = {e["url"]: e for e in self.entries}

    @staticmethod
    def _blob(entry: dict) -> str:
        parts = [
            entry.get("name", ""),
            entry.get("description", ""),
            " ".join(entry.get("job_levels", [])),
            " ".join(
                TEST_TYPE_NAMES.get(t, t) for t in entry.get("test_types", [])
            ),
        ]
        return " ".join(p for p in parts if p)

    def _blob_tokens(self, entry: dict) -> list[str]:
        return _tokenize(self._blob(entry))

    def search(self, query: str, k: int = 10, test_type_filter: list[str] | None = None) -> list[dict]:
        tokens = _tokenize(query)
        if not tokens:
            return []
        scores = self.bm25.get_scores(tokens)
        ranked = sorted(
            zip(self.entries, scores), key=lambda pair: pair[1], reverse=True
        )
        out = []
        for entry, score in ranked:
            if score <= 0:
                continue
            if test_type_filter and not (set(entry.get("test_types", [])) & set(test_type_filter)):
                continue
            out.append({**entry, "_score": round(float(score), 3)})
            if len(out) >= k:
                break
        return out

    def get_by_name(self, name: str) -> dict | None:
        """Fuzzy-ish exact-ish lookup used for /compare (e.g. 'OPQ' -> 'OPQ32r')."""
        name_l = name.lower().strip()
        for e in self.entries:
            if e["name"].lower() == name_l:
                return e
        for e in self.entries:
            if name_l in e["name"].lower() or e["name"].lower() in name_l:
                return e
        return None


TEST_TYPE_NAMES = {
    "A": "Ability & Aptitude",
    "B": "Biodata & Situational Judgement",
    "C": "Competencies",
    "D": "Development & 360",
    "E": "Assessment Exercises",
    "K": "Knowledge & Skills",
    "P": "Personality & Behavior",
    "S": "Simulations",
}
