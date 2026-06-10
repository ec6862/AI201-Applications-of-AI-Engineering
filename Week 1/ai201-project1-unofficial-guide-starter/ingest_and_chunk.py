"""
Milestone 3 — Document Ingestion + Chunking
============================================

Implements stages 1 and 2 of the pipeline in planning.md:

    1. Document Ingestion  (Python json / os libs)
    2. Chunking            (review-boundary, 350-char cap, 0 overlap)

Reads one JSON file per professor from documents/, cleans each review,
turns each review into a chunk (splitting only if a review exceeds the
350-char RateMyProfessors limit), attaches metadata, and writes the
result to chunks.json — ready for Milestone 4 (embedding + ChromaDB).

Chunking spec (from planning.md > Chunking Strategy):
    - Chunk on REVIEW boundary: one review -> one chunk.
    - MAX_CHARS = 350 acts as a validation cap (RMP's per-review limit).
      A review longer than that is split into <=350-char pieces.
    - OVERLAP = 0, so two distinct reviews never bleed together.
    - Each chunk carries metadata (per planning.md > Chunking Strategy):
      professor name, course tag, score, difficulty, date.

Expected input schema (one .json per professor in documents/):
    {
      "professor": "Mike Lewis",
      "source": "RateMyProfessors",
      "url": "https://www.ratemyprofessors.com/professor/166445",
      "reviews": [
        {
          "text": "Best professor in the CS department ...",
          "score": 5.0,         # RMP "quality" rating, 1-5
          "difficulty": 3.0,    # RMP "difficulty" rating, 1-5
          "date": "2023-12-10",
          "course": "CS310"
        }
      ]
    }

Only "professor" and "reviews[].text" are required; everything else is
optional and defaults gracefully.

Usage:
    python ingest_and_chunk.py
"""

from __future__ import annotations

import html
import json
import re
import unicodedata
from pathlib import Path

# --- Configuration (mirrors planning.md) -----------------------------------

DOCUMENTS_DIR = Path(__file__).parent / "documents"
OUTPUT_PATH = Path(__file__).parent / "chunks.json"

MAX_CHARS = 350   # RateMyProfessors per-review limit -> validation cap
OVERLAP = 0       # distinct reviews must never bleed together


# --- Stage 1: Ingestion -----------------------------------------------------

def load_documents(documents_dir: Path) -> list[dict]:
    """Load every professor JSON file in `documents_dir`.

    Returns a flat list of raw review records, each enriched with its
    parent professor's metadata. Files that are malformed or missing
    required fields are skipped with a warning rather than crashing the
    whole run.
    """
    records: list[dict] = []

    json_files = sorted(documents_dir.glob("*.json"))
    if not json_files:
        print(f"[warn] No .json files found in {documents_dir}")
        return records

    for path in json_files:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            print(f"[skip] Could not read {path.name}: {exc}")
            continue

        professor = data.get("professor")
        reviews = data.get("reviews")
        if not professor or not isinstance(reviews, list):
            print(f"[skip] {path.name}: missing 'professor' or 'reviews' list")
            continue

        source = data.get("source", "RateMyProfessors")
        url = data.get("url", "")

        for review in reviews:
            text = (review or {}).get("text", "")
            if not text:
                continue  # drop empty reviews
            records.append(
                {
                    "professor": professor,
                    "source": source,
                    "url": url,
                    "text": text,
                    "score": review.get("score"),
                    "difficulty": review.get("difficulty"),
                    "date": review.get("date"),
                    "course": review.get("course"),
                    "source_file": path.name,
                }
            )

    print(f"[ok] Loaded {len(records)} raw reviews from {len(json_files)} file(s)")
    return records


# --- Cleaning ---------------------------------------------------------------

