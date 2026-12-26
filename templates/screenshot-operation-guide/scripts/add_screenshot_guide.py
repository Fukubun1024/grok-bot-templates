#!/usr/bin/env python3
"""Add a clear step-by-step operation guide to screenshots (still images).

Usage:
  python3 add_screenshot_guide.py --probe shot.png
  python3 add_screenshot_guide.py --grid shot.png --out shot_grid.png [--grid-step 50]
  python3 add_screenshot_guide.py --plan plan.json --out guide.png
  python3 add_screenshot_guide.py --plan plan.json --out sheet.png --out-dir steps/

Screen recordings (capture key moments as screenshots):
  python3 add_screenshot_guide.py --probe-video recording.mp4
  python3 add_screenshot_guide.py --extract-frames recording.mp4 --out-dir work/overview --every 0.5 --grid
  python3 add_screenshot_guide.py --extract-frames recording.mp4 --out-dir work/steps --times 3.95,6.45,9.45

Modes (plan "mode"):
  single    - one screenshot with one or more numbered steps
  sheet     - 2-4 screenshots combined into one step sheet (layout "row" or "grid2x2")
  carousel  - 2-4 screenshots as individual numbered PNGs (step_01.png, step_02.png, ...)
  both      - the combined sheet plus the individual numbered PNGs

Presets (plan "preset"):
  clear   - vivid red outline/ring, red arrow, red pill label, white step badge (default)
  modern  - rounded screenshot card with shadow, spotlight dim, navy pill, accent step badge
  minimal - thinner outline, clean semi-transparent dark pill, step badge

All coordinates in the plan are pixels of the source screenshot.
Japanese text is drawn with Pillow and Noto Sans CJK JP Bold at 2x supersampling.
Everything runs locally; nothing is uploaded or posted.
"""
import argparse
import json
import math
import os
import subprocess
import sys
from fractions import Fraction

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

WHITE = (255, 255, 255, 255)
BLACK = (0, 0, 0, 255)
DARK_OUTLINE = (16, 16, 22, 255)
DEFAULT_ACCENT = (255, 59, 48, 255)
NAVY_PILL = (20, 25, 38, 242)
MINIMAL_PILL = (14, 16, 22, 215)
RESULT_GREEN = (34, 197, 94, 255)
SS = 2  # 2x supersampling for crisp edges
REF_W = 1080.0  # style sizes are tuned for a 1080px-wide screenshot and scaled from there

PRESET_ALIASES = {
    "clear": "clear", "くっきり解説": "clear", "くっきり": "clear",
    "modern": "modern", "モダン紹介風": "modern", "モダン": "modern",
    "minimal": "minimal", "シンプル最小限": "minimal", "シンプル": "minimal",
}


# ---------------------------------------------------------------- fonts / colors

def find_font():
    candidates = []
    try:
        listed = subprocess.check_output(
            ["fc-list", "Noto Sans CJK JP:style=Bold", "file"], text=True
        )
        candidates += [line.split(":")[0].strip() for line in listed.splitlines() if line.strip()]
    except Exception:
        pass
    candidates += [
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
        "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc",
    ]
    for path in candidates:
        if not path or not os.path.exists(path):
            continue
        for idx in range(0, 8):
            try:
                f = ImageFont.truetype(path, 32, index=idx)
            except Exception:
                break
            name = " ".join(f.getname())
            if "JP" in name and "Mono" not in name:
                return path, idx
        try:
            ImageFont.truetype(path, 32, index=0)
            return path, 0
        except Exception:
            continue
    raise SystemExit("Japanese bold font not found (Noto Sans CJK JP Bold).")


FONT_PATH, FONT_INDEX = None, 0


def font(size):
    global FONT_PATH, FONT_INDEX
    if FONT_PATH is None:
        FONT_PATH, FONT_INDEX = find_font()
    return ImageFont.truetype(FONT_PATH, max(8, int(round(size))), index=FONT_INDEX)


def hex_rgb(s, default=(11, 11, 15)):
    if not s:
        return default
    s = str(s).strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    try:
        return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:
        return default


def hex_rgba(s, alpha=255, default=DEFAULT_ACCENT):
    if not s:
        return default
    r, g, b = hex_rgb(s, default[:3])
    return (r, g, b, alpha)


def resolve_preset(name):
    if not name:
        return "clear"
    key = str(name).strip()
    if key in PRESET_ALIASES:
        return PRESET_ALIASES[key]
    raise SystemExit(f"Unknown preset: {name} (use clear / modern / minimal)")


# ---------------------------------------------------------------- text helpers

def text_size(draw, text, fnt):
    bb = draw.textbbox((0, 0), text, font=fnt)
    return bb[2] - bb[0], bb[3] - bb[1], bb


