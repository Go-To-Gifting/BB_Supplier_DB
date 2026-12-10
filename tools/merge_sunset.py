"""Replace Sunset Distributing rows in data.json with the Nov-Dec 2026 price book.
Brands from the old Sunset sheet that are NOT in the new book are kept, flagged as older pricing.

usage: python3 -I merge_sunset.py DATA_JSON NEW_SUNSET_JSON
"""
import json, sys

data_path, new_path = sys.argv[1], sys.argv[2]
data = json.load(open(data_path, encoding="utf-8"))
new = json.load(open(new_path, encoding="utf-8"))

norm = lambda b: "".join(c for c in b.lower() if c.isalnum())
new_brands = {norm(r["brand"]) for r in new}


def in_new_book(brand):
    n = norm(brand)
    return any(n[:8] in x or x[:8] in n for x in new_brands)


others = [r for r in data if r["supplier"] != "Sunset Distributing"]
old_sunset = [r for r in data if r["supplier"] == "Sunset Distributing"]
kept = []
for r in old_sunset:
    if not in_new_book(r["brand"]):
        r = dict(r)
        flag = "Older Sunset price list — not in Nov–Dec 2026 book, confirm with rep"
        r["desc"] = flag if not r.get("desc") else r["desc"] + " · " + flag
        r.setdefault("type", "")
        kept.append(r)

out = others + new + kept
with open(data_path, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
print(f"others {len(others)}  old sunset {len(old_sunset)} -> new {len(new)} + kept-old {len(kept)}  total {len(out)}")
print("kept-old brands:", len({r['brand'] for r in kept}))
