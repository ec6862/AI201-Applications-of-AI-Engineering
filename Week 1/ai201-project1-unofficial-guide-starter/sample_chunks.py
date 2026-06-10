"""Print N random chunks from chunks.json to spot-check viability.

Each printed chunk shows its id, the embedded text, char length, and
metadata, plus a quick PASS/WARN flag for obvious problems (empty text,
missing professor, or text over the 350-char review cap on the raw part).

Usage:
    python sample_chunks.py            # 5 random chunks
    python sample_chunks.py 10         # 10 random chunks
    python sample_chunks.py 5 --seed 42  # reproducible sample
"""

import argparse
import json
import random
from pathlib import Path

CHUNKS_PATH = Path(__file__).parent / "chunks.json"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("n", nargs="?", type=int, default=5, help="how many chunks")
    ap.add_argument("--seed", type=int, help="seed for a reproducible sample")
    args = ap.parse_args()

    chunks = json.loads(CHUNKS_PATH.read_text(encoding="utf-8"))
    if args.seed is not None:
        random.seed(args.seed)

    sample = random.sample(chunks, min(args.n, len(chunks)))

    for i, c in enumerate(sample, 1):
        text = c["text"]
        meta = c["metadata"]
        # viability checks
        issues = []
        if not text.strip():
            issues.append("EMPTY TEXT")
        if not meta.get("professor"):
            issues.append("NO PROFESSOR")
        # the review = text minus the "Name (Course): " header
        review = text.split(": ", 1)[-1]
        if len(review) > 350:
            issues.append(f"REVIEW {len(review)} > 350")
        flag = "PASS" if not issues else "WARN: " + ", ".join(issues)

        print(f"\n[{i}] {c['id']}   ({len(text)} chars)   {flag}")
        print(f"    text: {text}")
        print(f"    meta: professor={meta.get('professor')!r} "
              f"course={meta.get('course')!r} score={meta.get('score')} "
              f"difficulty={meta.get('difficulty')} date={meta.get('date')!r}")

    print(f"\nShowed {len(sample)} of {len(chunks)} total chunks.")


if __name__ == "__main__":
    main()