def wrap_japanese_label(text, max_chars_per_line=12, hard_max=14):
    """Wrap a label into at most 2 natural lines (about 12 Japanese chars per line)."""
    if not text:
        return [""]
    if "\n" in text:
        return [ln.strip() for ln in text.split("\n") if ln.strip()][:2]
    text = text.strip()
    if len(text) <= hard_max:
        return [text]
    target = max(6, min(max_chars_per_line, len(text) // 2 + 1))
    best_idx, best_score = None, 999
    after_chars = set("のをにでへと、。」』)）")
    before_chars = set("を「『")
    for idx in range(4, len(text) - 2):
        left_len, right_len = idx, len(text) - idx
        if left_len > hard_max + 2 or right_len > hard_max + 2:
            continue
        bonus = 0
        if text[idx - 1] in after_chars:
            bonus -= 3
        if text[idx] in before_chars:
            bonus -= 2
        if text[idx] in set("、。」』)）"):
            bonus += 6
        score = abs(idx - target) + bonus
        if score < best_score:
            best_score, best_idx = score, idx
    if best_idx is None:
        best_idx = min(hard_max, len(text) // 2)
    return [text[:best_idx].strip(), text[best_idx:].strip()]


def wrap_title(text, max_chars):
    if not text:
        return []
    if "\n" in text:
        return [ln.strip() for ln in text.split("\n") if ln.strip()][:2]
    text = text.strip()
    if len(text) <= max_chars:
        return [text]
    return wrap_japanese_label(text, max_chars_per_line=max_chars, hard_max=max_chars + 2)


def step_badge_text(n, style="number"):
    circled = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
    if style == "circled" and 1 <= n <= len(circled):
        return circled[n - 1]
    return str(n)


# ---------------------------------------------------------------- geometry helpers

def rect_overlap_area(a, b):
    x0, y0 = max(a[0], b[0]), max(a[1], b[1])
    x1, y1 = min(a[2], b[2]), min(a[3], b[3])
    if x1 <= x0 or y1 <= y0:
        return 0.0
    return (x1 - x0) * (y1 - y0)


def expand(box, p):
    return [box[0] - p, box[1] - p, box[2] + p, box[3] + p]


def circle_box(cx, cy, r):
    return [cx - r, cy - r, cx + r, cy + r]


def rounded_shadow(base, box, radius, blur=14, alpha=150, offset=(0, 6), ellipse=False):
    sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(sh)
    if ellipse:
        d.ellipse(box, fill=(0, 0, 0, alpha))
    else:
        d.rounded_rectangle(box, radius=radius, fill=(0, 0, 0, alpha))
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    if offset != (0, 0):
        shifted = Image.new("RGBA", base.size, (0, 0, 0, 0))
        shifted.paste(sh, (int(round(offset[0])), int(round(offset[1]))), sh)
        sh = shifted
    base.alpha_composite(sh)


def rounded_mask(size, radius):
    w, h = size
    m = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=radius * SS, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def make_gradient_bg(w, h, base_rgb):
    strip = Image.new("RGB", (1, h), base_rgb)
    top_rgb = tuple(min(255, c + 14) for c in base_rgb)
    px = strip.load()
    for y in range(h):
        t = y / max(1, h - 1)
        px[0, y] = tuple(int(top_rgb[i] * (1 - t) + base_rgb[i] * t) for i in range(3))
    return strip.resize((w, h), Image.NEAREST)


def load_image(path):
    im = Image.open(path)
    im = ImageOps.exif_transpose(im)
    return im.convert("RGBA")


# ---------------------------------------------------------------- privacy blur

def apply_blur_regions(img, regions, k):
    """Gaussian-blur rectangular regions given in source pixels (k = working/source scale)."""
    for reg in regions or []:
        box = reg.get("box") if isinstance(reg, dict) else reg
        if not box or len(box) != 4:
            continue
        radius = float(reg.get("radius", 18)) if isinstance(reg, dict) else 18.0
        x0, y0, x1, y1 = [v * k for v in box]
        x0, x1 = sorted((x0, x1))
        y0, y1 = sorted((y0, y1))
        x0 = max(0, int(math.floor(x0)))
        y0 = max(0, int(math.floor(y0)))
        x1 = min(img.width, int(math.ceil(x1)))
        y1 = min(img.height, int(math.ceil(y1)))
        if x1 - x0 < 2 or y1 - y0 < 2:
            continue
        r = max(2.0, radius * k)
        # Blur with margin so edges of the region are fully blurred, then paste back.
        m = int(math.ceil(r * 2))
        cx0, cy0 = max(0, x0 - m), max(0, y0 - m)
        cx1, cy1 = min(img.width, x1 + m), min(img.height, y1 + m)
        crop = img.crop((cx0, cy0, cx1, cy1)).filter(ImageFilter.GaussianBlur(r))
        # second pass for stronger masking of text
        crop = crop.filter(ImageFilter.GaussianBlur(r * 0.6))
        part = crop.crop((x0 - cx0, y0 - cy0, x1 - cx0, y1 - cy0))
        img.paste(part, (x0, y0))
    return img


# ---------------------------------------------------------------- pills

def measure_step_pill(lines, fsize_px, show_badge, badge_str, max_w_px, min_size=None):
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    size = float(fsize_px)
    if min_size is None:
        min_size = size * 0.7
    while True:
        fnt = font(size)
        line_metrics = [text_size(tmp, ln, fnt) for ln in lines]
        max_tw = max(m[0] for m in line_metrics)
        line_h = max(m[1] for m in line_metrics)
        line_gap = int(size * 0.28) if len(lines) > 1 else 0
        text_block_h = line_h * len(lines) + line_gap * (len(lines) - 1)
        badge_d = int(size * 1.18) if show_badge else 0
        badge_gap = int(size * 0.34) if show_badge else 0
        padx = int(size * 0.56)
        pady = int(size * 0.34)
        pw = padx * 2 + badge_d + badge_gap + max_tw
        ph = max(badge_d, text_block_h) + pady * 2
        if not max_w_px or pw <= max_w_px or size <= min_size:
            return {
                "size": size, "pw": pw, "ph": ph, "padx": padx, "pady": pady,
                "badge_d": badge_d, "badge_gap": badge_gap, "line_h": line_h,
                "line_gap": line_gap, "max_tw": max_tw, "text_block_h": text_block_h,
                "lines": lines, "badge_str": badge_str,
            }
        size -= 1.0


def draw_step_pill(layer, cx, cy, metrics, preset, accent, show_badge, S=SS):
    pw, ph = metrics["pw"] * S, metrics["ph"] * S
    x0, y0 = cx * S - pw / 2, cy * S - ph / 2
    x1, y1 = x0 + pw, y0 + ph
    is_multiline = len(metrics["lines"]) > 1
    rad = (metrics["size"] * 0.62 * S) if is_multiline else (ph / 2)

    if preset == "modern":
        fill, border, border_w = NAVY_PILL, WHITE, 3 * S
        badge_bg, badge_fg, text_fg = accent, WHITE, WHITE
    elif preset == "minimal":
        fill, border, border_w = MINIMAL_PILL, (255, 255, 255, 165), 2 * S
        badge_bg, badge_fg, text_fg = accent, WHITE, WHITE
    else:
        fill, border, border_w = (accent[0], accent[1], accent[2], 246), WHITE, 4 * S
        badge_bg, badge_fg, text_fg = WHITE, accent, WHITE

    rounded_shadow(layer, [x0, y0, x1, y1], rad, blur=13 * S / 2, alpha=145, offset=(0, 6 * S))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle([x0, y0, x1, y1], radius=rad, fill=fill, outline=border, width=max(1, int(round(border_w))))

    cursor_x = x0 + metrics["padx"] * S
    mid_y = (y0 + y1) / 2
    if show_badge and metrics["badge_d"] > 0:
        bd = metrics["badge_d"] * S
        bx0, by0 = cursor_x, mid_y - bd / 2
        bx1, by1 = bx0 + bd, by0 + bd
        d.ellipse([bx0, by0, bx1, by1], fill=badge_bg)
        bstr = metrics["badge_str"]
        bfnt = font(bd * (0.62 if len(bstr) == 1 else 0.44))
        bw, bh, bbb = text_size(d, bstr, bfnt)
        d.text(((bx0 + bx1) / 2 - bw / 2 - bbb[0], (by0 + by1) / 2 - bh / 2 - bbb[1]), bstr, font=bfnt, fill=badge_fg)
        cursor_x += bd + metrics["badge_gap"] * S

    fnt = font(metrics["size"] * S)
    line_h, line_gap = metrics["line_h"] * S, metrics["line_gap"] * S
    ty = mid_y - metrics["text_block_h"] * S / 2
    for ln in metrics["lines"]:
        _, _, bb = text_size(d, ln, fnt)
        d.text((cursor_x - bb[0], ty - bb[1]), ln, font=fnt, fill=text_fg)
        ty += line_h + line_gap
    return [x0 / S, y0 / S, x1 / S, y1 / S]


# ---------------------------------------------------------------- arrows / highlights

def draw_arrow(layer, start, tip, color=DEFAULT_ACCENT, width=13, head_len=40, head_w=44, S=SS):
    x1, y1 = start[0] * S, start[1] * S
    x2, y2 = tip[0] * S, tip[1] * S
    width, head_len, head_w = width * S, head_len * S, head_w * S
    if math.hypot(x2 - x1, y2 - y1) < head_len * 0.9:
        return
    ang = math.atan2(y2 - y1, x2 - x1)
    bx, by = x2 - head_len * math.cos(ang), y2 - head_len * math.sin(ang)
    nx, ny = -math.sin(ang), math.cos(ang)
    head = [(x2, y2), (bx + nx * head_w / 2, by + ny * head_w / 2), (bx - nx * head_w / 2, by - ny * head_w / 2)]

    def paint(d, col, extra):
        w = int(round(width + 2 * extra))
        d.line([(x1, y1), (bx, by)], fill=col, width=max(1, w))
        r = w / 2
        d.ellipse([x1 - r, y1 - r, x1 + r, y1 + r], fill=col)
        if extra > 0:
            cx = sum(p[0] for p in head) / 3
            cy = sum(p[1] for p in head) / 3
            hh = []
            for px, py in head:
                vx, vy = px - cx, py - cy
                L = math.hypot(vx, vy) or 1
                hh.append((px + vx / L * extra * 1.7, py + vy / L * extra * 1.7))
        else:
            hh = head
        d.polygon(hh, fill=col)

    shadow = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    paint(ImageDraw.Draw(shadow), (0, 0, 0, 145), 6 * S)
    layer.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(8 * S / 2)))
    d = ImageDraw.Draw(layer)
    paint(d, DARK_OUTLINE, 5 * S)
    paint(d, WHITE, 3 * S)
    paint(d, color, 0)


def draw_highlight(layer, cx, cy, radius, box, preset, accent, S=SS):
    glow = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    if preset == "modern":
        main_col, glow_col = WHITE, (255, 255, 255, 175)
        outer_w, mid_w, inner_w = 11 * S, 7 * S, 5 * S
    elif preset == "minimal":
        main_col, glow_col = accent, (accent[0], accent[1], accent[2], 120)
        outer_w, mid_w, inner_w = 7 * S, 5 * S, 3 * S
    else:
        main_col, glow_col = accent, (accent[0], accent[1], accent[2], 195)
        outer_w, mid_w, inner_w = 12 * S, 8 * S, 5 * S
    W = lambda v: max(1, int(round(v)))
    if box:
        pad = 8 * S
        x0, y0, x1, y1 = box[0] * S - pad, box[1] * S - pad, box[2] * S + pad, box[3] * S + pad
        rad = min(28 * S, abs(x1 - x0) / 4, abs(y1 - y0) / 4)
        gd.rounded_rectangle([x0, y0, x1, y1], radius=rad, outline=glow_col, width=W(8 * S))
        layer.alpha_composite(glow.filter(ImageFilter.GaussianBlur(8 * S / 2)))
        d = ImageDraw.Draw(layer)
        d.rounded_rectangle([x0, y0, x1, y1], radius=rad, outline=DARK_OUTLINE, width=W(outer_w))
        d.rounded_rectangle([x0, y0, x1, y1], radius=rad, outline=WHITE, width=W(mid_w))
        d.rounded_rectangle([x0, y0, x1, y1], radius=rad, outline=main_col, width=W(inner_w))
    else:
        X, Y, r = cx * S, cy * S, radius * S
        gd.ellipse([X - r, Y - r, X + r, Y + r], outline=glow_col, width=W(8 * S))
        layer.alpha_composite(glow.filter(ImageFilter.GaussianBlur(8 * S / 2)))
        d = ImageDraw.Draw(layer)
        d.ellipse([X - r, Y - r, X + r, Y + r], outline=DARK_OUTLINE, width=W(outer_w))
        d.ellipse([X - r, Y - r, X + r, Y + r], outline=WHITE, width=W(mid_w))
        d.ellipse([X - r, Y - r, X + r, Y + r], outline=main_col, width=W(inner_w))


def spotlight_layer(size, screen_rect, targets, strength=0.46, card_radius=0, feather=14):
    """Dim the screenshot outside the target shapes (targets: list of ("box", box) or ("circle", (cx, cy, r)))."""
    ow, oh = size
    sx0, sy0, sx1, sy1 = screen_rect
    mask = Image.new("L", (ow, oh), 0)
    md = ImageDraw.Draw(mask)
    if card_radius > 0:
        md.rounded_rectangle([sx0, sy0, sx1, sy1], radius=card_radius, fill=255)
    else:
        md.rectangle([sx0, sy0, sx1, sy1], fill=255)
    hole = Image.new("L", (ow, oh), 255)
    hd = ImageDraw.Draw(hole)
    for kind, geo in targets:
        if kind == "box":
            x0, y0, x1, y1 = expand(geo, 16)
            rad = min(32, abs(x1 - x0) / 4, abs(y1 - y0) / 4)
            hd.rounded_rectangle([x0, y0, x1, y1], radius=rad, fill=0)
        else:
            cx, cy, r = geo
            rr = r + 14
            hd.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=0)
    hole = hole.filter(ImageFilter.GaussianBlur(feather))
    alpha_img = ImageChops.darker(mask, hole).point(lambda v: int(v * strength))
    dim = Image.new("RGBA", (ow, oh), (0, 0, 0, 0))
    dim.putalpha(alpha_img)
    return dim


