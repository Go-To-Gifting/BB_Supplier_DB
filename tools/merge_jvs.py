"""Replace JVS Imports rows in data.json with a freshly parsed price book.

usage: python3 -I tools/merge_jvs.py DATA_JSON JVS_JSON
"""
import json, sys

data_path, new_path = sys.argv[1], sys.argv[2]
data = json.load(open(data_path, encoding="utf-8"))
new = json.load(open(new_path, encoding="utf-8"))
others = [r for r in data if r["supplier"] != "JVS Imports"]
out = others + new
with open(data_path, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
print(f"others {len(others)}  jvs {len(new)}  total {len(out)}")
