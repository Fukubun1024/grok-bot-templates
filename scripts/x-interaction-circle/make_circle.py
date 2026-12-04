#!/usr/bin/env python3
"""X interaction circle renderer (Twitter Circle style).

Usage:
  python3 make_circle.py input.json output.png

input.json:
{
  "title": "Reply Circle",              # optional, top-left
  "subtitle": "2026/10/22 - 11/20",     # optional, under the title (period label)
  "footer": "@your_handle",                # optional, bottom-right
  "theme": "dark",                      # dark | light | pastel | buncho
  "bg_color": "#112233",                # optional override of the theme background
  "accent": "#ff88aa",                  # optional override of the avatar border color
  "rings": [8, 15, 26],                 # avatars per ring, inner -> outer (1 to 3 rings)
  "size": 1200,                         # optional canvas size in px (square)
  "owner": {"handle": "your_handle", "avatar_url": "https://pbs.twimg.com/..._normal.jpg"},
  "accounts": [{"handle": "someone", "avatar_url": "...", "score": 12.5}, ...]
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