# ---------------------------------------------------------------- step geometry

class StepGeo:
    def __init__(self, step, idx, k, u, default_n):
        self.raw = step
        self.k = k
        self.n = int(step.get("n", default_n))
        box = step.get("box")
        shape = step.get("shape")
        if box and shape != "circle":
            b = [v * k for v in box]
            self.box = [min(b[0], b[2]), min(b[1], b[3]), max(b[0], b[2]), max(b[1], b[3])]
        else:
            self.box = None
        if "x" in step and "y" in step:
            self.cx, self.cy = float(step["x"]) * k, float(step["y"]) * k
        elif self.box:
            self.cx, self.cy = (self.box[0] + self.box[2]) / 2, (self.box[1] + self.box[3]) / 2
        elif box:  # circle from box
            b = [v * k for v in box]
            self.cx, self.cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        else:
            raise SystemExit(f"Step {self.n}: needs x/y or box.")
        if self.box:
            self.radius = max(self.box[2] - self.box[0], self.box[3] - self.box[1]) / 2
        elif step.get("radius"):
            self.radius = float(step["radius"]) * k
        elif box:
            b = [v * k for v in box]
            self.radius = max(abs(b[2] - b[0]), abs(b[3] - b[1])) / 2
        else:
            self.radius = 60 * k  # default tap ring: 60 source px
        self.label = step.get("label", "")
        self.label_pos = step.get("label_pos", "auto")
        self.arrow = step.get("arrow", True)
        self.show_badge = step.get("badge", True)
        self.font_size = step.get("font_size")

    def target_box(self, pad):
        if self.box:
            return expand(self.box, pad)
        return circle_box(self.cx, self.cy, self.radius + pad)

    def edge_point_toward(self, px, py, pad):
        """Point on the highlight outline in the direction of (px, py)."""
        dx, dy = px - self.cx, py - self.cy
        L = math.hypot(dx, dy) or 1.0
        dx, dy = dx / L, dy / L
        if self.box:
            hw = (self.box[2] - self.box[0]) / 2 + pad
            hh = (self.box[3] - self.box[1]) / 2 + pad
            tx = hw / abs(dx) if abs(dx) > 1e-6 else 1e9
            ty = hh / abs(dy) if abs(dy) > 1e-6 else 1e9
            t = min(tx, ty)
        else:
            t = self.radius + pad
        return self.cx + dx * t, self.cy + dy * t


def rect_edge_point_toward(rect, px, py):
    cx, cy = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
    dx, dy = px - cx, py - cy
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return cx, cy
    hw, hh = (rect[2] - rect[0]) / 2, (rect[3] - rect[1]) / 2
    tx = hw / abs(dx) if abs(dx) > 1e-6 else 1e9
    ty = hh / abs(dy) if abs(dy) > 1e-6 else 1e9
    t = min(tx, ty)
    return cx + dx * t, cy + dy * t


