#!/usr/bin/env python3
"""Copy a search_posts_all tool result (possibly a truncated preview) to raw/.

Usage: python3 save_page.py TOOL_OUTPUT_FILE raw/out_w1_p2.json

If the preview mentions "Full text: /path/to/file.txt", that full file is used.
"""
import json, re, sys, os

def load_obj(src):
    raw = open(src, encoding="utf-8", errors="replace").read()
    m = re.search(r"Full text: (\S+?\.txt)", raw)
    if m and os.path.exists(m.group(1)):
        raw = open(m.group(1), encoding="utf-8", errors="replace").read()
    i = raw.find('{"data"')
    if i < 0:
        i = raw.find("{")
    if i < 0:
        raise SystemExit(f"no JSON object in {src}")
    obj, _ = json.JSONDecoder(strict=False).raw_decode(raw, i)
    return obj

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(1)
    src, dst = sys.argv[1], sys.argv[2]
    obj = load_obj(src)
    os.makedirs(os.path.dirname(os.path.abspath(dst)) or ".", exist_ok=True)
    json.dump(obj, open(dst, "w"), ensure_ascii=False)
    meta = obj.get("meta") or {}
    data = obj.get("data") or []
    print("n", len(data), "result_count", meta.get("result_count"),
          "next", meta.get("next_token"),
          "oldest", data[-1].get("created_at") if data else "")
