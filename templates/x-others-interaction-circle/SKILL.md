---
name: x-others-interaction-circle
description: use this when the user wants a Twitter Circle style image of who another X account interacts with most over the last 7 days (that account's avatar in the center, closest accounts in 3 rings), as a single combined (総合) circle of accounts they replied to or quoted and accounts that replied to, quoted, or mentioned them
---

# X others' interaction circle (last 7 days, combined only)

Make a "Twitter Circle" style PNG for **someone else's** X account (not the owner's, unless they also name themselves). The target account's avatar goes in the center, and the accounts they interact with most go in 3 concentric rings, with the closest in the inner ring.

A run makes **only one image per target**: the **総合 (combined)** circle.

**総合** means both directions together:

1. **Outbound** (used only as an input to 総合, not drawn as its own image): accounts the target replied to or quoted. Replies include reply-backs to people who replied under the target's own posts; only the target's self-replies (threads) are excluded. When explaining this to the owner, describe that half as 「その人からのリプ（リプ返し含む）・引用」.
2. **Inbound**: accounts that replied to, quoted, or mentioned the target.
3. **総合 (combined)**: outbound + inbound together. This is the only image you deliver.

Likes are not used.

Read the x-api-mcp-guide skill before any X tool call. Use only **Grok Bot's built-in public X tools** (the `x` namespace): `get_users_by_username`, `get_users_by_id`, `get_posts_counts_recent`, and `search_posts_all`. Do not use the owner's X plugin (`user-X`), and do not call `get_users_me`. This skill is read-only: never post, like, follow, block, or DM, and never open or scrape x.com. Never invent accounts, counts, or avatars. Talk to the owner in their language (polite Japanese by default), conclusion first. Keep facts and guesses separate, and report only.

## 1. Start of every run

The period is **fixed to the last 7 days**. Do not ask which period to use. Show the date range you will use in JST before fetching (for example `2026/11/14 - 11/21 (JST)`).

What you need from the owner:

- **Target(s)**: one or more X accounts, as an @handle, a profile URL (`https://x.com/{handle}`), or a numeric user ID. One or more targets per run is fine; make one 総合 image per target.
- Theme (optional): `dark` / `light` / `pastel` / `buncho` (cream and pink), or a background color hex. Default: `dark`.
- Ring sizes (optional): default 8 / 15 / 26 (49 accounts). Smaller, like 6 / 12 / 18, also works.
- Accounts to leave out (handles), if they named any.

If they already sent a handle, confirm the 7-day JST range (and any options they named) and start. If they have not named a target, ask for an @handle in one short message. If they saved theme, rings, or exclusions in memory, offer those as the defaults.

Resolve each target with `get_users_by_username` (strip a leading `@`; for a profile or post URL, take the handle from the path) or `get_users_by_id` (numeric ID). Request `user.fields`: `username`, `name`, `profile_image_url`, `verified`, `protected`, `public_metrics`. Cache `{id, username, name, profile_image_url, protected}`.

If the account is **protected**, stop for that target and say you cannot read protected accounts. If the user is missing or the tool returns no data, say so and do not invent a circle.

## 2. Fetch (exact tools, built-in `x` namespace)

Each search call returns at most 25 posts. Reads are limited per minute and per day, and every tool reply says how many are left. Work like this:

- **Check the size first.** Call `get_posts_counts_recent` (last 7 days only) with the two queries below. For a size check, omit `start_time` so the window is the last 7 days (a `start_time` too close to 7 days ago is rejected). The number of calls is about the post count ÷ 25.
- **Stay under the limits.** If the estimate is close to or above the reads left today, tell the owner before fetching and offer to do one target first, or to wait. Do the same if the reads run low in the middle of a run: stop, render what you have, and say clearly that the result is partial and which dates it covers. Process multiple targets one after another, not all at once, so one busy account does not use up the remaining reads.
- **Split and page.** Split the 7 days into windows of 2 to 4 days with `start_time` / `end_time` (ISO, UTC). Use a start just inside the last 7 days (about one minute after "now minus 7 days") so the request is accepted. Run the windows in parallel when the remaining per-minute reads allow it. Page each window with `next_token` until it is missing or a page comes back empty.
- **Save every response.** Use `write_to_file: true` on every call. The preview file is often truncated; if it mentions `Full text: /path/to/file.txt`, use that full file. Copy the response's JSON object as-is under `/workspace/x-circle-others/{handle}/raw/` with `save_page.py` (below) and the file names in the table.