# ---------------------------------------------------------------- label placement

def place_label(step, metrics, bounds, avoid_targets, placed, obstacles, u, prefer_vertical=True):
    """Pick a label center. bounds = (x0, y0, x1, y1) allowed area for the pill."""
    pw, ph = metrics["pw"], metrics["ph"]
    hw, hh = pw / 2, ph / 2
    bx0, by0, bx1, by1 = bounds
    tb = step.target_box(10 * u)
    gap = 78 * u
    req = step.label_pos
    dirs = [req] if req in ("top", "bottom", "left", "right") else ["top", "bottom", "left", "right"]
    if isinstance(req, (list, tuple)) and len(req) == 2:
        return float(req[0]) * step.k, float(req[1]) * step.k, "fixed"

    cands = []
    for d in dirs:
        if d in ("top", "bottom"):
            ly = tb[1] - gap - hh if d == "top" else tb[3] + gap + hh
            xs = [step.cx]
            span = (bx1 - bx0)
            for f in (-0.5, -0.33, -0.2, 0.2, 0.33, 0.5):
                xs.append(step.cx + f * span)
            xs += [bx0 + hw, bx1 - hw]
            for lx in xs:
                cands.append((d, lx, ly))
            # second row further away
            ly2 = ly - (ph + 24 * u) if d == "top" else ly + (ph + 24 * u)
            for lx in xs:
                cands.append((d, lx, ly2))
        else:
            lx = tb[0] - gap - hw if d == "left" else tb[2] + gap + hw
            ys = [step.cy]
            span = (by1 - by0)
            for f in (-0.3, -0.15, 0.15, 0.3):
                ys.append(step.cy + f * span)
            for ly in ys:
                cands.append((d, lx, ly))

    best = None
    for d, lx, ly in cands:
        lx_c = min(max(lx, bx0 + hw), bx1 - hw)
        ly_c = min(max(ly, by0 + hh), by1 - hh)
        pill = [lx_c - hw, ly_c - hh, lx_c + hw, ly_c + hh]
        score = 0.0
        score += rect_overlap_area(pill, tb) * 200.0
        for t in avoid_targets:
            score += rect_overlap_area(expand(pill, 6 * u), t) * 120.0
        for p in placed:
            score += rect_overlap_area(expand(pill, 14 * u), p) * 150.0
        for o in obstacles:
            score += rect_overlap_area(pill, o) * 150.0
        # penalty if clamping moved the candidate (it got squeezed)
        score += (abs(lx_c - lx) + abs(ly_c - ly)) * 3.0
        dist = math.hypot(lx_c - step.cx, ly_c - step.cy)
        score += dist * 0.35
        if prefer_vertical and d in ("left", "right"):
            score += 60 * u
        if req in ("top", "bottom", "left", "right") and d != req:
            score += 1e6
        if best is None or score < best[0]:
            best = (score, d, lx_c, ly_c)
    return best[2], best[3], best[1]


# ---------------------------------------------------------------- loupe

def loupe_config(cfg, k, u):
    if not cfg or not cfg.get("enabled", True):
        return None
    return {
        "scale": float(cfg.get("scale", 2.0)),
        "radius": float(cfg.get("radius", 90)) * (k if cfg.get("radius_in_source_px") else u),
        "pos": cfg.get("pos", "auto"),
        "step": cfg.get("step"),
        "target": cfg.get("target"),
        "label": cfg.get("label"),
    }


