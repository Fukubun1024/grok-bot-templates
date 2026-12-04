#!/usr/bin/env python3
"""Turn saved X tool pages into circle input JSONs.

Usage: python3 circle_scores.py OWNER_ID "PERIOD LABEL" THEME [RINGS e.g. 8,15,26] [EXCLUDE handles comma-separated] [TITLES "自分から,みんなから,総合"]
Reads (each file = one tool response's JSON object, saved as-is):
  raw/out_*.json     search_posts_all  from:{handle} (is:reply OR is:quote)
  raw/in_*.json      search_posts_all  (@{handle} OR url:"x.com/{handle}/status") -from:{handle} -is:retweet
  raw/extra_users.json (optional) list of user objects from get_users_by_id for stub users
Writes scores.json and out/{1_outbound,2_inbound,3_combined}.json (render with make_circle.py).
"""
import collections, glob, json, os, sys

OWNER = sys.argv[1]; PERIOD = sys.argv[2]; THEME = sys.argv[3] if len(sys.argv) > 3 else "dark"
RINGS = [int(x) for x in (sys.argv[4] if len(sys.argv) > 4 else "8,15,26").split(",")]
EXCL = {h.lower().lstrip("@") for h in (sys.argv[5].split(",") if len(sys.argv) > 5 and sys.argv[5] else [])}
TITLES = (sys.argv[6] if len(sys.argv) > 6 and sys.argv[6] else "自分から,みんなから,総合").split(",")
W = {"reply": 1.0, "quote": 1.5}          # replies/quotes; plain mentions or link shares = 0.5 each, max 2.0 per account
users, tweets = {}, {}

def add_users(lst):
    for u in lst:
        if "username" in u or u["id"] not in users:
            users[u["id"]] = u

def load(pat):
    posts, seen = [], set()
    for f in sorted(glob.glob(pat)):
        o = json.load(open(f))
        add_users(o.get("includes", {}).get("users", []))
        for t in o.get("includes", {}).get("tweets", []): tweets[t["id"]] = t
        for p in o.get("data", []) or []:
            if p["id"] not in seen: seen.add(p["id"]); posts.append(p)
    return posts

out_posts, in_posts = load("raw/out_*.json"), load("raw/in_*.json")
if os.path.exists("raw/extra_users.json"): add_users(json.load(open("raw/extra_users.json")))
O = collections.defaultdict(collections.Counter)
for p in out_posts:
    for r in p.get("referenced_tweets", []):
        if r["type"] == "replied_to": a, k = p.get("in_reply_to_user_id") or tweets.get(r["id"], {}).get("author_id"), "reply"
        elif r["type"] == "quoted": a, k = tweets.get(r["id"], {}).get("author_id"), "quote"
        else: continue
        if a and a != OWNER: O[a][k] += 1
I = collections.defaultdict(collections.Counter)
for p in in_posts:
    a = p.get("author_id")
    if not a or a == OWNER: continue
    kinds = set()
    for r in p.get("referenced_tweets", []):
        ra = tweets.get(r["id"], {}).get("author_id")
        if r["type"] == "replied_to" and (p.get("in_reply_to_user_id") == OWNER or ra == OWNER): kinds.add("reply")
        if r["type"] == "quoted" and ra == OWNER: kinds.add("quote")
    for k in kinds or {"mention"}: I[a][k] += 1

def sc(c): return sum(W.get(k, 0) * v for k, v in c.items()) + min(0.5 * c.get("mention", 0), 2.0)
S = {"out": {k: sc(v) for k, v in O.items()}, "in": {k: sc(v) for k, v in I.items()}}
comb = collections.Counter()
for key in ("out", "in"):
    for k, v in S[key].items(): comb[k] += v
S["combined"] = dict(comb)
missing = sorted({k for d in S.values() for k in d if "username" not in users.get(k, {})})
json.dump({"scores": S, "detail_out": {k: dict(v) for k, v in O.items()}, "detail_in": {k: dict(v) for k, v in I.items()},
           "users": users, "missing_user_ids": missing}, open("scores.json", "w"), ensure_ascii=False)
own = users.get(OWNER, {})
os.makedirs("out", exist_ok=True)
titles = {"out": ("1_outbound", TITLES[0]), "in": ("2_inbound", TITLES[1]), "combined": ("3_combined", TITLES[2])}
for key, (fn, title) in titles.items():
    accs = [{"handle": users[k]["username"], "avatar_url": users[k].get("profile_image_url"), "score": v}
            for k, v in S[key].items() if k != OWNER and "username" in users.get(k, {}) and users[k]["username"].lower() not in EXCL]
    cfg = {"title": title, "subtitle": PERIOD, "footer": "@" + own.get("username", ""), "theme": THEME, "rings": RINGS,
           "owner": {"handle": own.get("username", "me"), "avatar_url": own.get("profile_image_url")}, "accounts": accs}
    json.dump(cfg, open(f"out/{fn}.json", "w"), ensure_ascii=False)
    top = sorted(accs, key=lambda a: -a["score"])[:10]
    print(key, len(accs), [(a["handle"], round(a["score"], 1)) for a in top])
if missing: print("missing user info (resolve with get_users_by_id, add to raw/extra_users.json):", missing)