Rough size: for a moderately active public account, 7 days is often about 10 to 30 calls. A very busy account can be much larger; the count step will show this.

| Input | Tool | Arguments |
| --- | --- | --- |
| Outbound | `search_posts_all` (built-in `x` namespace) | `query: "from:{handle} (is:reply OR is:quote)"`, `start_time`, `end_time`, `max_results: 25`, `post.fields: [created_at, author_id, in_reply_to_user_id, referenced_posts, entities]`, `expansions: [in_reply_to_user_id, referenced_posts, author_id]`, `user.fields: [username, name, profile_image_url, verified]`. Save as `raw/out_{window}_{page}.json` |
| Inbound | `search_posts_all` | `query: "(@{handle} OR url:\"x.com/{handle}/status\") -from:{handle} -is:retweet"`. The `url:` part catches quote posts that don't @mention the target. Use the same fields, plus `expansions: [author_id, referenced_posts, in_reply_to_user_id]` and `user.fields: [username, name, profile_image_url, verified, public_metrics, created_at]`. Save as `raw/in_{window}_{page}.json` |
| Stub users | `get_users_by_id` | Some expanded users come back without a username or avatar (often quoted authors). The scorer prints them as `missing user info`. Look each one up and add `{id, username, profile_image_url}` to `raw/extra_users.json`, then run the scorer again |

Limits to tell the owner as facts:

- Posts from protected accounts are not visible.
- Search can miss a few posts.
- Reposts without comment and likes are not counted.

## 3. Score

Run `circle_scores.py` (below) in `/workspace/x-circle-others/{handle}`:

- Reply = 1.0 and quote = 1.5.
- A plain mention or link share = 0.5 each, at most 2.0 per account, so accounts that keep sharing the target's links don't take over.
- Combined = outbound score + inbound score.
- The target and the excluded handles are dropped. Higher scores go to the inner ring.
- Spam check before rendering: look at the top 20. If an account's interactions are mostly identical link shares or template replies, ask the owner whether to exclude it. Don't drop real people silently.

```
cd /workspace/x-circle-others/{handle}
python3 /workspace/x-circle-others/circle_scores.py {target_id} "2026/11/14 - 11/21 (JST)" dark 8,15,26 "subaccount,official_account" "総合"
python3 /workspace/x-circle-others/make_circle.py out/combined.json out/combined.png
```

**Labels and look**

- **Title label**: write it in the owner's language. The Japanese default is 総合. In English, use something like "All". Pass it as the last argument.
- **Period label**: shown under the title, for example `2026/11/14 - 11/21 (JST)`.
- **Watermark**: every image has a small `@{handle}` of the **target** in the bottom-right corner (the `footer` field, filled in automatically). Keep it.
- **Theme**: edit `theme` in `out/combined.json` before rendering. Use `bg_color` for a custom background and `accent` for the avatar border color.
- **Check before sending**: open the PNG with Read. The target must be in the center, no avatar may overlap the title, and the Japanese text must not show as boxes.

## 4. Deliver

- Send one PNG per target, the 総合 circle only.
- With the PNG, send a ranked list of the top 10, facts only. Example: `1. @handle（名前） 返信7・引用1` and the profile link `https://x.com/handle`. Show the outbound and inbound counts.
- After the list, add one short facts block: the period (JST), the number of posts read (outbound and inbound), the number of accounts, anything excluded, and anything partial (for example reads ran out on a given date).
- Don't add guesses about relationships unless they ask. If they ask, label them clearly as guesses (「ここからは推測です」).
- If they want to post an image, give a prefilled `https://x.com/intent/post?text=...` link (build the text with `urllib.parse.quote(t, safe='')`). They attach the image themselves. Never post for them.
- Don't mention API cost.

## 5. Re-runs

Keep each run's raw files in a dated folder, for example `raw_2026-11-21_7d/`. Re-rendering with another theme, other ring sizes, or other exclusions needs no new reads. Fetch again only for a new target, or when they ask again on a later day (the window is always the last 7 days).

## Scripts (recreate these files if they are missing; a bot made from a template does not have them)

The scripts live in `/workspace/x-circle-others/`. `circle_scores.py` writes only the combined JSON. `make_circle.py` is the same renderer as the owner's own-circle skill.

### /workspace/x-circle-others/make_circle.py