def draw_loupe(base_ss, source_img, center, radius, target, scale, accent, preset, u, S=SS):
    """Draw a circular magnified callout at 'center' showing 'target' zoomed by 'scale'."""
    lx, ly = center
    tx, ty = target
    # connector line from loupe edge to target
    ang = math.atan2(ty - ly, tx - lx)
    sx, sy = lx + math.cos(ang) * radius, ly + math.sin(ang) * radius
    conn = Image.new("RGBA", base_ss.size, (0, 0, 0, 0))
    cd = ImageDraw.Draw(conn)
    w = max(2, int(round(7 * u * S)))
    cd.line([(sx * S, sy * S), (tx * S, ty * S)], fill=(0, 0, 0, 150), width=w + int(8 * u * S))
    cd.line([(sx * S, sy * S), (tx * S, ty * S)], fill=WHITE, width=w + int(4 * u * S))
    cd.line([(sx * S, sy * S), (tx * S, ty * S)], fill=accent if preset != "modern" else WHITE, width=w)
    base_ss.alpha_composite(conn)

    # magnified content (source_img is at working resolution, 1x)
    src_r = radius / scale
    crop = source_img.crop((
        int(round(tx - src_r)), int(round(ty - src_r)), int(round(tx + src_r)), int(round(ty + src_r))
    )) if (tx - src_r >= 0 and ty - src_r >= 0 and tx + src_r <= source_img.width and ty + src_r <= source_img.height) else None
    if crop is None:
        pad = int(math.ceil(src_r)) + 2
        padded = ImageOps.expand(source_img, border=pad, fill=(0, 0, 0, 255))
        crop = padded.crop((int(round(tx + pad - src_r)), int(round(ty + pad - src_r)),
                            int(round(tx + pad + src_r)), int(round(ty + pad + src_r))))
    d_ss = int(round(radius * 2 * S))
    zoom = crop.resize((d_ss, d_ss), Image.LANCZOS).convert("RGBA")
    mask = Image.new("L", (d_ss, d_ss), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, d_ss - 1, d_ss - 1], fill=255)
    px, py = int(round((lx - radius) * S)), int(round((ly - radius) * S))

    rounded_shadow(base_ss, [px, py, px + d_ss, py + d_ss], radius * S, blur=16 * u * S, alpha=190, offset=(0, 8 * u * S), ellipse=True)
    base_ss.paste(zoom, (px, py), mask)

    ring = Image.new("RGBA", base_ss.size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    box = [px, py, px + d_ss, py + d_ss]
    ring_col = accent if preset != "modern" else WHITE
    rd.ellipse(expand(box, 5 * u * S), outline=DARK_OUTLINE, width=max(1, int(round(12 * u * S))))
    rd.ellipse(expand(box, 2 * u * S), outline=WHITE, width=max(1, int(round(8 * u * S))))
    rd.ellipse(box, outline=ring_col, width=max(1, int(round(5 * u * S))))
    base_ss.alpha_composite(ring)


# ---------------------------------------------------------------- one screenshot

def render_screen(image_path, screen, style, counter):
    """Render guides onto one screenshot at working resolution.

    Returns dict(image=RGBA working image, k, u, steps=[...]).
    counter: dict with running step number for steps without explicit n.
    """
    src = load_image(image_path)
    sw, sh = src.size
    preset = style["preset"]
    accent = style["accent"]
    badge_style = style["badge_style"]
    k = max(1.0, REF_W / sw) if style.get("upscale", True) else 1.0
    ww, wh = int(round(sw * k)), int(round(sh * k))
    u = ww / REF_W  # style unit
    img = src.resize((ww, wh), Image.LANCZOS) if k != 1.0 else src.copy()

    img = apply_blur_regions(img, screen.get("blur_regions"), k)

    steps_raw = screen.get("steps") or []
    steps = []
    for i, st in enumerate(steps_raw):
        if "n" not in st:
            counter["n"] += 1
            dn = counter["n"]
        else:
            dn = int(st["n"])
            counter["n"] = max(counter["n"], dn)
        steps.append(StepGeo(st, i, k, u, dn))

    # spotlight
    spot = screen.get("spotlight")
    if spot is None:
        spot = any(bool(s.raw.get("spotlight")) for s in steps) or preset == "modern" and screen.get("spotlight_default", False)
    if spot and steps:
        targets = [("box", s.box) if s.box else ("circle", (s.cx, s.cy, s.radius)) for s in steps]
        strength = float(screen.get("spotlight_strength", 0.46))
        img.alpha_composite(spotlight_layer(img.size, (0, 0, ww, wh), targets, strength=strength, feather=14 * u))

    clean_for_loupe = img.copy()

    layer = Image.new("RGBA", (ww * SS, wh * SS), (0, 0, 0, 0))

    # loupe geometry first so labels avoid it
    loupe = loupe_config(screen.get("loupe"), k, u)
    loupe_center = None
    loupe_target = None
    loupe_step = None
    if loupe:
        if loupe["target"]:
            loupe_target = (float(loupe["target"][0]) * k, float(loupe["target"][1]) * k)
        else:
            if loupe["step"] is not None:
                loupe_step = next((s for s in steps if s.n == int(loupe["step"])), None)
            if loupe_step is None and steps:
                # default: the smallest tap target (circle or small box); ties go to the first step
                loupe_step = min(steps, key=lambda s: (s.radius, s.n))
            if loupe_step is None:
                raise SystemExit("loupe needs a target or at least one step.")
            loupe_target = (loupe_step.cx, loupe_step.cy)

    # highlights
    for s in steps:
        draw_highlight(layer, s.cx, s.cy, s.radius, s.box, preset, accent)

    all_targets = [s.target_box(12 * u) for s in steps]
    margin = 22 * u

    # measure pills
    for s in steps:
        lines = wrap_japanese_label(s.label) if s.label else [""]
        base = 42 if preset == "minimal" else 48
        fsize = float(s.font_size) * u if s.font_size else base * u
        bstr = step_badge_text(s.n, badge_style) if s.show_badge else ""
        s.metrics = measure_step_pill(lines, fsize, s.show_badge and bool(s.label or True), bstr, ww - 2 * margin - 8 * u)
        s.has_label = bool(s.label) or s.show_badge

    placed = []
    label_infos = []

    def place_all(obstacles):
        placed.clear()
        label_infos.clear()
        for s in steps:
            if not s.has_label:
                continue
            avoid = [t for t, o in zip(all_targets, steps) if o is not s]
            lx, ly, d = place_label(
                s, s.metrics, (margin, margin, ww - margin, wh - margin), avoid, placed, obstacles, u,
                prefer_vertical=wh >= ww,
            )
            pill = [lx - s.metrics["pw"] / 2, ly - s.metrics["ph"] / 2, lx + s.metrics["pw"] / 2, ly + s.metrics["ph"] / 2]
            placed.append(pill)
            label_infos.append((s, lx, ly, pill))

    # labels first, then the loupe where it does not cover labels or targets
    place_all([])

    if loupe:
        R = loupe["radius"]
        pos = loupe["pos"]
        if isinstance(pos, (list, tuple)) and len(pos) == 2:
            loupe_center = (float(pos[0]) * k, float(pos[1]) * k)
        else:
            tx, ty = loupe_target
            best = None
            base_dist = R + 110 * u
            for deg in range(0, 360, 10):
                a = math.radians(deg)
                for dd in (base_dist, base_dist + 70 * u, base_dist + 140 * u, base_dist + 230 * u, base_dist + 340 * u):
                    cx, cy = tx + math.cos(a) * dd, ty + math.sin(a) * dd
                    if cx - R < margin or cy - R < margin or cx + R > ww - margin or cy + R > wh - margin:
                        continue
                    lb = circle_box(cx, cy, R + 12 * u)
                    score = 0.0
                    for t in all_targets:
                        score += rect_overlap_area(lb, t) * 100
                    for p in placed:
                        score += rect_overlap_area(lb, expand(p, 10 * u)) * 100
                    score += math.hypot(cx - tx, cy - ty) * 0.25
                    # the connector should not run through a label: sample points along it
                    for p in placed:
                        for f in (0.2, 0.35, 0.5, 0.65, 0.8):
                            qx, qy = cx + (tx - cx) * f, cy + (ty - cy) * f
                            if p[0] - 6 * u <= qx <= p[2] + 6 * u and p[1] - 6 * u <= qy <= p[3] + 6 * u:
                                score += 4000 * u * u
                    if best is None or score < best[0]:
                        best = (score, cx, cy)
            if best is None:
                loupe_center = (min(max(tx, R + margin), ww - R - margin), min(max(ty + base_dist, R + margin), wh - R - margin))
            else:
                loupe_center = (best[1], best[2])

    # arrows (under pills)
    for s, lx, ly, pill in label_infos:
        if not s.arrow:
            continue
        start = rect_edge_point_toward(pill, s.cx, s.cy)
        # move start slightly away from pill edge
        dx, dy = s.cx - start[0], s.cy - start[1]
        L = math.hypot(dx, dy) or 1
        start = (start[0] + dx / L * 8 * u, start[1] + dy / L * 8 * u)
        tip = s.edge_point_toward(lx, ly, 20 * u)
        acol = accent if preset != "modern" else WHITE
        draw_arrow(layer, start, tip, color=acol, width=12 * u, head_len=38 * u, head_w=42 * u)

    for s, lx, ly, pill in label_infos:
        draw_step_pill(layer, lx, ly, s.metrics, preset, accent, s.show_badge)

    if loupe:
        draw_loupe(layer, clean_for_loupe, loupe_center, loupe["radius"], loupe_target, loupe["scale"], accent, preset, u)

    img.alpha_composite(layer.resize((ww, wh), Image.LANCZOS))
    return {"image": img, "k": k, "u": u, "w": ww, "h": wh}


# ---------------------------------------------------------------- cards / headers

def draw_header(canvas_ss, x_center, top, width, kicker, title, subtitle, accent, u, align="center"):
    """Draw kicker pill + title (+subtitle) on a supersampled canvas. Returns bottom y (1x)."""
    d = ImageDraw.Draw(canvas_ss)
    y = top
    if kicker:
        kf = font(30 * u * SS)
        tw, th, bb = text_size(d, kicker, kf)
        padx, pady = 22 * u * SS, 10 * u * SS
        pw, ph = tw + padx * 2, th + pady * 2
        if align == "center":
            x0 = x_center * SS - pw / 2
        else:
            x0 = x_center * SS
        y0 = y * SS
        d.rounded_rectangle([x0, y0, x0 + pw, y0 + ph], radius=ph / 2, fill=accent)
        d.text((x0 + padx - bb[0], y0 + pady - bb[1]), kicker, font=kf, fill=WHITE)
        y += ph / SS + 22 * u
    if title:
        lines = wrap_title(title, 18)
        size = 64 * u
        tf = font(size * SS)
        while max(text_size(d, ln, tf)[0] for ln in lines) > width * SS and size > 34 * u:
            size -= 2 * u
            tf = font(size * SS)
        for ln in lines:
            tw, th, bb = text_size(d, ln, tf)
            tx = x_center * SS - tw / 2 if align == "center" else x_center * SS
            d.text((tx - bb[0], y * SS - bb[1]), ln, font=tf, fill=WHITE)
            y += th / SS + 18 * u
        y -= 18 * u
    if subtitle:
        sf = font(36 * u * SS)
        tw, th, bb = text_size(d, subtitle, sf)
        y += 18 * u
        tx = x_center * SS - tw / 2 if align == "center" else x_center * SS
        d.text((tx - bb[0], y * SS - bb[1]), subtitle, font=sf, fill=(200, 204, 214, 255))
        y += th / SS
    return y


def header_height(kicker, title, subtitle, u, width):
    tmp = Image.new("RGBA", (10, 10))
    return draw_header(tmp, 0, 0, width, kicker, title, subtitle, DEFAULT_ACCENT, u)


def paste_card(canvas, img, x, y, radius, shadow=True, border=(255, 255, 255, 46), border_w=2):
    w, h = img.size
    if shadow:
        rounded_shadow(canvas, [x, y + 10, x + w, y + h + 16], radius, blur=26, alpha=170, offset=(0, 6))
    if radius > 0:
        mask = rounded_mask((w, h), radius)
        canvas.paste(img, (int(round(x)), int(round(y))), mask)
    else:
        canvas.paste(img, (int(round(x)), int(round(y))))
    if border:
        ov = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        S = SS
        big = Image.new("RGBA", (canvas.width * S, canvas.height * S), (0, 0, 0, 0))
        bd = ImageDraw.Draw(big)
        bd.rounded_rectangle([x * S, y * S, (x + w) * S, (y + h) * S], radius=radius * S, outline=border, width=max(1, int(border_w * S)))
        canvas.alpha_composite(big.resize(canvas.size, Image.LANCZOS))


def draw_connector_arrow(canvas, x0, x1, cy, accent, u):
    big = Image.new("RGBA", (canvas.width * SS, canvas.height * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    S = SS
    shaft_w = 10 * u * S
    head_len = 26 * u * S
    head_w = 40 * u * S
    ax0, ax1, ay = x0 * S, x1 * S, cy * S
    col = (235, 238, 245, 255)
    d.line([(ax0, ay), (ax1 - head_len * 0.8, ay)], fill=col, width=int(shaft_w))
    d.polygon([(ax1, ay), (ax1 - head_len, ay - head_w / 2), (ax1 - head_len, ay + head_w / 2)], fill=col)
    canvas.alpha_composite(big.resize(canvas.size, Image.LANCZOS))


def draw_caption(canvas, cx, top, text, u, max_w, accent, n=None, badge_style="number"):
    if not text:
        return 0
    big = Image.new("RGBA", (canvas.width * SS, canvas.height * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    lines = wrap_japanese_label(text, 14, 16)
    size = 38 * u
    f = font(size * SS)
    while max(text_size(d, ln, f)[0] for ln in lines) > max_w * SS and size > 22 * u:
        size -= 1 * u
        f = font(size * SS)
    y = top
    for ln in lines:
        tw, th, bb = text_size(d, ln, f)
        d.text((cx * SS - tw / 2 - bb[0], y * SS - bb[1]), ln, font=f, fill=(240, 242, 248, 255))
        y += th / SS + 12 * u
    canvas.alpha_composite(big.resize(canvas.size, Image.LANCZOS))
    return y - top


def caption_height(text, u):
    if not text:
        return 0
    lines = wrap_japanese_label(text, 14, 16)
    return len(lines) * 38 * u * 1.25 + 10 * u


# ---------------------------------------------------------------- modes

def screen_list(plan, plan_dir):
    screens = plan.get("screens")
    if screens is None:
        screens = [{
            "image": plan.get("image"),
            "steps": plan.get("steps", []),
            "spotlight": plan.get("spotlight"),
            "spotlight_strength": plan.get("spotlight_strength", 0.46),
            "blur_regions": plan.get("blur_regions", []),
            "loupe": plan.get("loupe"),
            "caption": plan.get("caption"),
        }]
    out = []
    for s in screens:
        s = dict(s)
        p = s.get("image")
        if not p:
            raise SystemExit("Each screen needs an \"image\" path.")
        if not os.path.isabs(p):
            p = os.path.join(plan_dir, p)
        s["_path"] = p
        # inherit top-level blur if screen has none
        out.append(s)
    return out


def style_from_plan(plan):
    return {
        "preset": resolve_preset(plan.get("preset")),
        "accent": hex_rgba(plan.get("accent") or "#FF3B30", 255),
        "background": hex_rgb(plan.get("background") or "#0b0b0f"),
        "badge_style": plan.get("badge_style", "number"),
        "upscale": plan.get("upscale", True),
    }


def render_single(plan, plan_dir, out_path):
    style = style_from_plan(plan)
    screens = screen_list(plan, plan_dir)
    scr = screens[0]
    res = render_screen(scr["_path"], scr, style, {"n": 0})
    img = res["image"]
    title, subtitle, kicker = plan.get("title"), plan.get("subtitle"), plan.get("kicker")
    framing = plan.get("framing")
    if not framing:
        if title or subtitle or kicker:
            framing = "header"
        elif style["preset"] == "modern":
            framing = "card"
        else:
            framing = "original"
    if framing == "original":
        final = img
    else:
        ww, wh = img.size
        u = ww / REF_W
        pad = int(round(56 * u))
        card = style["preset"] == "modern" or framing == "card" or plan.get("rounded", False)
        radius = int(round(ww * 0.045)) if card else 0
        head_h = 0
        if framing == "header":
            head_h = header_height(kicker, title, subtitle, u, ww) + 44 * u
        cw = ww + pad * 2
        ch = int(round(head_h + wh + pad * (2 if framing != "header" else 1) + (pad * 0.4 if framing == "header" else 0)))
        if framing == "header":
            top = int(round(head_h))
            ch = int(round(top + wh + pad))
        else:
            top = pad
        canvas = make_gradient_bg(cw, ch, style["background"]).convert("RGBA")
        if framing == "header":
            big = Image.new("RGBA", (cw * SS, ch * SS), (0, 0, 0, 0))
            draw_header(big, cw / 2, pad * 0.8, ww, kicker, title, subtitle, style["accent"], u)
            canvas.alpha_composite(big.resize((cw, ch), Image.LANCZOS))
        paste_card(canvas, img, pad, top, radius, shadow=card or True,
                   border=(255, 255, 255, 50) if card else (255, 255, 255, 28))
        final = canvas
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    final.convert("RGB").save(out_path, "PNG")
    return [out_path]


def render_individual(plan, plan_dir, out_dir, screens, style):
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    counter = {"n": 0}
    for i, scr in enumerate(screens):
        res = render_screen(scr["_path"], scr, style, counter)
        img = res["image"]
        ww, wh = img.size
        u = ww / REF_W
        cap = scr.get("caption")
        card = style["preset"] == "modern"
        if cap or card:
            pad = int(round(48 * u))
            cap_h = caption_height(cap, u)
            cw, ch = ww + pad * 2, int(round(wh + pad * 2 + (cap_h + 24 * u if cap else 0)))
            canvas = make_gradient_bg(cw, ch, style["background"]).convert("RGBA")
            radius = int(round(ww * 0.045)) if card else 0
            paste_card(canvas, img, pad, pad, radius, border=(255, 255, 255, 50) if card else (255, 255, 255, 28))
            if cap:
                draw_caption(canvas, cw / 2, pad + wh + 30 * u, cap, u, ww, style["accent"])
            img = canvas
        p = os.path.join(out_dir, f"step_{i + 1:02d}.png")
        img.convert("RGB").save(p, "PNG")
        paths.append(p)
    return paths


def render_sheet(plan, plan_dir, out_path, screens, style):
    n = len(screens)
    if not 2 <= n <= 4:
        raise SystemExit("Sheet mode needs 2-4 screenshots.")
    layout = plan.get("layout") or "row"
    counter = {"n": 0}
    rendered = [render_screen(s["_path"], s, style, counter) for s in screens]
    preset = style["preset"]
    accent = style["accent"]
    title, subtitle, kicker = plan.get("title"), plan.get("subtitle"), plan.get("kicker")
    footer = plan.get("footer")

    panel_h = int(plan.get("panel_height") or 1440)
    panels = []
    for r in rendered:
        sc = panel_h / r["h"]
        pw = int(round(r["w"] * sc))
        panels.append(r["image"].resize((pw, panel_h), Image.LANCZOS))
    pw = max(p.width for p in panels)
    u = pw / REF_W * 1.35  # header/caption sizes relative to panel width, slightly larger for sheets
    margin = int(round(64 * u))
    card = preset == "modern" or bool(plan.get("rounded"))
    radius = int(round(pw * 0.045)) if card else int(round(pw * 0.02))

    captions = [s.get("caption") for s in screens]
    show_caps = any(captions)
    cap_h = max((caption_height(c, u) for c in captions if c), default=0)

    if layout == "grid2x2":
        cols, rows = 2, 2
        gap_x, gap_y = int(round(70 * u)), int(round(60 * u))
    else:
        cols, rows = n, 1
        gap_x, gap_y = int(round(110 * u)), 0

    head_h = 0
    grid_w = cols * pw + (cols - 1) * gap_x
    cw = grid_w + margin * 2
    if title or subtitle or kicker:
        head_h = header_height(kicker, title, subtitle, u, grid_w) + 56 * u
    else:
        head_h = margin
    foot_h = int(round(70 * u)) if footer else 0
    cell_h = panel_h + (int(round(cap_h + 30 * u)) if show_caps else 0)
    ch = int(round(head_h + rows * cell_h + (rows - 1) * gap_y + margin + foot_h))

    canvas = make_gradient_bg(cw, ch, style["background"]).convert("RGBA")
    if title or subtitle or kicker:
        big = Image.new("RGBA", (cw * SS, ch * SS), (0, 0, 0, 0))
        draw_header(big, cw / 2, margin * 0.75, grid_w, kicker, title, subtitle, accent, u)
        canvas.alpha_composite(big.resize((cw, ch), Image.LANCZOS))

    positions = []
    for i, p in enumerate(panels):
        c, r = i % cols, i // cols
        x = margin + c * (pw + gap_x) + (pw - p.width) / 2
        y = head_h + r * (cell_h + gap_y)
        positions.append((x, y))
        paste_card(canvas, p, x, y, radius, border=(255, 255, 255, 50) if card else (255, 255, 255, 30))
        if captions[i]:
            draw_caption(canvas, x + p.width / 2, y + panel_h + 28 * u, captions[i], u, pw, accent)

    if layout != "grid2x2" and plan.get("connectors", True):
        for i in range(n - 1):
            x_end_prev = positions[i][0] + panels[i].width
            x_start_next = positions[i + 1][0]
            g0, g1 = x_end_prev + 22 * u, x_start_next - 22 * u
            if g1 - g0 > 30 * u:
                draw_connector_arrow(canvas, g0, g1, positions[i][1] + panel_h / 2, accent, u)

    if footer:
        big = Image.new("RGBA", (cw * SS, ch * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(big)
        ff = font(32 * u * SS)
        tw, th, bb = text_size(d, footer, ff)
        fy = ch - margin * 0.55 - th
        d.text((cw * SS / 2 - tw / 2 - bb[0], fy * SS - bb[1]), footer, font=ff, fill=(170, 176, 190, 255))
        canvas.alpha_composite(big.resize((cw, ch), Image.LANCZOS))

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    canvas.convert("RGB").save(out_path, "PNG")
    return out_path


def render_plan(plan_path, out_path=None, out_dir=None):
    with open(plan_path, encoding="utf-8") as f:
        plan = json.load(f)
    plan_dir = os.path.dirname(os.path.abspath(plan_path))
    mode = plan.get("mode", "single")
    style = style_from_plan(plan)
    outputs = []
    if mode == "single":
        if not out_path:
            raise SystemExit("--out is required for single mode.")
        outputs += render_single(plan, plan_dir, out_path)
    elif mode in ("sheet", "carousel", "both"):
        screens = screen_list(plan, plan_dir)
        if mode in ("sheet", "both"):
            if not out_path:
                raise SystemExit("--out is required for sheet/both mode.")
            outputs.append(render_sheet(plan, plan_dir, out_path, screens, style))
        if mode in ("carousel", "both"):
            d = out_dir or (os.path.join(os.path.dirname(os.path.abspath(out_path)), "steps") if out_path else None)
            if not d:
                raise SystemExit("--out-dir is required for carousel mode.")
            outputs += render_individual(plan, plan_dir, d, screens, style)
    else:
        raise SystemExit(f"Unknown mode: {mode}")
    for p in outputs:
        im = Image.open(p)
        print(f"saved {p} ({im.width}x{im.height})")
    return outputs


# ---------------------------------------------------------------- probe / grid

def aspect_ratio_text(w, h):
    f = Fraction(w, h).limit_denominator(40)
    return f"{f.numerator}:{f.denominator}"


def probe(path):
    im = ImageOps.exif_transpose(Image.open(path))
    w, h = im.size
    info = {
        "path": path,
        "width": w,
        "height": h,
        "aspect_ratio": aspect_ratio_text(w, h),
        "aspect_ratio_decimal": round(w / h, 4),
        "orientation": "portrait" if h > w else ("landscape" if w > h else "square"),
        "format": Image.open(path).format,
        "mode": im.mode,
    }
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return info


def draw_grid(im, step=50):
    im = im.convert("RGB")
    d = ImageDraw.Draw(im)
    w, h = im.size
    f = font(max(12, int(w / 50)))
    minor = max(1, step // 2)
    for x in range(0, w, minor):
        if x % step:
            col = (120, 120, 120)
        else:
            col = (255, 80, 80) if x % (step * 2) == 0 else (230, 200, 60)
        d.line([(x, 0), (x, h)], fill=col, width=1)
    for y in range(0, h, minor):
        if y % step:
            col = (120, 120, 120)
        else:
            col = (255, 80, 80) if y % (step * 2) == 0 else (230, 200, 60)
        d.line([(0, y), (w, y)], fill=col, width=1)
    lab = step * 2
    for x in range(0, w, lab):
        tw, th, _ = text_size(d, str(x), f)
        for yy in (2, h // 2):
            d.rectangle([x + 2, yy, x + tw + 8, yy + th + 8], fill=(0, 0, 0))
            d.text((x + 4, yy + 2), str(x), font=f, fill=(255, 255, 0))
    for y in range(0, h, lab):
        tw, th, _ = text_size(d, str(y), f)
        for xx in (2, w // 2):
            d.rectangle([xx, y + 2, xx + tw + 8, y + th + 8], fill=(0, 0, 0))
            d.text((xx + 3, y + 3), str(y), font=f, fill=(0, 255, 255))
    return im


# ---------------------------------------------------------------- video (screen recording) helpers

def _run_json(cmd):
    try:
        out = subprocess.check_output(cmd, stderr=subprocess.PIPE, text=True)
    except FileNotFoundError:
        raise SystemExit(f"{cmd[0]} is not installed.")
    except subprocess.CalledProcessError as e:
        raise SystemExit(f"{cmd[0]} failed: {(e.stderr or '').strip()}")
    return json.loads(out or "{}")


def _rate(s):
    try:
        num, den = str(s or "0/0").split("/")
        den = float(den)
        return float(num) / den if den else 0.0
    except Exception:
        return 0.0


def video_info(path):
    if not os.path.exists(path):
        raise SystemExit(f"video not found: {path}")
    data = _run_json([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries",
        "stream=width,height,avg_frame_rate,r_frame_rate,duration,nb_frames:stream_tags=rotate:stream_side_data=rotation:format=duration",
        "-of", "json", path,
    ])
    streams = data.get("streams") or []
    if not streams:
        raise SystemExit(f"no video stream found: {path}")
    st = streams[0]
    rotation = 0
    for sd in st.get("side_data_list") or []:
        if "rotation" in sd:
            try:
                rotation = int(round(float(sd["rotation"])))
            except Exception:
                pass
    if not rotation:
        try:
            rotation = int(round(float((st.get("tags") or {}).get("rotate", 0))))
        except Exception:
            rotation = 0
    rotation = rotation % 360
    w, h = int(st.get("width") or 0), int(st.get("height") or 0)
    if rotation in (90, 270):
        w, h = h, w  # report the displayed size (ffmpeg autorotates on decode)
    duration = 0.0
    for cand in (st.get("duration"), (data.get("format") or {}).get("duration")):
        try:
            duration = float(cand)
            if duration > 0:
                break
        except Exception:
            continue
    fps = _rate(st.get("avg_frame_rate")) or _rate(st.get("r_frame_rate"))
    return {
        "path": path,
        "width": w,
        "height": h,
        "duration": round(duration, 3),
        "avg_fps": round(fps, 3),
        "rotation": rotation,
        "aspect_ratio": aspect_ratio_text(w, h) if w and h else None,
        "orientation": "portrait" if h > w else ("landscape" if w > h else "square"),
    }


def probe_video(path):
    info = video_info(path)
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return info


def _fmt_t(t):
    return f"{t:.2f}"


def extract_one_frame(video, t, out_path):
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-ss", f"{t:.3f}", "-i", video,
        "-map", "0:v:0", "-frames:v", "1", "-an",
        out_path,
    ]
    try:
        subprocess.run(cmd, check=True, stderr=subprocess.PIPE, text=True)
    except FileNotFoundError:
        raise SystemExit("ffmpeg is not installed.")
    except subprocess.CalledProcessError as e:
        raise SystemExit(f"ffmpeg failed at {t:.2f}s: {(e.stderr or '').strip()}")
    if not os.path.exists(out_path) or os.path.getsize(out_path) == 0:
        raise SystemExit(f"no frame could be extracted at {t:.2f}s")


def extract_frames(video, out_dir, every=None, times=None, grid=False, grid_step=50):
    if not out_dir:
        raise SystemExit("--out-dir is required with --extract-frames")
    if every is not None and times:
        raise SystemExit("use either --every or --times, not both")
    info = video_info(video)
    duration = info["duration"]
    items = []
    if times:
        stamps = []
        for part in str(times).replace(";", ",").split(","):
            part = part.strip().rstrip("s")
            if not part:
                continue
            try:
                stamps.append(float(part))
            except ValueError:
                raise SystemExit(f"invalid timestamp: {part}")
        if not stamps:
            raise SystemExit("--times needs at least one timestamp")
        for i, t in enumerate(stamps, 1):
            items.append((f"step_{i:02d}_t{_fmt_t(t)}s.png", t))
    else:
        step = 0.5 if every is None else float(every)
        if step <= 0:
            raise SystemExit("--every must be greater than 0")
        t = step
        i = 1
        limit = duration if duration > 0 else step
        while t < limit - 1e-6:
            items.append((f"frame_{i:03d}_t{_fmt_t(t)}s.png", t))
            i += 1
            t = round(t + step, 6)
        if not items:
            items.append((f"frame_001_t{_fmt_t(0.0)}s.png", 0.0))
    os.makedirs(out_dir, exist_ok=True)
    frames = []
    for name, t in items:
        if t < 0:
            raise SystemExit(f"timestamp must be >= 0: {t}")
        seek = t
        if duration > 0 and t >= duration:
            seek = max(0.0, duration - 0.05)  # clamp past-the-end requests to the last frame
        out_path = os.path.join(out_dir, name)
        extract_one_frame(video, seek, out_path)
        im = Image.open(out_path)
        im = ImageOps.exif_transpose(im).convert("RGB")
        if grid:
            im = draw_grid(im, max(4, grid_step))
        im.save(out_path, "PNG")
        frames.append({
            "file": out_path,
            "time": round(t, 3),
            "width": im.width,
            "height": im.height,
            "grid": bool(grid),
        })
    result = {
        "video": video,
        "mode": "times" if times else "every",
        "count": len(frames),
        "frames": frames,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def main():
    ap = argparse.ArgumentParser(description="Add an operation guide to screenshots.")
    ap.add_argument("--probe", metavar="IMAGE", help="print image size and aspect ratio")
    ap.add_argument("--grid", metavar="IMAGE", nargs="?", const="__overlay__",
                    help="save a coordinate grid overlay of IMAGE; with --extract-frames, "
                         "use --grid without a value to overlay the grid on each extracted frame")
    ap.add_argument("--grid-step", type=int, default=50)
    ap.add_argument("--probe-video", metavar="VIDEO", help="print video size, duration, fps, rotation")
    ap.add_argument("--extract-frames", metavar="VIDEO", help="extract PNG frames from a screen recording")
    ap.add_argument("--every", type=float, help="with --extract-frames: overview frames every N seconds (default 0.5)")
    ap.add_argument("--times", help="with --extract-frames: comma-separated timestamps, e.g. 3.95,6.45,9.45")
    ap.add_argument("--plan", help="plan JSON")
    ap.add_argument("--out", help="output PNG (single image or combined sheet)")
    ap.add_argument("--out-dir", help="output folder for individual numbered PNGs (carousel/both), "
                                     "or for frames extracted with --extract-frames")
    a = ap.parse_args()
    if a.probe:
        probe(a.probe)
        return
    if a.probe_video:
        probe_video(a.probe_video)
        return
    if a.extract_frames:
        extract_frames(
            a.extract_frames, a.out_dir,
            every=a.every, times=a.times,
            grid=(a.grid == "__overlay__"),
            grid_step=a.grid_step,
        )
        return
    if a.grid:
        if a.grid == "__overlay__":
            raise SystemExit("--grid needs an image path (or use it together with --extract-frames)")
        if not a.out:
            raise SystemExit("--out is required with --grid")
        im = draw_grid(load_image(a.grid), max(4, a.grid_step))
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        im.save(a.out, "PNG")
        print(f"saved {a.out} ({im.width}x{im.height})")
        return
    if a.plan:
        render_plan(a.plan, a.out, a.out_dir)
        return
    ap.print_help()
    sys.exit(1)


if __name__ == "__main__":
    main()
