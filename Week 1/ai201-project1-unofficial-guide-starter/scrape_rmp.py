"""
RateMyProfessors review fetcher (GraphQL).

The public RMP site renders only the first few reviews server-side; the
rest load via its GraphQL API behind the "Load More" button. This script
hits that endpoint directly so we can pull deeper review history for a
professor, then writes a documents/<slug>.json file in the schema that
ingest_and_chunk.py expects.

Usage:
    python scrape_rmp.py 166445 --professor "Mike Lewis" --count 15
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import urllib.request

GRAPHQL_URL = "https://www.ratemyprofessors.com/graphql"
# Public token RMP ships in its own front-end bundle (base64 "test:test").
AUTH_HEADER = "Basic dGVzdDp0ZXN0"

RATINGS_QUERY = """
query RatingsListQuery($id: ID!, $count: Int!, $after: String) {
  node(id: $id) {
    ... on Teacher {
      firstName
      lastName
      department
      avgRating
      numRatings
      ratings(first: $count, after: $after) {
        edges {
          node {
            comment
            class
            date
            clarityRating
            difficultyRating
          }
        }
        pageInfo { hasNextPage endCursor }
      }
    }
  }
}
"""


def teacher_node_id(legacy_id: str) -> str:
    """RMP's GraphQL node id is base64('Teacher-<legacyId>')."""
    return base64.b64encode(f"Teacher-{legacy_id}".encode()).decode()


def fetch_ratings(legacy_id: str, count: int) -> dict:
    payload = json.dumps(
        {
            "query": RATINGS_QUERY,
            "variables": {"id": teacher_node_id(legacy_id), "count": count, "after": ""},
        }
    ).encode()

    req = urllib.request.Request(
        GRAPHQL_URL,
        data=payload,
        headers={
            "Authorization": AUTH_HEADER,
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0",
            "Accept": "*/*",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def normalize_date(raw: str) -> str:
    """RMP dates look like '2026-05-23 14:02:11 +0000 UTC' -> '2026-05-23'."""
    m = re.match(r"(\d{4}-\d{2}-\d{2})", raw or "")
    return m.group(1) if m else (raw or "")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("legacy_id", help="RMP professor id, e.g. 166445")
    ap.add_argument("--professor", required=True, help="Display name")
    ap.add_argument("--count", type=int, default=15, help="How many reviews to fetch")
    ap.add_argument("--out", help="Output path (default: documents/<slug>.json)")
    args = ap.parse_args()

    data = fetch_ratings(args.legacy_id, args.count)
    node = (data.get("data") or {}).get("node") or {}
    if not node:
        print("[error] No teacher node returned. Raw response:")
        print(json.dumps(data, indent=2)[:1500])
        return

    edges = (node.get("ratings") or {}).get("edges") or []
    reviews = []
    for e in edges:
        n = e.get("node") or {}
        comment = (n.get("comment") or "").strip()
        if not comment:
            continue
        reviews.append(
            {
                "text": comment,
                "score": n.get("clarityRating"),
                "difficulty": n.get("difficultyRating"),
                "date": normalize_date(n.get("date")),
                "course": n.get("class"),
            }
        )

    doc = {
        "professor": args.professor,
        "source": "RateMyProfessors",
        "url": f"https://www.ratemyprofessors.com/professor/{args.legacy_id}",
        "department": node.get("department"),
        "overall_rating": node.get("avgRating"),
        "num_ratings": node.get("numRatings"),
        "reviews": reviews,
    }

    slug = args.professor.lower().replace(" ", "_")
    out = args.out or f"documents/{slug}.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2, ensure_ascii=False)
    print(f"[ok] Fetched {len(reviews)} reviews -> {out}")
    print(f"     {args.professor}: avg {node.get('avgRating')} / "
          f"{node.get('numRatings')} ratings, dept {node.get('department')}")


if __name__ == "__main__":
    main()
