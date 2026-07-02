"""Quick sanity check on data/catalog.json before you trust it.
Run: python validate_catalog.py ../data/catalog.json
"""
import json
import sys
from collections import Counter

path = sys.argv[1] if len(sys.argv) > 1 else "../data/catalog.json"
catalog = json.loads(open(path, encoding="utf-8").read())

print(f"Total entries: {len(catalog)}")

no_desc = sum(1 for c in catalog if not c.get("description"))
no_type = sum(1 for c in catalog if not c.get("test_types"))
no_url = sum(1 for c in catalog if not c.get("url"))
dupes = len(catalog) - len({c["url"] for c in catalog})

print(f"Missing description: {no_desc}")
print(f"Missing test_types:  {no_type}")
print(f"Missing url:         {no_url}")
print(f"Duplicate urls:      {dupes}")

type_counts = Counter(t for c in catalog for t in c.get("test_types", []))
print("\nTest type distribution:")
for t, n in type_counts.most_common():
    print(f"  {t}: {n}")

print("\nSample entries:")
for c in catalog[:3]:
    print(json.dumps(c, indent=2))

if no_desc > len(catalog) * 0.3:
    print("\n⚠️  Over 30% missing descriptions — check parse_detail_page selectors against current SHL markup.")
if len(catalog) < 100:
    print("\n⚠️  Suspiciously few entries for the full Individual Test Solutions catalog — check pagination is walking all pages (increase --max-pages, verify 'new_count == 0' isn't triggering early).")