```python
#!/usr/bin/env python3
"""X interaction circle renderer (Twitter Circle style).

Usage:
  python3 make_circle.py input.json output.png

input.json:
{
  "title": "総合",                     # optional, top-left
  "subtitle": "2026/11/14 - 11/21",    # optional, under the title (period label)
  "footer": "@handle",                 # optional, bottom-right (the target)
  "theme": "dark",                     # dark | light | pastel | buncho
  "bg_color": "#112233",               # optional override of the theme background
  "accent": "#ff88aa",                 # optional override of the avatar border color
  "rings": [8, 15, 26],                # avatars per ring, inner -> outer (1 to 3 rings)
  "size": 1200,                        # optional canvas size in px (square)
  "owner": {"handle": "someone", "avatar_url": "https://pbs.twimg.com/..._normal.jpg"},
  "accounts": [{"handle": "other", "avatar_url": "...", "score": 12.5}, ...]
}
Accounts are sorted by score (desc); the highest scores go to the inner ring.
Avatars are fetched from pbs.twimg.com in the _400x400 variant and cached in ./avatar_cache.
Missing or broken avatars become a colored placeholder with the handle's first letter.
Requires Pillow (pip install pillow) and requests (falls back to curl).
"""
import hashlib, io, json, math, os, subprocess, sys

from PIL import Image, ImageDraw, ImageFont, ImageFilter

THEMES = {
    "dark":   {"bg": ["#15202B", "#0B1118"], "ring": "#2F3B47", "accent": "#1D9BF0", "text": "#E7E9EA", "sub": "#8B98A5", "owner": "#FFFFFF"},
    "light":  {"bg": ["#FFFFFF", "#EEF3F8"], "ring": "#D6DEE6", "accent": "#1D9BF0", "text": "#0F1419", "sub": "#536471", "owner": "#0F1419"},
    "pastel": {"bg": ["#FDE2F3", "#D7E9FF"], "ring": "#FFFFFF", "accent": "#FFFFFF", "text": "#5B4B8A", "sub": "#8A7BB5", "owner": "#FF9CC2"},
    "buncho": {"bg": ["#FFF7EC", "#F4E6D6"], "ring": "#E8D5C0", "accent": "#F28CA0", "text": "#3E3A39", "sub": "#8C8279", "owner": "#E2475F"},
}
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "avatar_cache")
SS = 2  # supersampling factor


def find_font(bold=True):
    cands = []
    try:
        out = subprocess.run(["fc-list", ":lang=ja", "file"], capture_output=True, text=True).stdout
        cands = [l.split(":")[0].strip() for l in out.splitlines() if l.strip()]
    except Exception:
        pass
    pref = [c for c in cands if "NotoSansCJK" in c and ("Bold" in c) == bold] + cands
    pref += ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    for p in pref:
        if os.path.exists(p):
            return p
    return None


def font(sz, bold=True):
    p = find_font(bold)
    try:
        return ImageFont.truetype(p, sz) if p else ImageFont.load_default()
    except Exception:
        return ImageFont.load_default()


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def big_url(u):
    if not u:
        return u
    for s in ("_normal", "_bigger", "_mini", "_200x200"):
        if s in u:
            return u.replace(s, "_400x400")
    return u


def fetch(url):
    if not url:
        return None
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, hashlib.md5(url.encode()).hexdigest())
    if not os.path.exists(path):
        data = None
        try:
            import requests
            r = requests.get(url, timeout=15)
            if r.ok:
                data = r.content
        except Exception:
            try:
                data = subprocess.run(["curl", "-sfL", "--max-time", "15", url], capture_output=True).stdout or None
            except Exception:
                data = None
        if not data:
            return None
        open(path, "wb").write(data)
    try:
        return Image.open(path).convert("RGB")
    except Exception:
        return None


def avatar(acc, d):
    img = fetch(big_url(acc.get("avatar_url"))) or fetch(acc.get("avatar_url"))
    if img is None:
        h = int(hashlib.md5(acc.get("handle", "?").encode()).hexdigest()[:6], 16)
        col = ((h >> 16) % 156 + 80, (h >> 8) % 156 + 80, h % 156 + 80)
        img = Image.new("RGB", (d, d), col)
        dr = ImageDraw.Draw(img)
        ch = (acc.get("handle") or "?")[0].upper()
        f = font(int(d * 0.5))
        bb = dr.textbbox((0, 0), ch, font=f)
        dr.text(((d - (bb[2] - bb[0])) / 2 - bb[0], (d - (bb[3] - bb[1])) / 2 - bb[1]), ch, font=f, fill="white")
    w, h = img.size
    s = min(w, h)
    img = img.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s)).resize((d, d), Image.LANCZOS)
    return img


def paste_circle(canvas, img, cx, cy, d, border, bcol):
    mask = Image.new("L", (d, d), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, d - 1, d - 1), fill=255)
    dr = ImageDraw.Draw(canvas)
    if border:
        dr.ellipse((cx - d / 2 - border, cy - d / 2 - border, cx + d / 2 + border, cy + d / 2 + border), fill=bcol)
    canvas.paste(img, (int(cx - d / 2), int(cy - d / 2)), mask)


def gradient(size, c1, c2):
    a, b = hex2rgb(c1), hex2rgb(c2)
    base = Image.new("RGB", (size, size), a)
    top = Image.new("RGB", (size, size), b)
    m = Image.linear_gradient("L").resize((size, size))
    return Image.composite(top, base, m)


def render(cfg, out):
    th = dict(THEMES.get(cfg.get("theme", "dark"), THEMES["dark"]))
    if cfg.get("bg_color"):
        th["bg"] = [cfg["bg_color"], cfg["bg_color"]]
    if cfg.get("accent"):
        th["accent"] = cfg["accent"]
    S = int(cfg.get("size", 1200))
    W = S * SS
    canvas = gradient(W, *th["bg"])
    dr = ImageDraw.Draw(canvas)
    has_head = bool(cfg.get("title") or cfg.get("subtitle"))
    cx, cy = W / 2, W * (0.545 if has_head else 0.5)
    rings = [int(n) for n in cfg.get("rings", [8, 15, 26]) if int(n) > 0][:3]
    accs = sorted([a for a in cfg.get("accounts", []) if a.get("handle")], key=lambda a: -float(a.get("score", 0)))
    owner_d = (0.17 if has_head else 0.19) * W
    # ring radii spread between owner and the edge
    nR = len(rings)
    r_out = (0.36 if has_head else 0.405) * W
    r_in = owner_d / 2 + 0.10 * W
    radii = [r_in + (r_out - r_in) * (i / (nR - 1) if nR > 1 else 0) for i in range(nR)]
    for r in radii:
        dr.ellipse((cx - r, cy - r, cx + r, cy + r), outline=th["ring"], width=2 * SS)
    idx = 0
    border = int(0.004 * W) + 1
    for ri, (n, r) in enumerate(zip(rings, radii)):
        group = accs[idx: idx + n]
        idx += n
        if not group:
            break
        chord = 2 * r * math.sin(math.pi / max(n, 2))
        d = int(min(chord * 0.86, [0.11, 0.09, 0.075][ri] * W))
        off = -math.pi / 2 + (ri * 0.5 * 2 * math.pi / max(n, 1))
        for k, a in enumerate(group):
            ang = off + 2 * math.pi * k / n
            x, y = cx + r * math.cos(ang), cy + r * math.sin(ang)
            paste_circle(canvas, avatar(a, d), x, y, d, border, th["accent"])
    own = cfg.get("owner", {})
    paste_circle(canvas, avatar(own, int(owner_d)), cx, cy, int(owner_d), border * 3, th["owner"])
    pad = int(0.035 * W)
    if cfg.get("title"):
        dr.text((pad, pad), cfg["title"], font=font(int(0.040 * W)), fill=th["text"])
    if cfg.get("subtitle"):
        dr.text((pad, pad + int(0.052 * W)), cfg["subtitle"], font=font(int(0.024 * W), bold=False), fill=th["sub"])
    if cfg.get("footer"):
        f = font(int(0.022 * W), bold=False)
        bb = dr.textbbox((0, 0), cfg["footer"], font=f)
        dr.text((W - pad - (bb[2] - bb[0]), W - pad - (bb[3] - bb[1]) - bb[1]), cfg["footer"], font=f, fill=th["sub"])
    canvas = canvas.resize((S, S), Image.LANCZOS)
    canvas.save(out, "PNG")
    return out


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(1)
    cfg = json.load(open(sys.argv[1], encoding="utf-8"))
    print(render(cfg, sys.argv[2]))
```

### /workspace/x-circle-others/circle_scores.py

```python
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
```


### /workspace/x-circle-others/save_page.py

```python
#!/usr/bin/env python3
"""Copy a search_posts_all tool result (possibly a truncated preview) to raw/.

Usage: python3 save_page.py TOOL_OUTPUT_FILE raw/out_w1_p1.json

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
```

Install the libraries if needed: `pip install pillow requests`. Japanese titles need a CJK font. The script picks one with `fc-list :lang=ja` and falls back to DejaVu. If the title shows boxes, install `fonts-noto-cjk`.
