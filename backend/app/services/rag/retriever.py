"""RBI KFS & Gold Collateral RAG retriever (ChromaDB with deterministic local fallback)."""

import json
import math
import re
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings
from app.schemas.audit import RbiCitation, RedFlag


_FLAG_TOPIC_MAP: dict[str, str] = {
    "KFS_MISSING": "kfs_unlisted_fee",
    "KFS_UNLISTED_FEES": "kfs_unlisted_fee",
    "KFS_PRECHECKED_ADDONS": "cooling_off_consent",
    "KFS_NO_COOLING_OFF": "cooling_off_consent",
    "RBI_PENAL_CAPITALIZATION": "penal_charges",
    "TRUE_APR_DISCREPANCY": "apr_gap",
    "HIGH_COST_CREDIT": "apr_gap",
    "STEEP_FORECLOSURE_PENALTY": "kfs_unlisted_fee",
    "GOLD_VALUATION_MISSING": "gold_weight_valuation",
    "GOLD_LTV_BREACH": "gold_ltv_cap",
    "GOLD_MARGIN_CALL_RISK": "gold_ltv_cap",
    "GOLD_WEIGHT_DEDUCTION_UNCLEAR": "gold_weight_valuation",
    "GOLD_SHORT_AUCTION_NOTICE": "gold_auction_surplus",
    "GOLD_RESERVE_PRICE_VIOLATION": "gold_auction_surplus",
    "GOLD_OFF_VENUE_AUCTION": "gold_auction_surplus",
    "GOLD_SURPLUS_REFUND_DELAY": "gold_auction_surplus",
    "GOLD_BULLET_COMPOUNDING_TRAP": "gold_bullet_compounding",
    "GOLD_RESTRICTED_COLLATERAL": "gold_restricted_collateral",
}


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


class RbiRagRetriever:
    """Retrieves relevant RBI circular citations to ground compliance warnings."""

    def __init__(self, corpus_path: Path | None = None) -> None:
        settings = get_settings()
        self.corpus_path = corpus_path or Path(settings.rbi_corpus_dir) / "rbi_rules_corpus.json"
        self.docs: list[dict] = self._load_corpus()
        self._chroma_collection = self._try_init_chroma(settings)

    def _load_corpus(self) -> list[dict]:
        if not self.corpus_path.exists():
            return []
        return json.loads(self.corpus_path.read_text(encoding="utf-8"))

    def _try_init_chroma(self, settings):
        if settings.vector_store != "chroma" or not self.docs:
            return None
        try:
            import chromadb

            client = chromadb.PersistentClient(path=settings.chroma_persist_dir)
            collection = client.get_or_create_collection("rbi_regulatory_rules")
            if collection.count() == 0:
                collection.add(
                    ids=[f"rbi_{i}" for i in range(len(self.docs))],
                    documents=[
                        f"{d['title']} - {d['section']}: {d['excerpt']}" for d in self.docs
                    ],
                    metadatas=[
                        {
                            "circular_id": d["circular_id"],
                            "title": d["title"],
                            "section": d["section"],
                            "topic": d.get("topic", ""),
                        }
                        for d in self.docs
                    ],
                )
            return collection
        except Exception:
            return None

    def retrieve(self, query: str, topic_hint: str | None = None, top_k: int = 2) -> list[RbiCitation]:
        if not self.docs:
            return []

        if topic_hint:
            exact = [d for d in self.docs if d.get("topic") == topic_hint]
            if exact:
                return [
                    RbiCitation(
                        circular_id=d["circular_id"],
                        title=d["title"],
                        section=d["section"],
                        excerpt=d["excerpt"],
                    )
                    for d in exact[:top_k]
                ]

        if self._chroma_collection is not None:
            try:
                res = self._chroma_collection.query(query_texts=[query], n_results=top_k)
                docs = res.get("documents", [[]])[0]
                metas = res.get("metadatas", [[]])[0]
                citations = []
                for doc_text, meta in zip(docs, metas):
                    citations.append(
                        RbiCitation(
                            circular_id=meta.get("circular_id", "RBI"),
                            title=meta.get("title", "RBI Circular"),
                            section=meta.get("section", "General"),
                            excerpt=doc_text,
                        )
                    )
                if citations:
                    return citations
            except Exception:
                pass

        # Deterministic cosine-like token overlap fallback
        q_tokens = set(_tokenize(query))
        scored: list[tuple[float, dict]] = []
        for doc in self.docs:
            haystack = " ".join(
                [doc.get("title", ""), doc.get("section", ""), doc.get("excerpt", "")]
                + doc.get("tags", [])
            )
            d_tokens = set(_tokenize(haystack))
            if not d_tokens:
                continue
            overlap = len(q_tokens & d_tokens)
            score = overlap / math.sqrt(len(d_tokens))
            scored.append((score, doc))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            RbiCitation(
                circular_id=doc["circular_id"],
                title=doc["title"],
                section=doc["section"],
                excerpt=doc["excerpt"],
            )
            for score, doc in scored[:top_k]
            if score > 0
        ]

    def ground_red_flags(self, flags: list[RedFlag]) -> list[RedFlag]:
        for flag in flags:
            topic = _FLAG_TOPIC_MAP.get(flag.code)
            flag.citations = self.retrieve(
                query=f"{flag.title} {flag.explanation}",
                topic_hint=topic,
                top_k=1,
            )
        return flags


@lru_cache(maxsize=1)
def get_rbi_retriever() -> RbiRagRetriever:
    return RbiRagRetriever()
