"""Quick corpus overview: per-professor review count, average, score
distribution, and date span. Run after scraping to sanity-check the data."""

import collections
import glob
import json

rows = []
for path in sorted(glob.glob("documents/*.json")):
    d = json.load(open(path, encoding="utf-8"))
    reviews = d["reviews"]
    dist = collections.Counter(
        int(r["score"]) for r in reviews if r.get("score") is not None
    )
    years = sorted({(r.get("date") or "")[:4] for r in reviews if r.get("date")})
    span = f"{years[0]}-{years[-1]}" if years else "?"
    rows.append((d["professor"], len(reviews), d.get("overall_rating"), dict(sorted(dist.items())), span))

print(f'{"Professor":22}{"n":>4}{"avg":>5}  {"dist 1..5":30}years')
print("-" * 75)
for name, n, avg, dist, span in rows:
    print(f"{name:22}{n:>4}{str(avg):>5}  {str(dist):30}{span}")
print("-" * 75)
print(f"{'TOTAL':22}{sum(r[1] for r in rows):>4}")
