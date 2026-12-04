#!/usr/bin/env python3
"""Turn saved X tool pages into a combined (総合) circle input JSON.

Usage: python3 circle_scores.py TARGET_ID "PERIOD LABEL" THEME [RINGS e.g. 8,15,26] [EXCLUDE handles comma-separated] [TITLE default 総合]
Reads (each file = one tool response's JSON object, saved as-is):
  raw/out_*.json     search_posts_all  from:{handle} (is:reply OR is:quote)
  raw/in_*.json      search_posts_all  (@{handle} OR url:"x.com/{handle}/status") -from:{handle} -is:retweet
  raw/extra_users.json (optional) list of user objects from get_users_by_id for stub users
Writes scores.json and out/combined.json (render with make_circle.py).
"""
import collections, glob, json, os, sys

TARGET = sys.argv[1]; PERIOD = sys.argv[2]; THEME = sys.argv[3] if len(sys.argv) > 3 else "dark"
RINGS = [int(x) for x in (sys.argv[4] if len(sys.argv) > 4 else "8,15,26").split(",")]
EXCL = {h.lower().lstrip("@") for h in (sys.argv[5].split(",") if len(sys.argv) > 5 and sys.argv[5] else [])}
TITLE = sys.argv[6] if len(sys.argv) > 6 and sys.argv[6] else "総合"
W = {"reply": 1.0, "quote": 1.5}          # replies/quotes; plain mentions or link shares = 0.5 each, max 2.0 per account
users, tweets = {}, {}

def add_users(lst):
    for u in lst:
        if "username" in u or u["id"] not in users:
            users[u["id"]] = u

def refs_of(p):
    return p.get("referenced_tweets") or p.get("referenced_posts") or []

def load(pat):
    posts, seen = [], set()
    for f in sorted(glob.glob(pat)):
        o = json.load(open(f))
        inc = o.get("includes") or {}
        add_users(inc.get("users") or [])
        for t in (inc.get("tweets") or inc.get("posts") or []):
            tweets[t["id"]] = t
        for p in o.get("data") or []:
            if p["id"] not in seen:
                seen.add(p["id"]); posts.append(p)
    return posts

out_posts, in_posts = load("raw/out_*.json"), load("raw/in_*.json")
if os.path.exists("raw/extra_users.json"): add_users(json.load(open("raw/extra_users.json")))
O = collections.defaultdict(collections.Counter)
for p in out_posts:
    for r in refs_of(p):
        if r["type"] == "replied_to": a, k = p.get("in_reply_to_user_id") or tweets.get(r["id"], {}).get("author_id"), "reply"
        elif r["type"] == "quoted": a, k = tweets.get(r["id"], {}).get("author_id"), "quote"
        else: continue
        if a and a != TARGET: O[a][k] += 1
I = collections.defaultdict(collections.Counter)
for p in in_posts:
    a = p.get("author_id")
    if not a or a == TARGET: continue
    kinds = set()
    for r in refs_of(p):
        ra = tweets.get(r["id"], {}).get("author_id")
        if r["type"] == "replied_to" and (p.get("in_reply_to_user_id") == TARGET or ra == TARGET): kinds.add("reply")
        if r["type"] == "quoted" and ra == TARGET: kinds.add("quote")
    for k in kinds or {"mention"}: I[a][k] += 1

def sc(c): return sum(W.get(k, 0) * v for k, v in c.items()) + min(0.5 * c.get("mention", 0), 2.0)
S = {"out": {k: sc(v) for k, v in O.items()}, "in": {k: sc(v) for k, v in I.items()}}
comb = collections.Counter()
for key in ("out", "in"):
    for k, v in S[key].items(): comb[k] += v
S["combined"] = dict(comb)
missing = sorted({k for d in S.values() for k in d if "username" not in users.get(k, {})})
json.dump({"scores": S, "detail_out": {k: dict(v) for k, v in O.items()}, "detail_in": {k: dict(v) for k, v in I.items()},
           "users": users, "missing_user_ids": missing, "posts_read": {"out": len(out_posts), "in": len(in_posts)}},
          open("scores.json", "w"), ensure_ascii=False)
own = users.get(TARGET, {})
os.makedirs("out", exist_ok=True)
accs = [{"handle": users[k]["username"], "name": users[k].get("name", ""), "avatar_url": users[k].get("profile_image_url"), "score": v,
         "out": dict(O.get(k, {})), "in": dict(I.get(k, {}))}
        for k, v in S["combined"].items() if k != TARGET and "username" in users.get(k, {}) and users[k]["username"].lower() not in EXCL]
cfg = {"title": TITLE, "subtitle": PERIOD, "footer": "@" + own.get("username", ""), "theme": THEME, "rings": RINGS,
       "owner": {"handle": own.get("username", "target"), "avatar_url": own.get("profile_image_url")}, "accounts": accs}
json.dump(cfg, open("out/combined.json", "w"), ensure_ascii=False)
top = sorted(accs, key=lambda a: -a["score"])[:10]
print("combined", len(accs), [(a["handle"], round(a["score"], 1)) for a in top])
print("posts_read", {"out": len(out_posts), "in": len(in_posts)})
if missing: print("missing user info (resolve with get_users_by_id, add to raw/extra_users.json):", missing)