def clean_text(text: str) -> str:
    """Lightweight normalization for short, scraped review text.

    - Unescape HTML entities (&amp; -> &) and normalize unicode (NFKC,
      which folds smart quotes / non-breaking spaces into ASCII-ish forms).
    - Strip any stray HTML tags.
    - Collapse runs of whitespace/newlines into single spaces and trim.
    """
    text = html.unescape(text)
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"<[^>]+>", " ", text)        # drop HTML tags
    text = re.sub(r"\s+", " ", text)            # collapse whitespace
    return text.strip()


# --- Stage 2: Chunking ------------------------------------------------------

def chunk_text(text: str, max_chars: int = MAX_CHARS, overlap: int = OVERLAP) -> list[str]:
    """Split one review into chunks no longer than `max_chars`.

    Per the spec, the normal case is one chunk per review (review
    boundary). The 350-char cap is a *validation* check: only a review
    that exceeds it gets split, and it's split on word boundaries so we
    never cut a word in half. `overlap` carries characters from the end
    of one piece to the start of the next (0 by default).
    """
    if len(text) <= max_chars:
        return [text]

    chunks: list[str] = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + max_chars, n)
        if end < n:
            # back up to the last space so we break on a word boundary
            space = text.rfind(" ", start, end)
            if space > start:
                end = space
        chunks.append(text[start:end].strip())
        if end >= n:
            break
        start = max(end - overlap, start + 1)  # advance; honor overlap
    return [c for c in chunks if c]


def build_chunks(records: list[dict]) -> list[dict]:
    """Turn cleaned review records into embedding-ready chunk objects.

    Each chunk's `text` is prefixed with the professor name (and course
    when present) so semantic retrieval can match queries that name a
    professor. Metadata is kept flat and ChromaDB-friendly (only str /
    int / float / bool values) and carries the fields named in
    planning.md: professor, course, score, difficulty, date.
    """
    chunks: list[dict] = []

    for rec in records:
        cleaned = clean_text(rec["text"])
        if not cleaned:
            continue

        professor = rec["professor"]
        course = rec.get("course")

        for piece in chunk_text(cleaned):
            # Compose the text that actually gets embedded. Professor name
            # is included so a query like "best prof for CS310" can match.
            header = professor if not course else f"{professor} ({course})"
            chunk_doc = f"{header}: {piece}"

            metadata = {
                "professor": professor,
                "source": rec.get("source", ""),
                "url": rec.get("url", ""),
                "source_file": rec.get("source_file", ""),
            }
            # Only attach optional fields when present (and Chroma-safe).
            if course:
                metadata["course"] = course
            if rec.get("score") is not None:
                metadata["score"] = rec["score"]
            if rec.get("difficulty") is not None:
                metadata["difficulty"] = rec["difficulty"]
            if rec.get("date"):
                metadata["date"] = rec["date"]

            chunks.append(
                {
                    "id": f"{rec['source_file'].removesuffix('.json')}-{len(chunks)}",
                    "text": chunk_doc,
                    "metadata": metadata,
                }
            )

    return chunks


# --- Entry point ------------------------------------------------------------

def main() -> None:
    records = load_documents(DOCUMENTS_DIR)
    chunks = build_chunks(records)

    OUTPUT_PATH.write_text(
        json.dumps(chunks, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Validation summary + invariant check against the 350-char cap.
    if chunks:
        lengths = [len(c["text"]) for c in chunks]
        professors = {c["metadata"]["professor"] for c in chunks}
        over_cap = sum(1 for rec in records if len(clean_text(rec["text"])) > MAX_CHARS)
        print(f"[ok] Wrote {len(chunks)} chunks -> {OUTPUT_PATH.name}")
        print(f"     professors: {len(professors)} | "
              f"chunk text length: min {min(lengths)}, "
              f"max {max(lengths)}, avg {sum(lengths) // len(lengths)}")
        print(f"     reviews that exceeded {MAX_CHARS} chars and were split: {over_cap}")
    else:
        print("[warn] No chunks produced. Add professor .json files to documents/")


if __name__ == "__main__":
    main()
