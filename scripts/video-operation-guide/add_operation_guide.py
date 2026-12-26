#!/usr/bin/env python3
"""Add a clear step-by-step operation guide to a screen recording.

Usage:
  python3 add_operation_guide.py --input raw.mp4 --plan plan.json --out guide.mp4
  python3 add_operation_guide.py --input raw.mp4 --plan plan.json --out guide.mp4 --verify-dir verify/
  python3 add_operation_guide.py --input raw.mp4 --plan plan.json --verify-dir verify/ --verify-only
  python3 add_operation_guide.py --input raw.mp4 --probe
  python3 add_operation_guide.py --input raw.mp4 --extract-frames DIR [--every 0.5 | --times 1.2,3.4] [--grid] [--grid-step 50]
  python3 add_operation_guide.py --input raw.mp4 --map-point 413,1006 [--framing max]

Presets:
  clear   - Bold red highlight, arrow, red pill with white step badge (default)
  modern  - Rounded screen card, spotlight dim, navy pill with accent step badge
  minimal - Slim highlight, compact dark translucent pill with step badge

Japanese text is drawn with Pillow and Noto Sans CJK JP Bold.
Highlights never blink: the frame, arrow, and label stay visible for the whole pause.
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from fractions import Fraction

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

WHITE = (255, 255, 255, 255)
BLACK = (0, 0, 0, 255)
DARK_OUTLINE = (16, 16, 22, 255)
DEFAULT_ACCENT = (255, 59, 48, 255)
NAVY_PILL = (20, 25, 38, 242)
MINIMAL_PILL = (14, 16, 22, 215)
RESULT_GREEN = (34, 197, 94, 255)
SS = 2  # 2x supersampling for crisp edges


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw)


def probe(path):
    out = run([
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path
    ]).stdout
    info = json.loads(out)
    v = next(s for s in info["streams"] if s.get("codec_type") == "video")
    a = next((s for s in info["streams"] if s.get("codec_type") == "audio"), None)
    w, h = int(v["width"]), int(v["height"])
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = int(sd["rotation"])
    tag_rot = (v.get("tags") or {}).get("rotate")
    if tag_rot:
        rot = int(tag_rot)
    if abs(rot) % 180 == 90:
        w, h = h, w
    dur = float(v.get("duration") or info["format"].get("duration") or 0)
    fps = v.get("avg_frame_rate") or v.get("r_frame_rate") or "30/1"
    try:
        fps_f = float(Fraction(fps))
    except Exception:
        fps_f = 30.0
    return {
        "width": w,
        "height": h,
        "duration": dur,
        "avg_fps": round(fps_f, 3),
        "codec": v.get("codec_name"),
        "pix_fmt": v.get("pix_fmt"),
        "rotation": rot,
        "has_audio": a is not None,
        "audio_codec": a.get("codec_name") if a else None,
    }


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
    return ImageFont.truetype(FONT_PATH, max(10, int(round(size))), index=FONT_INDEX)


def hex_rgb(s, default=(11, 11, 15)):
    if not s:
        return default
    s = s.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def hex_rgba(s, alpha=255, default=DEFAULT_ACCENT):
    if not s:
        return default
    r, g, b = hex_rgb(s, default[:3])
    return (r, g, b, alpha)


def even(n):
    n = int(round(n))
    return n if n % 2 == 0 else n + 1


def ease_in_out_cubic(t):
    t = min(max(t, 0.0), 1.0)
    if t < 0.5:
        return 4 * t * t * t
    return 1 - ((-2 * t + 2) ** 3) / 2


def wrap_japanese_label(text, max_chars_per_line=12, hard_max=14):
    """Wrap label into at most 2 natural lines."""
    if not text:
        return [""]
    if "\n" in text:
        return [ln.strip() for ln in text.split("\n") if ln.strip()][:2]
    text = text.strip()
    if len(text) <= hard_max:
        return [text]
    # Preferred break points: after particles/quotes, or before を/に/で/へ/と
    target = max(6, min(max_chars_per_line, len(text) // 2 + 1))
    best_idx = None
    best_score = 999
    after_chars = set("のをにでへと、。」』)）")
    before_chars = set("を「『")
    for idx in range(5, len(text) - 3):
        left_len = idx
        right_len = len(text) - idx
        if left_len > hard_max or right_len > hard_max:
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
            best_score = score
            best_idx = idx
    if best_idx is None:
        best_idx = min(hard_max, len(text) // 2)
    return [text[:best_idx].strip(), text[best_idx:].strip()]


def step_badge_text(n, total, style="number"):
    circled = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
    if style == "circled" and 1 <= n <= len(circled):
        return circled[n - 1]
    if style == "progress" and total > 0:
        return f"{n}/{total}"
    return str(n)


def suggested_pause(label):
    n = len((label or "").replace(" ", "").replace("\n", ""))
    return round(min(3.2, max(2.0, 1.6 + n * 0.08)), 2)


def make_gradient_bg(w, h, base_rgb, subtle=False):
    if not subtle:
        return Image.new("RGB", (w, h), base_rgb)
    # Subtle vertical gradient: slightly lighter top (fast 1xH resize)
    strip = Image.new("RGB", (1, h), base_rgb)
    top_rgb = tuple(min(255, c + 14) for c in base_rgb)
    px = strip.load()
    for y in range(h):
        r_t = y / max(1, h - 1)
        px[0, y] = (
            int(top_rgb[0] * (1 - r_t) + base_rgb[0] * r_t),
            int(top_rgb[1] * (1 - r_t) + base_rgb[1] * r_t),
            int(top_rgb[2] * (1 - r_t) + base_rgb[2] * r_t),
        )
    return strip.resize((w, h), Image.NEAREST)


class Layout:
    """Computes screen placement, framing (max/card/header/original/crop), and coordinate transforms."""

    def __init__(self, sw, sh, framing, out_w, out_h, bg, preset="clear"):
        self.sw, self.sh = sw, sh
        self.framing = framing
        self.bg = bg
        self.preset = preset
        self.card_radius = 0
        self.header_h = 0

        if framing == "original":
            self.ow, self.oh = even(sw), even(sh)
            self.nw, self.nh = sw, sh
            self.ox = (self.ow - sw) / 2
            self.oy = (self.oh - sh) / 2
        elif framing == "crop":
            self.ow, self.oh = even(out_w), even(out_h)
            sc = max(self.ow / sw, self.oh / sh)
            self.nw = max(self.ow, even(sw * sc))
            self.nh = max(self.oh, even(sh * sc))
            self.ox = (self.ow - self.nw) / 2
            self.oy = (self.oh - self.nh) / 2
        elif framing in ("card", "header"):
            self.ow, self.oh = even(out_w), even(out_h)
            if framing == "header":
                self.header_h = int(self.oh * 0.115)
                avail_w = int(self.ow * 0.90)
                avail_h = int(self.oh - self.header_h - self.oh * 0.06)
                top_start = self.header_h + int(self.oh * 0.02)
            else:
                avail_w = int(self.ow * 0.88)
                avail_h = int(self.oh * 0.90)
                top_start = int(self.oh * 0.05)
            sc = min(avail_w / sw, avail_h / sh)
            self.nw = max(2, min(avail_w, even(sw * sc)))
            self.nh = max(2, min(avail_h, even(sh * sc)))
            self.ox = (self.ow - self.nw) / 2
            self.oy = top_start + (avail_h - self.nh) / 2
            self.card_radius = max(18, int(self.nw * 0.055))
        else:
            # max (default): fit without cropping
            self.framing = "max"
            self.ow, self.oh = even(out_w), even(out_h)
            sc = min(self.ow / sw, self.oh / sh)
            self.nw = max(2, min(self.ow, even(sw * sc)))
            self.nh = max(2, min(self.oh, even(sh * sc)))
            self.ox = (self.ow - self.nw) / 2
            self.oy = (self.oh - self.nh) / 2

        self.sx = self.nw / sw
        self.sy = self.nh / sh
        self.screen_rect = (
            int(round(self.ox)),
            int(round(self.oy)),
            int(round(self.ox + self.nw)),
            int(round(self.oy + self.nh)),
        )
        # Pre-render background canvas & card mask
        subtle_grad = framing in ("card", "header") or preset == "modern"
        self.bg_canvas = make_gradient_bg(self.ow, self.oh, self.bg, subtle=subtle_grad)
        self._card_mask = None
        self._card_frame_bg = None
        if self.card_radius > 0:
            self._prepare_card_assets()

    def _prepare_card_assets(self):
        # 2x supersampled rounded mask for crisp card corners
        mw, mh = int(self.nw) * SS, int(self.nh) * SS
        m = Image.new("L", (mw, mh), 0)
        md = ImageDraw.Draw(m)
        md.rounded_rectangle([0, 0, mw - 1, mh - 1], radius=self.card_radius * SS, fill=255)
        self._card_mask = m.resize((int(self.nw), int(self.nh)), Image.LANCZOS)

        # Pre-bake shadow + bezel onto background
        base = self.bg_canvas.convert("RGBA")
        x0, y0, x1, y1 = self.screen_rect
        # Soft drop shadow
        sh = Image.new("RGBA", (self.ow, self.oh), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        sd.rounded_rectangle([x0 - 4, y0 + 12, x1 + 4, y1 + 18], radius=self.card_radius + 4, fill=(0, 0, 0, 170))
        sh = sh.filter(ImageFilter.GaussianBlur(24))
        base.alpha_composite(sh)
        # Subtle thin bezel (#3a3c46)
        bd = ImageDraw.Draw(base)
        bezel = 9
        bd.rounded_rectangle(
            [x0 - bezel, y0 - bezel, x1 + bezel, y1 + bezel],
            radius=self.card_radius + bezel,
            fill=(58, 60, 70, 255),
            outline=(92, 96, 110, 200),
            width=2,
        )
        self._card_frame_bg = base.convert("RGB")

    def map_point(self, x, y, zoom_state=None):
        if zoom_state and zoom_state["scale"] > 1.001:
            crop_x, crop_y, crop_w, crop_h = zoom_state["crop"]
            nx = (x - crop_x) / crop_w
            ny = (y - crop_y) / crop_h
            return self.ox + nx * self.nw, self.oy + ny * self.nh
        return x * self.sx + self.ox, y * self.sy + self.oy

    def map_len(self, v, zoom_state=None):
        z = zoom_state["scale"] if (zoom_state and zoom_state["scale"] > 1.001) else 1.0
        return v * ((self.sx + self.sy) / 2) * z

    def map_box(self, box, zoom_state=None):
        x1, y1 = self.map_point(box[0], box[1], zoom_state)
        x2, y2 = self.map_point(box[2], box[3], zoom_state)
        return [x1, y1, x2, y2]

    def compute_zoom_state(self, scale, center_src_x, center_src_y):
        """Compute clamped source crop box for smooth zoom without clipping outside source."""
        scale = min(max(float(scale), 1.0), 1.4)
        if scale <= 1.001:
            return None
        crop_w = self.sw / scale
        crop_h = self.sh / scale
        cx = min(max(center_src_x, crop_w / 2), self.sw - crop_w / 2)
        cy = min(max(center_src_y, crop_h / 2), self.sh - crop_h / 2)
        crop_x = cx - crop_w / 2
        crop_y = cy - crop_h / 2
        return {"scale": scale, "crop": (crop_x, crop_y, crop_w, crop_h)}

    def place(self, frame, zoom_state=None):
        if frame.size != (self.sw, self.sh):
            frame = frame.resize((self.sw, self.sh), Image.LANCZOS)
        if zoom_state and zoom_state["scale"] > 1.001:
            cx, cy, cw, ch = zoom_state["crop"]
            cropped = frame.crop((cx, cy, cx + cw, cy + ch))
            scaled = cropped.resize((int(self.nw), int(self.nh)), Image.LANCZOS)
        else:
            scaled = frame.resize((int(self.nw), int(self.nh)), Image.LANCZOS)

        if self.card_radius > 0 and self._card_mask is not None:
            canvas = self._card_frame_bg.copy()
            canvas.paste(scaled, (int(round(self.ox)), int(round(self.oy))), self._card_mask)
            return canvas
        canvas = self.bg_canvas.copy()
        canvas.paste(scaled, (int(round(self.ox)), int(round(self.oy))))
        return canvas

    def safe_bounds(self, custom=None):
        """Return (left, top, right, bottom) safe bounds for text overlays in output pixels."""
        if custom:
            return (
                float(custom.get("left", 60)),
                float(custom.get("top", 180)),
                self.ow - float(custom.get("right", 150)),
                self.oh - float(custom.get("bottom", 380)),
            )
        if self.oh > self.ow:  # portrait (e.g. 1080x1920)
            sx = self.ow / 1080.0
            sy = self.oh / 1920.0
            top = max(180 * sy, self.header_h + 24)
            return (60 * sx, top, self.ow - 150 * sx, self.oh - 380 * sy)
        # landscape / square: 5% margins
        return (self.ow * 0.05, max(self.oh * 0.05, self.header_h + 20), self.ow * 0.95, self.oh * 0.95)


def apply_blur_regions(frame, regions, t_sec):
    """Apply Gaussian blur to sensitive regions on a source-resolution RGB frame."""
    if not regions:
        return frame
    active = []
    for r in regions:
        s = float(r.get("start_sec", 0.0))
        e = float(r.get("end_sec", 1e9))
        if s - 1e-4 <= t_sec <= e + 1e-4:
            active.append(r)
    if not active:
        return frame
    out = frame.copy()
    w, h = out.size
    for r in active:
        box = r.get("box")
        if not box or len(box) != 4:
            continue
        x0 = max(0, min(w, int(round(box[0]))))
        y0 = max(0, min(h, int(round(box[1]))))
        x1 = max(0, min(w, int(round(box[2]))))
        y1 = max(0, min(h, int(round(box[3]))))
        if x1 <= x0 + 2 or y1 <= y0 + 2:
            continue
        rad = float(r.get("radius", 18))
        patch = out.crop((x0, y0, x1, y1)).filter(ImageFilter.GaussianBlur(rad))
        out.paste(patch, (x0, y0))
    return out


def decode_cfr(src, fps, work):
    os.makedirs(work, exist_ok=True)
    pattern = os.path.join(work, "f_%06d.png")
    run([
        "ffmpeg", "-v", "error", "-y", "-i", src,
        "-vf", f"fps={fps}", "-vsync", "cfr", pattern,
    ])
    files = sorted(
        os.path.join(work, n) for n in os.listdir(work) if n.startswith("f_") and n.endswith(".png")
    )
    if not files:
        raise SystemExit("No frames decoded from input.")
    return files


def text_size(draw, text, fnt):
    bb = draw.textbbox((0, 0), text, font=fnt)
    return bb[2] - bb[0], bb[3] - bb[1], bb


def rounded_shadow(base, box, radius, blur=14, alpha=150, offset=(0, 6)):
    sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(sh)
    d.rounded_rectangle(box, radius=radius, fill=(0, 0, 0, alpha))
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    if offset != (0, 0):
        shifted = Image.new("RGBA", base.size, (0, 0, 0, 0))
        shifted.paste(sh, (int(round(offset[0])), int(round(offset[1]))), sh)
        sh = shifted
    base.alpha_composite(sh)


def rect_overlap_area(a, b):
    x0 = max(a[0], b[0])
    y0 = max(a[1], b[1])
    x1 = min(a[2], b[2])
    y1 = min(a[3], b[3])
    if x1 <= x0 or y1 <= y0:
        return 0.0
    return (x1 - x0) * (y1 - y0)


def measure_step_pill(lines, fsize_px, show_badge, badge_str, max_w_px):
    """Measure pill dimensions in output pixels (not supersampled), shrinking font down to 40px if needed."""
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    size = float(fsize_px)
    min_size = 38.0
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
                "size": size,
                "pw": pw,
                "ph": ph,
                "padx": padx,
                "pady": pady,
                "badge_d": badge_d,
                "badge_gap": badge_gap,
                "line_h": line_h,
                "line_gap": line_gap,
                "max_tw": max_tw,
                "text_block_h": text_block_h,
                "lines": lines,
                "badge_str": badge_str,
            }
        size -= 2.0


def draw_step_pill(layer, cx, cy, metrics, preset, accent, show_badge):
    """Draw step pill (with optional circular step badge and 1-2 lines of text) on 2x supersampled layer."""
    S = SS
    pw = metrics["pw"] * S
    ph = metrics["ph"] * S
    x0 = cx * S - pw / 2
    y0 = cy * S - ph / 2
    x1 = x0 + pw
    y1 = y0 + ph

    is_multiline = len(metrics["lines"]) > 1
    rad = (28 * S) if is_multiline else (ph / 2)

    if preset == "modern":
        fill = NAVY_PILL
        border = WHITE
        border_w = 3 * S
        badge_bg = accent
        badge_fg = WHITE
        text_fg = WHITE
    elif preset == "minimal":
        fill = MINIMAL_PILL
        border = (255, 255, 255, 165)
        border_w = 2 * S
        badge_bg = accent
        badge_fg = WHITE
        text_fg = WHITE
    else:  # clear
        fill = (accent[0], accent[1], accent[2], 246)
        border = WHITE
        border_w = 4 * S
        badge_bg = WHITE
        badge_fg = accent
        text_fg = WHITE

    rounded_shadow(layer, [x0, y0, x1, y1], rad, blur=13 * S // 2, alpha=145, offset=(0, 6 * S))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle([x0, y0, x1, y1], radius=rad, fill=fill, outline=border, width=border_w)

    cursor_x = x0 + metrics["padx"] * S
    mid_y = (y0 + y1) / 2

    if show_badge and metrics["badge_d"] > 0:
        bd = metrics["badge_d"] * S
        bx0 = cursor_x
        by0 = mid_y - bd / 2
        bx1 = bx0 + bd
        by1 = by0 + bd
        d.ellipse([bx0, by0, bx1, by1], fill=badge_bg)
        bstr = metrics["badge_str"]
        bf_scale = 0.62 if len(bstr) == 1 else 0.44
        bfnt = font(bd * bf_scale)
        bw, bh, bbb = text_size(d, bstr, bfnt)
        btx = (bx0 + bx1) / 2 - bw / 2 - bbb[0]
        bty = (by0 + by1) / 2 - bh / 2 - bbb[1]
        d.text((btx, bty), bstr, font=bfnt, fill=badge_fg)
        cursor_x += bd + metrics["badge_gap"] * S

    fnt = font(metrics["size"] * S)
    line_h = metrics["line_h"] * S
    line_gap = metrics["line_gap"] * S
    total_th = metrics["text_block_h"] * S
    ty = mid_y - total_th / 2
    for ln in metrics["lines"]:
        _, _, bb = text_size(d, ln, fnt)
        d.text((cursor_x - bb[0], ty - bb[1]), ln, font=fnt, fill=text_fg)
        ty += line_h + line_gap

    return [x0 / S, y0 / S, x1 / S, y1 / S]


def draw_arrow(layer, start, tip, color=DEFAULT_ACCENT, width=13, head_len=40, head_w=44):
    x1, y1 = start
    x2, y2 = tip
    if math.hypot(x2 - x1, y2 - y1) < head_len * 0.9:
        return
    ang = math.atan2(y2 - y1, x2 - x1)
    bx = x2 - head_len * math.cos(ang)
    by = y2 - head_len * math.sin(ang)
    nx, ny = -math.sin(ang), math.cos(ang)
    head = [
        (x2, y2),
        (bx + nx * head_w / 2, by + ny * head_w / 2),
        (bx - nx * head_w / 2, by - ny * head_w / 2),
    ]

    def paint(d, col, extra):
        w = int(width + 2 * extra)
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
    sd = ImageDraw.Draw(shadow)
    paint(sd, (0, 0, 0, 145), 6)
    shadow = shadow.filter(ImageFilter.GaussianBlur(8))
    layer.alpha_composite(shadow)
    d = ImageDraw.Draw(layer)
    paint(d, DARK_OUTLINE, 5)
    paint(d, WHITE, 3)
    paint(d, color, 0)


def draw_highlight(layer, cx, cy, radius, box, preset, accent):
    S = SS
    glow = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    d = ImageDraw.Draw(layer)

    if preset == "modern":
        main_col = WHITE
        glow_col = (255, 255, 255, 175)
        outer_w, mid_w, inner_w = 11 * S, 7 * S, 5 * S
    elif preset == "minimal":
        main_col = accent
        glow_col = (accent[0], accent[1], accent[2], 120)
        outer_w, mid_w, inner_w = 7 * S, 5 * S, 3 * S
    else:  # clear
        main_col = accent
        glow_col = (accent[0], accent[1], accent[2], 195)
        outer_w, mid_w, inner_w = 12 * S, 8 * S, 5 * S

    if box:
        pad = 8 * S
        x0, y0, x1, y1 = box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad
        rad = min(28 * S, abs(x1 - x0) / 4, abs(y1 - y0) / 4)
        gd.rounded_rectangle([x0, y0, x1, y1], radius=rad, outline=glow_col, width=16 * S // 2)
        glow = glow.filter(ImageFilter.GaussianBlur(8))
        layer.alpha_composite(glow)
        d.rounded_rectangle([x0, y0, x1, y1], radius=rad, outline=DARK_OUTLINE, width=outer_w)
        d.rounded_rectangle([x0, y0, x1, y1], radius=rad, outline=WHITE, width=mid_w)
        d.rounded_rectangle([x0, y0, x1, y1], radius=rad, outline=main_col, width=inner_w)
    else:
        r = radius
        gd.ellipse([cx - r, cy - r, cx + r, cy + r], outline=glow_col, width=16 * S // 2)
        glow = glow.filter(ImageFilter.GaussianBlur(8))
        layer.alpha_composite(glow)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=DARK_OUTLINE, width=outer_w)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=WHITE, width=mid_w)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=main_col, width=inner_w)


def draw_spotlight(layout, cx, cy, radius, box, alpha_scale=1.0):
    """Dim only the placed screen region (black ~46%) while keeping target cutout bright."""
    ow, oh = layout.ow, layout.oh
    sx0, sy0, sx1, sy1 = layout.screen_rect
    # Mask: 0 = no dim, 255 = full dim (applied only inside screen_rect)
    mask = Image.new("L", (ow, oh), 0)
    md = ImageDraw.Draw(mask)
    if layout.card_radius > 0:
        md.rounded_rectangle([sx0, sy0, sx1, sy1], radius=layout.card_radius, fill=255)
    else:
        md.rectangle([sx0, sy0, sx1, sy1], fill=255)

    # Cut out target with generous padding and feathered edge
    hole = Image.new("L", (ow, oh), 255)
    hd = ImageDraw.Draw(hole)
    if box:
        pad = 16
        x0, y0, x1, y1 = box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad
        rad = min(32, abs(x1 - x0) / 4, abs(y1 - y0) / 4)
        hd.rounded_rectangle([x0, y0, x1, y1], radius=rad, fill=0)
    else:
        r = radius + 14
        hd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=0)
    hole = hole.filter(ImageFilter.GaussianBlur(14))

    # Combine in C via ImageChops.darker: dim_alpha = min(mask, hole) * 0.46 * alpha_scale
    dim_strength = 0.46 * alpha_scale
    alpha_img = ImageChops.darker(mask, hole).point(lambda v: int(v * dim_strength))
    dim_layer = Image.new("RGBA", (ow, oh), (0, 0, 0, 0))
    dim_layer.putalpha(alpha_img)
    return dim_layer


def draw_swipe_gesture(layer, cx, cy, action, t_in_pause, duration, accent, drag_to=None):
    """Draw a clean vector finger/hand glide indicator ONLY for swipe/drag actions."""
    S = SS
    dist = 150.0
    if action == "swipe_up":
        dx, dy = 0, -dist
    elif action == "swipe_down":
        dx, dy = 0, dist
    elif action == "swipe_left":
        dx, dy = -dist, 0
    elif action == "swipe_right":
        dx, dy = dist, 0
    elif action == "drag" and drag_to:
        dx, dy = drag_to[0] - cx, drag_to[1] - cy
    else:
        dx, dy = 0, -dist

    # 2 smooth glide cycles across the pause
    phase = ((t_in_pause / max(duration, 0.01)) * 1.6) % 1.0
    p = ease_in_out_cubic(min(phase / 0.78, 1.0))
    fade = 1.0 if phase < 0.78 else max(0.0, 1.0 - (phase - 0.78) / 0.22)

    x0, y0 = cx * S, cy * S
    x1, y1 = (cx + dx * p) * S, (cy + dy * p) * S
    ex, ey = (cx + dx) * S, (cy + dy) * S

    d = ImageDraw.Draw(layer)
    # Motion trail (soft dashed/line path)
    trail_a = int(190 * fade)
    d.line([(x0, y0), (ex, ey)], fill=(255, 255, 255, int(90 * fade)), width=10 * S)
    d.line([(x0, y0), (x1, y1)], fill=(accent[0], accent[1], accent[2], trail_a), width=12 * S)
    # Origin touch dot
    r0 = 14 * S
    d.ellipse([x0 - r0, y0 - r0, x0 + r0, y0 + r0], fill=(255, 255, 255, int(200 * fade)), outline=accent, width=3 * S)

    # Clean vector pointing finger/hand at (x1, y1)
    # Finger tip is at (x1, y1), palm extends slightly down-right
    fa = int(245 * fade)
    outline_col = (18, 18, 24, fa)
    fill_col = (255, 255, 255, fa)
    u = 16 * S
    # Contact glow under fingertip
    d.ellipse([x1 - u * 1.1, y1 - u * 1.1, x1 + u * 1.1, y1 + u * 1.1], fill=(accent[0], accent[1], accent[2], int(110 * fade)))
    # Index finger capsule
    d.rounded_rectangle(
        [x1 - u * 0.55, y1 - u * 0.3, x1 + u * 0.55, y1 + u * 2.4],
        radius=u * 0.55, fill=fill_col, outline=outline_col, width=3 * S,
    )
    # Curled palm + other fingers
    d.rounded_rectangle(
        [x1 - u * 0.9, y1 + u * 1.5, x1 + u * 2.1, y1 + u * 3.7],
        radius=u * 0.9, fill=fill_col, outline=outline_col, width=3 * S,
    )
    # Thumb hint
    d.rounded_rectangle(
        [x1 - u * 1.45, y1 + u * 1.8, x1 - u * 0.45, y1 + u * 3.1],
        radius=u * 0.45, fill=fill_col, outline=outline_col, width=3 * S,
    )


def choose_label_placement(layout, cx, cy, radius, box, metrics, requested_dir, avoid_boxes, safe_bounds):
    """Automatically choose the best side (top/bottom/left/right) and label center."""
    ow, oh = layout.ow, layout.oh
    half_w = metrics["pw"] / 2.0
    half_h = metrics["ph"] / 2.0
    s_left, s_top, s_right, s_bot = safe_bounds
    edge_margin = 40.0

    if box:
        t_box = [box[0] - 10, box[1] - 10, box[2] + 10, box[3] + 10]
    else:
        r = radius + 10
        t_box = [cx - r, cy - r, cx + r, cy + r]

    dirs = [requested_dir] if requested_dir in ("top", "bottom", "left", "right") else ["top", "bottom", "left", "right"]
    arrow_gap = 96.0

    best = None
    for d in dirs:
        if d == "top":
            lx = cx
            ly = t_box[1] - arrow_gap - half_h
        elif d == "bottom":
            lx = cx
            ly = t_box[3] + arrow_gap + half_h
        elif d == "left":
            lx = t_box[0] - arrow_gap - half_w
            ly = cy
        else:
            lx = t_box[2] + arrow_gap + half_w
            ly = cy

        # Prefer horizontal safe bounds if pill fits, else >=40px edge margin
        if (s_right - s_left) >= metrics["pw"]:
            lx_c = min(max(lx, s_left + half_w), s_right - half_w)
        else:
            lx_c = min(max(lx, edge_margin + half_w), ow - edge_margin - half_w)
        ly_c = min(max(ly, edge_margin + half_h), oh - edge_margin - half_h)

        # If clamping pushed label onto target box, nudge away
        pill_box = [lx_c - half_w, ly_c - half_h, lx_c + half_w, ly_c + half_h]
        overlap_target = rect_overlap_area(pill_box, t_box)
        overlap_avoid = sum(rect_overlap_area(pill_box, ab) for ab in avoid_boxes)

        # Safe zone penalty
        sz_pen = 0.0
        if pill_box[1] < s_top:
            sz_pen += (s_top - pill_box[1]) * 40
        if pill_box[3] > s_bot:
            sz_pen += (pill_box[3] - s_bot) * 40
        if pill_box[0] < s_left:
            sz_pen += (s_left - pill_box[0]) * 15
        if pill_box[2] > s_right:
            sz_pen += (pill_box[2] - s_right) * 15

        # Distance from target center
        dist = math.hypot(lx_c - cx, ly_c - cy)
        # Prefer top/bottom slightly over left/right on portrait
        orient_pen = 45.0 if (oh > ow and d in ("left", "right")) else 0.0

        score = overlap_target * 100.0 + overlap_avoid * 60.0 + sz_pen + dist * 0.4 + orient_pen
        if best is None or score < best[0]:
            best = (score, d, lx_c, ly_c)

    return best[1], best[2], best[3]


def render_intro_frame(layout, first_src_frame, intro_cfg, t_in, duration, accent):
    """Render opening title card over slightly dimmed first frame."""
    ow, oh = layout.ow, layout.oh
    base = layout.place(first_src_frame).convert("RGBA")

    # Fade in 0.2s, fade out 0.2s
    fade = min(0.2, duration * 0.25)
    alpha = 1.0
    if fade > 0:
        if t_in < fade:
            alpha = t_in / fade
        elif duration - t_in < fade:
            alpha = max(0.0, (duration - t_in) / fade)

    # Dim the first frame (~54% black) so the title reads effortlessly while keeping context visible
    dim = Image.new("RGBA", (ow, oh), (8, 10, 14, int(146 * alpha)))
    base.alpha_composite(dim)

    big = Image.new("RGBA", (ow * SS, oh * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    S = SS

    kicker = intro_cfg.get("kicker", "操作ガイド")
    title = intro_cfg.get("title") or ""
    subtitle = intro_cfg.get("subtitle") or ""

    title_lines = wrap_japanese_label(title, max_chars_per_line=11, hard_max=13)
    # Fit title font size (72-80px on 1080w)
    scale_ref = min(ow / 1080.0, oh / 1080.0)
    t_size = int(76 * scale_ref)
    max_title_w = ow * 0.84
    while t_size > 44:
        fnt = font(t_size * S)
        mw = max(text_size(d, ln, fnt)[0] for ln in title_lines) / S
        if mw <= max_title_w:
            break
        t_size -= 2

    fnt_title = font(t_size * S)
    line_hs = [text_size(d, ln, fnt_title)[1] for ln in title_lines]
    lh = max(line_hs) if line_hs else t_size * S
    lgap = int(t_size * 0.44 * S)
    title_block_h = lh * len(title_lines) + lgap * max(0, len(title_lines) - 1)

    # Center vertically slightly above middle for visual balance
    cy = oh * 0.45 * S
    y_title_top = cy - title_block_h / 2

    # Kicker pill above title
    if kicker:
        kfnt = font(int(30 * scale_ref) * S)
        kw, kh, kbb = text_size(d, kicker, kfnt)
        kpad_x, kpad_y = 26 * S, 12 * S
        kpw, kph = kw + kpad_x * 2, kh + kpad_y * 2
        kx0 = ow * S / 2 - kpw / 2
        ky0 = y_title_top - kph - 44 * S
        d.rounded_rectangle([kx0, ky0, kx0 + kpw, ky0 + kph], radius=kph / 2, fill=accent)
        d.text((kx0 + kpad_x - kbb[0], ky0 + kpad_y - kbb[1]), kicker, font=kfnt, fill=WHITE)

    # Title text with soft shadow
    ty = y_title_top
    for ln in title_lines:
        tw, _, bb = text_size(d, ln, fnt_title)
        tx = ow * S / 2 - tw / 2 - bb[0]
        d.text((tx, ty - bb[1] + 6 * S), ln, font=fnt_title, fill=(0, 0, 0, 195))
        d.text((tx, ty - bb[1]), ln, font=fnt_title, fill=WHITE)
        ty += lh + lgap

    # Subtitle below title with generous vertical spacing
    if subtitle:
        sfnt = font(int(36 * scale_ref) * S)
        sw_, sh_, sbb = text_size(d, subtitle, sfnt)
        spad_x, spad_y = 30 * S, 14 * S
        box_y0 = y_title_top + title_block_h + 46 * S
        box_y1 = box_y0 + sh_ + spad_y * 2
        d.rounded_rectangle(
            [ow * S / 2 - sw_ / 2 - spad_x, box_y0, ow * S / 2 + sw_ / 2 + spad_x, box_y1],
            radius=(box_y1 - box_y0) / 2,
            fill=(255, 255, 255, 42),
            outline=(255, 255, 255, 165),
            width=2 * S,
        )
        d.text((ow * S / 2 - sw_ / 2 - sbb[0], box_y0 + spad_y - sbb[1]), subtitle, font=sfnt, fill=WHITE)

    ov = big.resize((ow, oh), Image.LANCZOS)
    if alpha < 0.999:
        ov.putalpha(ov.split()[3].point(lambda v: int(v * alpha)))
    base.alpha_composite(ov)
    return base.convert("RGB")


def draw_persistent_header(layout, title, step_idx, total_steps, accent):
    """Draw optional top persistent header (used only when framing == 'header')."""
    ow, oh = layout.ow, layout.oh
    hh = layout.header_h
    if hh <= 0:
        return None
    big = Image.new("RGBA", (ow * SS, oh * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    S = SS
    d.rectangle([0, 0, ow * S, hh * S], fill=(14, 16, 22, 235))
    d.line([(0, hh * S - 2 * S), (ow * S, hh * S - 2 * S)], fill=(255, 255, 255, 45), width=2 * S)

    fnt = font(38 * S)
    tw, th, bb = text_size(d, title or "操作ガイド", fnt)
    tx = 54 * S - bb[0]
    ty = hh * S * 0.36 - th / 2 - bb[1]
    d.text((tx, ty), title or "操作ガイド", font=fnt, fill=WHITE)

    # Progress bars
    if total_steps > 0:
        bar_y = int(hh * 0.76 * S)
        bar_h = 8 * S
        margin = 54 * S
        gap = 12 * S
        total_w = ow * S - margin * 2 - gap * (total_steps - 1)
        seg_w = total_w / total_steps
        for i in range(total_steps):
            bx0 = margin + i * (seg_w + gap)
            col = accent if (step_idx is not None and i <= step_idx) else (255, 255, 255, 65)
            d.rounded_rectangle([bx0, bar_y, bx0 + seg_w, bar_y + bar_h], radius=bar_h / 2, fill=col)

    return big.resize((ow, oh), Image.LANCZOS)


def render_step_frame(layout, raw_src_frame, step, step_num, total_steps, t_in_pause, duration, fade, preset, accent, safe_bounds, is_v2=True):
    """Render one paused step frame with optional zoom, spotlight, highlight, ripple/finger, arrow, and pill."""
    ow, oh = layout.ow, layout.oh
    coord_space = step.get("_coord_space", "source")

    # Zoom timing: 0.40s ease-in, hold still, 0.30s ease-out
    zoom_cfg = step.get("zoom")
    target_scale = 1.0
    if isinstance(zoom_cfg, dict) and zoom_cfg.get("scale"):
        target_scale = min(max(float(zoom_cfg["scale"]), 1.2), 1.4)
    elif isinstance(zoom_cfg, (int, float)) and float(zoom_cfg) > 1.01:
        target_scale = min(max(float(zoom_cfg), 1.2), 1.4)

    zoom_state = None
    if target_scale > 1.01 and coord_space == "source":
        z_in = min(0.40, duration * 0.22)
        z_out = min(0.30, duration * 0.18)
        if t_in_pause < z_in:
            k = ease_in_out_cubic(t_in_pause / max(z_in, 1e-4))
        elif duration - t_in_pause < z_out:
            k = ease_in_out_cubic((duration - t_in_pause) / max(z_out, 1e-4))
        else:
            k = 1.0
        cur_scale = 1.0 + (target_scale - 1.0) * k
        # Center zoom on box center if box exists, else (x, y)
        if step.get("box"):
            b = step["box"]
            zcx, zcy = (b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0
        else:
            zcx, zcy = float(step["x"]), float(step["y"])
        zoom_state = layout.compute_zoom_state(cur_scale, zcx, zcy)

    base = layout.place(raw_src_frame, zoom_state=zoom_state).convert("RGBA")

    # Map coordinates into output space
    if coord_space == "output":
        cx, cy = float(step["x"]), float(step["y"])
        box = step.get("box")
        radius = float(step.get("radius") or 52)
        avoid_boxes = step.get("avoid_boxes") or []
        drag_to = step.get("drag_to")
    else:
        cx, cy = layout.map_point(float(step["x"]), float(step["y"]), zoom_state)
        box = layout.map_box(step["box"], zoom_state) if step.get("box") else None
        radius = max(44.0, layout.map_len(float(step.get("radius") or 48), zoom_state))
        avoid_boxes = [layout.map_box(ab, zoom_state) for ab in (step.get("avoid_boxes") or [])]
        drag_to = layout.map_point(step["drag_to"][0], step["drag_to"][1], zoom_state) if step.get("drag_to") else None

    # Fade alpha for overlay elements
    fade_c = min(max(fade, 0.0), 0.2)
    alpha = 1.0
    if fade_c > 0 and target_scale <= 1.01:
        if t_in_pause < fade_c:
            alpha = t_in_pause / fade_c
        elif duration - t_in_pause < fade_c:
            alpha = max(0.0, (duration - t_in_pause) / fade_c)

    # Spotlight dim (below highlight/label/arrow so target and guide stay bright)
    use_spotlight = step.get("spotlight")
    if use_spotlight is None:
        use_spotlight = (preset == "modern")
    if use_spotlight:
        spot = draw_spotlight(layout, cx, cy, radius, box, alpha_scale=alpha)
        base.alpha_composite(spot)

    # Supersampled overlay
    big = Image.new("RGBA", (ow * SS, oh * SS), (0, 0, 0, 0))
    S = SS

    # Label text & wrapping
    label = step.get("label") or ""
    lines = wrap_japanese_label(label, max_chars_per_line=12, hard_max=14)
    default_fsize = 42 if preset == "minimal" else 48
    fsize = int(step.get("font_size") or default_fsize)

    show_badge = step.get("show_badge")
    if show_badge is None:
        show_badge = bool(is_v2)
    badge_style = step.get("badge_style") or "number"
    b_str = step_badge_text(step_num, total_steps, badge_style)

    max_pill_w = ow - 80  # >=40px margin each side
    metrics = measure_step_pill(lines, fsize, show_badge, b_str, max_pill_w)

    req_dir = (step.get("label_pos") or step.get("arrow_dir") or "auto").lower()
    direction, lx, ly = choose_label_placement(
        layout, cx, cy, radius, box, metrics, req_dir, avoid_boxes, safe_bounds
    )

    # Optional manual offsets
    if "label_dx" in step:
        lx += float(step["label_dx"])
    if "label_dy" in step:
        ly += float(step["label_dy"])
    half_w = metrics["pw"] / 2.0
    half_h = metrics["ph"] / 2.0
    lx = min(max(lx, 40.0 + half_w), ow - 40.0 - half_w)
    ly = min(max(ly, 40.0 + half_h), oh - 40.0 - half_h)

    # Highlight box or circle
    draw_highlight(big, cx * S, cy * S, radius * S, [v * S for v in box] if box else None, preset, accent)

    # Action visual: ripple for tap / long_press, finger glide ONLY for swipe / drag
    action = (step.get("action") or "tap").lower()
    if action in ("swipe_up", "swipe_down", "swipe_left", "swipe_right", "drag"):
        draw_swipe_gesture(big, cx, cy, action, t_in_pause, duration, accent, drag_to=drag_to)
    else:
        # Gentle non-flashing ripple: ~1s period, 2 pulses
        pulses = 2.0
        phase = (t_in_pause / max(duration, 0.001)) * pulses
        local = phase - math.floor(phase)
        if t_in_pause >= duration - 1e-3:
            local = 1.0
        base_r = radius if not box else max(34.0, min(abs(box[2] - box[0]), abs(box[3] - box[1])) * 0.16)
        rip_r = base_r + 6 + local * (base_r * 1.05 + 32)
        rip_a = int(205 * (1.0 - local))
        if rip_a > 8:
            rd = ImageDraw.Draw(big)
            # Soft white translucent center dot on tap
            dot_r = 14 * S
            rd.ellipse(
                [cx * S - dot_r, cy * S - dot_r, cx * S + dot_r, cy * S + dot_r],
                fill=(255, 255, 255, int(115 * (1.0 - 0.5 * local))),
            )
            rr = rip_r * S
            rd.ellipse(
                [cx * S - rr, cy * S - rr, cx * S + rr, cy * S + rr],
                outline=(255, 255, 255, rip_a), width=int(6 * S),
            )
            rd.ellipse(
                [cx * S - rr, cy * S - rr, cx * S + rr, cy * S + rr],
                outline=(accent[0], accent[1], accent[2], rip_a), width=int(3 * S),
            )

    # Arrow from pill edge to target (omitted if pill is already within 80px of target edge)
    bob = math.sin(2 * math.pi * (t_in_pause / 1.0)) * float(step.get("bob_px", 8.0))
    gap = float(step.get("tip_gap", 12.0))
    if box:
        bx0, by0, bx1, by1 = box
        t_edge = {
            "top": (min(max(lx, bx0 + 24), bx1 - 24), by0 - 10),
            "bottom": (min(max(lx, bx0 + 24), bx1 - 24), by1 + 10),
            "left": (bx0 - 10, min(max(ly, by0 + 20), by1 - 20)),
            "right": (bx1 + 10, min(max(ly, by0 + 20), by1 - 20)),
        }[direction]
    else:
        t_edge = {
            "top": (cx, cy - radius - 8),
            "bottom": (cx, cy + radius + 8),
            "left": (cx - radius - 8, cy),
            "right": (cx + radius + 8, cy),
        }[direction]

    if direction == "top":
        tip = (t_edge[0], t_edge[1] - gap - bob)
        tail = (min(max(tip[0], lx - half_w + 30), lx + half_w - 30), ly + half_h + 6)
    elif direction == "bottom":
        tip = (t_edge[0], t_edge[1] + gap + bob)
        tail = (min(max(tip[0], lx - half_w + 30), lx + half_w - 30), ly - half_h - 6)
    elif direction == "left":
        tip = (t_edge[0] - gap - bob, t_edge[1])
        tail = (lx + half_w + 6, min(max(tip[1], ly - half_h + 24), ly + half_h - 24))
    else:
        tip = (t_edge[0] + gap + bob, t_edge[1])
        tail = (lx - half_w - 6, min(max(tip[1], ly - half_h + 24), ly + half_h - 24))

    arrow_len = math.hypot(tip[0] - tail[0], tip[1] - tail[1])
    if arrow_len >= 52:
        arrow_col = WHITE if preset == "modern" else accent
        aw = 9 if preset == "minimal" else 13
        draw_arrow(
            big, (tail[0] * S, tail[1] * S), (tip[0] * S, tip[1] * S),
            color=arrow_col, width=aw * S, head_len=36 * S, head_w=40 * S,
        )

    draw_step_pill(big, lx, ly, metrics, preset, accent, show_badge)

    ov = big.resize((ow, oh), Image.LANCZOS)
    if alpha < 0.999:
        ov.putalpha(ov.split()[3].point(lambda v: int(v * alpha)))
    base.alpha_composite(ov)
    return base.convert("RGB")


def draw_speed_badge(layout, text, wait_sec=None, show_wait=True, pos=None, accent=DEFAULT_ACCENT):
    ow, oh = layout.ow, layout.oh
    big = Image.new("RGBA", (ow * SS, oh * SS), (0, 0, 0, 0))
    S = SS
    main_label = (text or "3倍速").replace("▶", "").replace("►", "").strip()
    if show_wait and wait_sec and wait_sec >= 2.5:
        wait_rounded = int(round(wait_sec))
        if f"約{wait_rounded}" not in main_label and "秒" not in main_label:
            main_label = f"{main_label}（約{wait_rounded}秒）"

    fsize = 40 * S
    d = ImageDraw.Draw(big)
    fnt = font(fsize)
    tw, th, bb = text_size(d, main_label, fnt)
    icon_w = 56 * S
    padx, pady = 26 * S, 16 * S
    pw = tw + icon_w + padx * 2 + 8 * S
    ph = th + pady * 2

    if pos:
        cx, cy = float(pos[0]), float(pos[1])
    else:
        cx, cy = ow / 2.0, oh * 0.28

    x0 = cx * S - pw / 2
    y0 = cy * S - ph / 2
    x1, y1 = x0 + pw, y0 + ph

    safe_x, safe_top, safe_bot = 60 * S, 200 * S, (oh - 380) * S
    if x0 < safe_x:
        x1 += safe_x - x0
        x0 = safe_x
    if x1 > ow * S - safe_x:
        x0 -= x1 - (ow * S - safe_x)
        x1 = ow * S - safe_x
    if y0 < safe_top:
        y1 += safe_top - y0
        y0 = safe_top
    if y1 > safe_bot:
        y0 -= y1 - safe_bot
        y1 = safe_bot

    rad = ph / 2
    rounded_shadow(big, [x0, y0, x1, y1], rad, blur=10, alpha=145, offset=(0, 4 * S))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([x0, y0, x1, y1], radius=rad, fill=(12, 14, 20, 226), outline=accent, width=4 * S)
    icy = (y0 + y1) / 2
    ix = x0 + padx
    th_ = 30 * S
    tw_ = 22 * S
    for k in range(2):
        sx = ix + k * (tw_ * 0.82)
        d.polygon([(sx, icy - th_ / 2), (sx + tw_, icy), (sx, icy + th_ / 2)], fill=WHITE)
    tx = ix + icon_w + 6 * S - bb[0]
    ty = y0 + pady - bb[1]
    d.text((tx, ty), main_label, font=fnt, fill=WHITE)
    return big.resize((ow, oh), Image.LANCZOS)


def draw_completion_overlay(layout, comp, preset, accent, safe_bounds, coord_space="source"):
    ow, oh = layout.ow, layout.oh
    big = Image.new("RGBA", (ow * SS, oh * SS), (0, 0, 0, 0))
    S = SS
    d = ImageDraw.Draw(big)

    # Optional result highlight box
    rbox = None
    if comp.get("result_box"):
        rb = comp["result_box"]
        rbox = rb if coord_space == "output" else layout.map_box(rb)
        x0, y0, x1, y1 = [v * S for v in rbox]
        rad = min(26 * S, abs(x1 - x0) / 4, abs(y1 - y0) / 4)
        glow = Image.new("RGBA", big.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.rounded_rectangle([x0, y0, x1, y1], radius=rad, outline=(34, 197, 94, 190), width=14 * S // 2)
        glow = glow.filter(ImageFilter.GaussianBlur(8))
        big.alpha_composite(glow)
        d = ImageDraw.Draw(big)
        d.rounded_rectangle([x0, y0, x1, y1], radius=rad, outline=DARK_OUTLINE, width=10 * S)
        d.rounded_rectangle([x0, y0, x1, y1], radius=rad, outline=WHITE, width=7 * S)
        d.rounded_rectangle([x0, y0, x1, y1], radius=rad, outline=RESULT_GREEN, width=4 * S)

    text = comp.get("text") or "完了！"
    if text.startswith("✓"):
        text = text[1:].lstrip()
    footnote = comp.get("footnote") or ""

    fsize = int(comp.get("font_size") or 46)
    fnt = font(fsize * S)
    tw, th, bb = text_size(d, text, fnt)
    icon_w = int(fsize * 0.95 * S)
    padx, pady = 28 * S, 18 * S
    while tw + icon_w + padx * 2 > (ow - 80) * S and fsize > 34:
        fsize -= 2
        fnt = font(fsize * S)
        tw, th, bb = text_size(d, text, fnt)
        icon_w = int(fsize * 0.95 * S)
    pw = (tw + icon_w + padx * 2) / S
    ph = (th + pady * 2) / S

    s_left, s_top, s_right, s_bot = safe_bounds
    if "x" in comp and "y" in comp and comp.get("position") != "auto":
        cx, cy = float(comp["x"]), float(comp["y"])
    else:
        cx = ow / 2.0
        # Choose center-safe y that never covers result_box
        candidates_y = [s_top + ph / 2 + 24, oh * 0.24, s_bot - ph / 2 - (56 if footnote else 20)]
        if rbox:
            # Prefer just above or just below result_box if inside safe zone
            above = rbox[1] - ph / 2 - 28
            below = rbox[3] + ph / 2 + 28
            if s_top + ph / 2 <= above <= s_bot - ph / 2:
                candidates_y.insert(0, above)
            if s_top + ph / 2 <= below <= s_bot - ph / 2 - (48 if footnote else 0):
                candidates_y.insert(1, below)
        best_y = candidates_y[0]
        best_score = 1e18
        for cy_c in candidates_y:
            cy_clamped = min(max(cy_c, s_top + ph / 2), s_bot - ph / 2 - (48 if footnote else 0))
            pbox = [cx - pw / 2, cy_clamped - ph / 2, cx + pw / 2, cy_clamped + ph / 2 + (44 if footnote else 0)]
            ov = rect_overlap_area(pbox, rbox) if rbox else 0.0
            sc = ov * 100.0 + abs(cy_clamped - oh * 0.24) * 0.1
            if sc < best_score:
                best_score = sc
                best_y = cy_clamped
        cy = best_y

    # Clamp inside safe bounds
    cx = min(max(cx, 40 + pw / 2), ow - 40 - pw / 2)
    cy = min(max(cy, s_top + ph / 2), s_bot - ph / 2 - (48 if footnote else 0))

    x0, y0 = (cx - pw / 2) * S, (cy - ph / 2) * S
    x1, y1 = (cx + pw / 2) * S, (cy + ph / 2) * S
    rad = (ph / 2) * S

    fill_col = NAVY_PILL if preset == "modern" else (accent[0], accent[1], accent[2], 246)
    rounded_shadow(big, [x0, y0, x1, y1], rad, blur=12, alpha=150, offset=(0, 6 * S))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([x0, y0, x1, y1], radius=rad, fill=fill_col, outline=WHITE, width=4 * S)

    # Checkmark icon
    icx = x0 + padx + icon_w * 0.42
    icy = (y0 + y1) / 2
    u = fsize * S * 0.34
    chk_col = RESULT_GREEN if preset == "modern" else WHITE
    d.line(
        [(icx - u * 0.85, icy + 0.05 * u), (icx - u * 0.15, icy + u * 0.7), (icx + u * 0.95, icy - u * 0.65)],
        fill=chk_col, width=max(4, int(fsize * S * 0.12)), joint="curve",
    )
    tx = x0 + padx + icon_w - bb[0]
    ty = y0 + pady - bb[1]
    d.text((tx, ty), text, font=fnt, fill=WHITE)

    if footnote:
        ff = font(28 * S)
        fw, fh, fbb = text_size(d, footnote, ff)
        pad = 10 * S
        fx0 = cx * S - fw / 2 - pad
        fy0 = y1 + 10 * S
        fx1 = cx * S + fw / 2 + pad
        fy1 = fy0 + fh + pad * 1.4
        d.rounded_rectangle([fx0, fy0, fx1, fy1], radius=14 * S, fill=(10, 12, 16, 200))
        d.text((cx * S - fw / 2 - fbb[0], fy0 + pad * 0.6 - fbb[1]), footnote, font=ff, fill=WHITE)

    return big.resize((ow, oh), Image.LANCZOS)


# ---------------------------------------------------------------------------
# Optional narration (default OFF). Nothing below runs unless plan["narration"]["enabled"] is true.
# ---------------------------------------------------------------------------
NARRATION_VOICES = {
    "female": "ja-JP-NanamiNeural",
    "male": "ja-JP-KeitaNeural",
    "en-female": "en-US-JennyNeural",
    "en-male": "en-US-GuyNeural",
}
NARRATION_TAIL_SEC = 0.35   # keep each narrated segment at least audio length + this margin
NARRATION_STEP_LEAD_SEC = 0.15  # step narration starts shortly after the pause begins
NARRATION_EDGE_LEAD_SEC = 0.0   # intro / completion narration starts at the segment start


def narration_config(plan):
    """Return a normalized narration config, or None when narration is off (default)."""
    cfg = plan.get("narration")
    if not isinstance(cfg, dict) or not cfg.get("enabled", False):
        return None
    out = {
        "enabled": True,
        "voice": cfg.get("voice") or "female",
        "rate": str(cfg.get("rate") or "+0%"),
        "volume": float(cfg.get("volume", 1.0) if cfg.get("volume") is not None else 1.0),
        "bg_audio_volume": float(cfg.get("bg_audio_volume", 0.25) if cfg.get("bg_audio_volume") is not None else 0.25),
        "intro_text": cfg.get("intro_text", ""),
        "completion_text": cfg.get("completion_text", ""),
    }
    out["voice_id"] = resolve_narration_voice(out["voice"])
    if not re.match(r"^[+-]\d+%$", out["rate"]):
        out["rate"] = "+0%"
    return out


def resolve_narration_voice(voice):
    v = str(voice or "female").strip()
    key = v.lower().replace("_", "-")
    aliases = {
        "女性": "female", "女性声": "female", "ja-female": "female",
        "男性": "male", "男性声": "male", "ja-male": "male",
        "english-female": "en-female", "english-male": "en-male",
    }
    key = aliases.get(key, key)
    if key in NARRATION_VOICES:
        return NARRATION_VOICES[key]
    return v  # explicit edge-tts voice name, e.g. "ja-JP-NanamiNeural"


def _narration_text(value):
    """Normalize a narration text value. Returns None when narration should be skipped."""
    if value is False or value is None:
        return None
    if value is True:
        return None
    text = str(value).strip()
    return text or None


def collect_narration_items(plan, timeline, cfg):
    """Pick narration texts for intro, each step pause, and completion, attached to timeline segments."""
    items = []
    intro = plan.get("intro") or {}
    for seg in timeline:
        if seg["kind"] == "intro":
            raw = cfg.get("intro_text")
            text = _narration_text(raw) if _narration_text(raw) is not None and raw is not False else None
            if raw is False:
                text = None
            elif text is None:
                text = _narration_text(intro.get("title"))
            if text:
                items.append({"seg": seg, "role": "intro", "text": text, "lead": NARRATION_EDGE_LEAD_SEC})
        elif seg["kind"] == "pause":
            step = seg["step"]
            if "narration" in step:
                raw = step.get("narration")
                text = None if (raw is False or raw is None) else _narration_text(raw)
            else:
                text = _narration_text(step.get("label"))
            if text:
                items.append({"seg": seg, "role": f"step{seg['step_num']}", "text": text, "lead": NARRATION_STEP_LEAD_SEC})
        elif seg["kind"] == "completion":
            raw = cfg.get("completion_text")
            if raw is False:
                text = None
            else:
                text = _narration_text(raw)
                if text is None:
                    text = _narration_text((seg.get("comp") or {}).get("text"))
            if text:
                items.append({"seg": seg, "role": "completion", "text": text, "lead": NARRATION_EDGE_LEAD_SEC})
    return items


def _edge_tts_backend():
    try:
        import edge_tts  # noqa: F401
        return "module"
    except Exception:
        pass
    if shutil.which("edge-tts"):
        return "cli"
    return None


def synthesize_narration_clip(text, voice, rate, out_path):
    backend = _edge_tts_backend()
    if backend is None:
        raise SystemExit(
            "Narration is enabled but edge-tts is not installed. Install it with "
            "'pip install edge-tts' (no API key needed), or set narration.enabled to false."
        )
    errors = []
    if backend == "module":
        try:
            import asyncio
            import edge_tts

            async def _save():
                await edge_tts.Communicate(text, voice, rate=rate).save(out_path)

            asyncio.run(_save())
            if os.path.exists(out_path) and os.path.getsize(out_path) > 0:
                return
            errors.append("edge_tts module produced no audio")
        except Exception as e:  # network error, unknown voice, etc.
            errors.append(f"edge_tts module: {e}")
    cli = shutil.which("edge-tts")
    if cli:
        try:
            run([cli, "--voice", voice, f"--rate={rate}", "--text", text, "--write-media", out_path])
            if os.path.exists(out_path) and os.path.getsize(out_path) > 0:
                return
            errors.append("edge-tts CLI produced no audio")
        except subprocess.CalledProcessError as e:
            errors.append("edge-tts CLI: " + (e.stderr or b"").decode(errors="replace").strip()[-300:])
    raise SystemExit(
        "Narration audio could not be generated (edge-tts needs an internet connection). "
        "Retry when online, or set narration.enabled to false to render without narration. "
        + " | ".join(errors)
    )


def media_duration(path):
    out = run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=nw=1:nk=1", path,
    ]).stdout.decode().strip()
    try:
        return float(out)
    except ValueError:
        out = run([
            "ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=duration",
            "-of", "default=nw=1:nk=1", path,
        ]).stdout.decode().strip()
        return float(out)


def extend_segment_for_narration(seg, audio_dur, lead):
    """Lengthen the narrated segment so the clip (starting 'lead' s in) ends with a margin."""
    need = lead + float(audio_dur) + NARRATION_TAIL_SEC
    if seg["kind"] in ("intro", "pause"):
        before = float(seg["dur"])
        seg["dur"] = max(before, need)
        return before, seg["dur"]
    if seg["kind"] == "completion":
        before = float(seg["play"]) + float(seg["freeze"])
        if before < need:
            seg["freeze"] = float(seg["freeze"]) + (need - before)
        return before, float(seg["play"]) + float(seg["freeze"])
    return None, None


def segment_frame_count(seg, fps):
    """Frame count written for a timeline segment (mirrors the render loop exactly)."""
    if seg["kind"] == "intro":
        return max(1, int(round(seg["dur"] * fps)))
    if seg["kind"] == "play":
        out_len = (seg["end"] - seg["start"]) / seg["speed"]
        return max(1, int(round(out_len * fps)))
    if seg["kind"] == "pause":
        return max(1, int(round(seg["dur"] * fps)))
    if seg["kind"] == "completion":
        n_play = int(round(seg["play"] * fps))
        n_fr = max(1, int(round(seg["freeze"] * fps))) if seg["freeze"] > 0 else 0
        return n_play + n_fr
    return 0


def segment_output_starts(timeline, fps):
    """Output start time (seconds) of each segment, based on frames actually written."""
    starts = []
    frames = 0
    for seg in timeline:
        starts.append(frames / fps)
        frames += segment_frame_count(seg, fps)
    return starts, frames / fps


def prepare_narration(plan, timeline, fps, work):
    """Synthesize narration clips, extend narrated segments, and compute placement. Returns None if off."""
    cfg = narration_config(plan)
    if cfg is None:
        return None
    items = collect_narration_items(plan, timeline, cfg)
    ndir = os.path.join(work, "narration")
    os.makedirs(ndir, exist_ok=True)
    for i, it in enumerate(items):
        mp3 = os.path.join(ndir, f"n_{i:02d}_{it['role']}.mp3")
        synthesize_narration_clip(it["text"], cfg["voice_id"], cfg["rate"], mp3)
        wav = mp3[:-4] + ".wav"
        run([
            "ffmpeg", "-v", "error", "-y", "-i", mp3,
            "-af", "silenceremove=start_periods=1:start_threshold=-50dB,areverse,"
                   "silenceremove=start_periods=1:start_threshold=-50dB,areverse",
            "-ac", "2", "-ar", "48000", wav,
        ])
        it["path"] = wav
        it["audio_dur"] = media_duration(wav)
        before, after = extend_segment_for_narration(it["seg"], it["audio_dur"], it["lead"])
        it["segment_before"] = round(before, 3)
        it["segment_after"] = round(after, 3)
    starts, total = segment_output_starts(timeline, fps)
    index = {id(seg): k for k, seg in enumerate(timeline)}
    for it in items:
        it["start"] = starts[index[id(it["seg"])]] + it["lead"]
    return {"config": cfg, "items": items, "total": total}


def build_narration_track(narr, out_wav):
    items = narr["items"]
    total = narr["total"]
    vol = narr["config"]["volume"]
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    for it in items:
        cmd += ["-i", it["path"]]
    filters = [f"[0:a]atrim=0:{total:.3f},asetpts=PTS-STARTPTS[base]"]
    labels = ["[base]"]
    for k, it in enumerate(items):
        delay = max(0, int(round(it["start"] * 1000)))
        filters.append(
            f"[{k + 1}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
            f"volume={vol:.3f},adelay={delay}:all=1[n{k}]"
        )
        labels.append(f"[n{k}]")
    filters.append(
        f"{''.join(labels)}amix=inputs={len(labels)}:duration=first:dropout_transition=0:normalize=0,"
        f"atrim=0:{total:.3f}[out]"
    )
    cmd += ["-filter_complex", ";".join(filters), "-map", "[out]", "-t", f"{total:.3f}", out_wav]
    run(cmd)


def mix_narration(base_wav, narr_wav, bg_volume, total, out_wav):
    if base_wav is None:
        run([
            "ffmpeg", "-v", "error", "-y", "-i", narr_wav,
            "-af", f"apad,atrim=0:{total:.3f}", "-ac", "2", "-ar", "48000", out_wav,
        ])
        return
    run([
        "ffmpeg", "-v", "error", "-y", "-i", base_wav, "-i", narr_wav,
        "-filter_complex",
        f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={bg_volume:.3f},"
        f"apad,atrim=0:{total:.3f},asetpts=PTS-STARTPTS[bg];"
        f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,apad,atrim=0:{total:.3f},"
        f"asetpts=PTS-STARTPTS[nr];"
        f"[bg][nr]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0,"
        f"alimiter=limit=0.95:level=disabled[out]",
        "-map", "[out]", "-t", f"{total:.3f}", out_wav,
    ])


def narration_summary(narr):
    if not narr:
        return None
    return {
        "enabled": True,
        "voice": narr["config"]["voice_id"],
        "rate": narr["config"]["rate"],
        "clips": [
            {
                "role": it["role"],
                "text": it["text"],
                "start_sec": round(it["start"], 3),
                "audio_sec": round(it["audio_dur"], 3),
                "segment_sec_before": it["segment_before"],
                "segment_sec_after": it["segment_after"],
            }
            for it in narr["items"]
        ],
    }



def build_timeline(plan, duration, fps):
    steps = sorted(plan.get("steps") or [], key=lambda s: float(s["t_sec"]))
    ffs = sorted(plan.get("fast_forward") or [], key=lambda s: float(s["start_sec"]))
    comp = plan.get("completion")
    fade = float(plan.get("fade_sec", 0.15))
    intro = plan.get("intro")

    timeline = []
    if intro and intro.get("enabled", True) and intro.get("title"):
        timeline.append({
            "kind": "intro",
            "dur": float(intro.get("duration_sec", 2.0)),
            "intro": intro,
        })

    cuts = {0.0, duration}
    for s in steps:
        cuts.add(min(max(float(s["t_sec"]), 0.0), duration))
    for f in ffs:
        cuts.add(min(max(float(f["start_sec"]), 0.0), duration))
        cuts.add(min(max(float(f["end_sec"]), 0.0), duration))
    if comp:
        cuts.add(min(max(float(comp["start_sec"]), 0.0), duration))
    cuts = sorted(cuts)

    def ff_at(t):
        for f in ffs:
            if float(f["start_sec"]) - 1e-6 <= t < float(f["end_sec"]) - 1e-6:
                return f
        return None

    pauses_done = set()
    comp_done = False

    def emit_pauses_at(t):
        for i, s in enumerate(steps):
            if i in pauses_done:
                continue
            ts = float(s["t_sec"])
            if abs(ts - t) <= 1.0 / fps + 1e-4 or (t <= ts < t + 1e-6):
                if ts + 1e-4 >= t and ts <= t + 1.0 / fps + 1e-3:
                    dur = float(s.get("duration_sec") or suggested_pause(s.get("label") or ""))
                    step_num = int(s.get("n") or (i + 1))
                    timeline.append({
                        "kind": "pause", "t": ts, "dur": dur, "step": s,
                        "step_idx": i, "step_num": step_num, "fade": fade,
                    })
                    pauses_done.add(i)

    for i in range(len(cuts) - 1):
        a, b = cuts[i], cuts[i + 1]
        emit_pauses_at(a)
        if comp and not comp_done and abs(a - float(comp["start_sec"])) < 1e-4:
            hold = float(comp.get("hold_sec") or 4.5)
            remain = duration - a
            play = min(remain, hold)
            freeze = max(0.0, hold - play)
            timeline.append({
                "kind": "completion", "start": a, "end": a + play,
                "play": play, "freeze": freeze, "comp": comp,
            })
            comp_done = True
            break
        if b - a <= 1e-4:
            continue
        ff = ff_at((a + b) / 2)
        speed = float(ff.get("speed") or 3.0) if ff else 1.0
        timeline.append({
            "kind": "play", "start": a, "end": b, "speed": speed,
            "badge": (ff.get("badge") if ff else None),
            "badge_pos": (ff.get("badge_pos") if ff else None),
            "show_wait": (ff.get("show_wait", True) if ff else False),
            "ff": ff,
        })
    else:
        emit_pauses_at(duration)
        if comp and not comp_done and float(comp["start_sec"]) >= duration - 1e-3:
            hold = float(comp.get("hold_sec") or 4.5)
            timeline.append({
                "kind": "completion", "start": duration, "end": duration,
                "play": 0.0, "freeze": hold, "comp": comp,
            })
    return timeline


def frame_index(t, fps, nframes):
    i = int(round(t * fps))
    return min(max(i, 0), nframes - 1)


def atempo_chain(speed):
    filters = []
    s = float(speed)
    while s > 2.0 + 1e-6:
        filters.append("atempo=2.0")
        s /= 2.0
    while s < 0.5 - 1e-6:
        filters.append("atempo=0.5")
        s /= 0.5
    filters.append(f"atempo={s:.4f}")
    return ",".join(filters)


def build_audio(src, timeline, out_wav):
    parts = []
    work = os.path.dirname(out_wav)
    for idx, seg in enumerate(timeline):
        part = os.path.join(work, f"a_{idx:03d}.wav")
        if seg["kind"] == "play":
            run([
                "ffmpeg", "-v", "error", "-y", "-i", src,
                "-vn", "-af", f"atrim=start={seg['start']}:end={seg['end']},asetpts=PTS-STARTPTS,{atempo_chain(seg['speed'])}",
                "-ac", "2", "-ar", "48000", part,
            ])
        elif seg["kind"] in ("pause", "intro"):
            run([
                "ffmpeg", "-v", "error", "-y",
                "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                "-t", f"{seg['dur']:.3f}", part,
            ])
        elif seg["kind"] == "completion":
            chunks = []
            if seg["play"] > 0.02:
                p1 = part + ".play.wav"
                run([
                    "ffmpeg", "-v", "error", "-y", "-i", src, "-vn",
                    "-af", f"atrim=start={seg['start']}:end={seg['end']},asetpts=PTS-STARTPTS",
                    "-ac", "2", "-ar", "48000", p1,
                ])
                chunks.append(p1)
            if seg["freeze"] > 0.02:
                p2 = part + ".fr.wav"
                run([
                    "ffmpeg", "-v", "error", "-y",
                    "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                    "-t", f"{seg['freeze']:.3f}", p2,
                ])
                chunks.append(p2)
            if len(chunks) == 1:
                shutil.copyfile(chunks[0], part)
            elif len(chunks) == 2:
                run([
                    "ffmpeg", "-v", "error", "-y", "-i", chunks[0], "-i", chunks[1],
                    "-filter_complex", "[0:a][1:a]concat=n=2:v=0:a=1[a]", "-map", "[a]", part,
                ])
            else:
                continue
        parts.append(part)
    if not parts:
        run([
            "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
            "-t", "0.1", out_wav,
        ])
        return
    lst = os.path.join(work, "audio_list.txt")
    with open(lst, "w") as f:
        for p in parts:
            f.write(f"file '{p}'\n")
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out_wav])


def save_verify_sheet(stills, verify_dir):
    if not stills:
        return None
    thumb_h = 540
    resized = []
    for label, im in stills:
        w, h = im.size
        tw = max(1, int(round(w * (thumb_h / h))))
        th_im = im.resize((tw, thumb_h), Image.LANCZOS)
        # Add top caption strip
        strip_h = 44
        card = Image.new("RGB", (tw, thumb_h + strip_h), (24, 26, 34))
        card.paste(th_im, (0, strip_h))
        d = ImageDraw.Draw(card)
        fnt = font(22)
        d.text((12, 10), label, font=fnt, fill=WHITE)
        resized.append(card)
    pad = 16
    total_w = sum(c.size[0] for c in resized) + pad * (len(resized) + 1)
    total_h = max(c.size[1] for c in resized) + pad * 2
    sheet = Image.new("RGB", (total_w, total_h), (12, 14, 18))
    x = pad
    for c in resized:
        sheet.paste(c, (x, pad))
        x += c.size[0] + pad
    out_p = os.path.join(verify_dir, "verify_sheet.png")
    sheet.save(out_p)
    return out_p


def render(input_path, plan, out_path=None, verify_dir=None, verify_only=False):
    info = probe(input_path)
    is_v2 = int(plan.get("version") or 1) >= 2
    preset = (plan.get("preset") or "clear").lower()
    if preset not in ("clear", "modern", "minimal"):
        preset = "clear"

    # Framing resolution: support v2 'framing' and v1 'fit_mode'
    framing = plan.get("framing")
    if not framing:
        fm = (plan.get("fit_mode") or "").lower()
        if fm == "fit":
            framing = "max"
        elif fm in ("crop", "original"):
            framing = fm
        else:
            framing = "card" if preset == "modern" else "max"
    framing = framing.lower()

    out_w, out_h = plan.get("output") or [1080, 1920]
    bg = hex_rgb(plan.get("background") or "#0b0b0f")
    accent = hex_rgba(plan.get("accent") or "#FF3B30", 255)
    fps = int(plan.get("fps") or 30)
    layout = Layout(info["width"], info["height"], framing, out_w, out_h, bg, preset=preset)
    safe_bounds = layout.safe_bounds(plan.get("safe_zone"))

    coord_space = plan.get("coord_space") or "source"
    steps = plan.get("steps") or []
    total_steps = len(steps)
    for s in steps:
        s["_coord_space"] = s.get("coord_space") or coord_space

    blur_regions = plan.get("blur_regions") or plan.get("privacy_blur") or []
    header_title = (plan.get("header") or {}).get("title") or (plan.get("intro") or {}).get("title") or "操作ガイド"

    work = tempfile.mkdtemp(prefix="opguide_")
    try:
        frames = decode_cfr(input_path, fps, os.path.join(work, "src"))
        nframes = len(frames)
        duration = nframes / fps
        timeline = build_timeline(plan, min(duration, info["duration"] or duration), fps)
        narr = None
        if narration_config(plan) is not None and not verify_only:
            narr = prepare_narration(plan, timeline, fps, work)

        raw_cache = {}

        def get_raw_frame(t):
            idx = frame_index(t, fps, nframes)
            key = (idx, round(t, 2) if blur_regions else 0)
            if key not in raw_cache:
                if len(raw_cache) > 8:
                    raw_cache.clear()
                im = Image.open(frames[idx]).convert("RGB")
                if blur_regions:
                    im = apply_blur_regions(im, blur_regions, t)
                raw_cache[key] = im
            return raw_cache[key]

        if verify_dir:
            os.makedirs(verify_dir, exist_ok=True)
        verify_stills = []
        saved_verify_files = []

        def record_still(filename, caption, img):
            if not verify_dir:
                return
            p = os.path.join(verify_dir, filename)
            img.save(p)
            saved_verify_files.append(p)
            verify_stills.append((caption, img.copy()))

        # Optional header helper
        def apply_header(img, step_idx):
            if layout.framing != "header":
                return img
            ov = draw_persistent_header(layout, header_title, step_idx, total_steps, accent)
            if ov is None:
                return img
            out = img.convert("RGBA")
            out.alpha_composite(ov)
            return out.convert("RGB")

        badge_cache = {}
        comp_overlay = None

        if verify_only:
            cur_step_idx = None
            ff_count = 0
            for seg in timeline:
                if seg["kind"] == "intro":
                    im = render_intro_frame(layout, get_raw_frame(0.0), seg["intro"], seg["dur"] * 0.5, seg["dur"], accent)
                    record_still("00_intro.png", "Intro Title", im)
                elif seg["kind"] == "pause":
                    cur_step_idx = seg["step_idx"]
                    im = render_step_frame(
                        layout, get_raw_frame(seg["t"]), seg["step"], seg["step_num"], total_steps,
                        seg["dur"] * 0.5, seg["dur"], seg["fade"], preset, accent, safe_bounds, is_v2=is_v2,
                    )
                    im = apply_header(im, cur_step_idx)
                    record_still(f"{seg['step_num']:02d}_step_{seg['step_num']}.png", f"Step {seg['step_num']}", im)
                elif seg["kind"] == "play" and (seg.get("badge") or seg.get("ff")):
                    ff_count += 1
                    wait_sec = seg["end"] - seg["start"]
                    badge = draw_speed_badge(
                        layout, seg.get("badge") or f"{int(round(seg['speed']))}倍速",
                        wait_sec=wait_sec, show_wait=seg.get("show_wait", True),
                        pos=seg.get("badge_pos"), accent=accent,
                    )
                    t_mid = (seg["start"] + seg["end"]) / 2.0
                    im = layout.place(get_raw_frame(t_mid)).convert("RGBA")
                    im.alpha_composite(badge)
                    im = apply_header(im.convert("RGB"), cur_step_idx)
                    record_still(f"ff_{ff_count:02d}.png", f"Fast-Forward {ff_count}", im)
                elif seg["kind"] == "completion":
                    comp_overlay = draw_completion_overlay(layout, seg["comp"], preset, accent, safe_bounds, coord_space=coord_space)
                    t_c = min(seg["end"], seg["start"] + min(0.5, seg["play"]))
                    im = layout.place(get_raw_frame(t_c)).convert("RGBA")
                    im.alpha_composite(comp_overlay)
                    im = apply_header(im.convert("RGB"), total_steps - 1 if total_steps else None)
                    record_still("99_completion.png", "Completion", im)
            sheet_p = save_verify_sheet(verify_stills, verify_dir) if verify_dir else None
            return {"verify_only": True, "verify_files": saved_verify_files, "verify_sheet": sheet_p}

        # Full MP4 render
        cmd = [
            "ffmpeg", "-v", "error", "-y",
            "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{layout.ow}x{layout.oh}", "-r", str(fps), "-i", "-",
        ]
        if narr and narr["items"]:
            narr_wav = os.path.join(work, "narration.wav")
            build_narration_track(narr, narr_wav)
            base_wav = None
            if info["has_audio"]:
                base_wav = os.path.join(work, "audio.wav")
                build_audio(input_path, timeline, base_wav)
            audio_path = os.path.join(work, "audio_mixed.wav")
            mix_narration(base_wav, narr_wav, narr["config"]["bg_audio_volume"], narr["total"], audio_path)
            cmd += ["-i", audio_path, "-c:a", "aac", "-b:a", "160k", "-shortest"]
        elif info["has_audio"]:
            audio_path = os.path.join(work, "audio.wav")
            build_audio(input_path, timeline, audio_path)
            cmd += ["-i", audio_path, "-c:a", "aac", "-b:a", "128k", "-shortest"]
        cmd += [
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            out_path,
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        written = 0

        def write_img(im):
            nonlocal written
            proc.stdin.write(im.convert("RGB").tobytes())
            written += 1

        cur_step_idx = None
        ff_count = 0

        for seg in timeline:
            if seg["kind"] == "intro":
                n = max(1, int(round(seg["dur"] * fps)))
                first_raw = get_raw_frame(0.0)
                mid_k = n // 2
                for k in range(n):
                    t_in = k / fps
                    im = render_intro_frame(layout, first_raw, seg["intro"], t_in, seg["dur"], accent)
                    if k == mid_k:
                        record_still("00_intro.png", "Intro Title", im)
                    write_img(im)
            elif seg["kind"] == "play":
                speed = seg["speed"]
                src_len = seg["end"] - seg["start"]
                out_len = src_len / speed
                n = max(1, int(round(out_len * fps)))
                badge = None
                is_ff = seg.get("badge") is not None or seg.get("ff") is not None
                if is_ff:
                    ff_count += 1
                    btext = seg.get("badge") or f"{int(round(speed))}倍速"
                    key = (btext, round(src_len, 1), bool(seg.get("show_wait", True)), tuple(seg["badge_pos"]) if seg.get("badge_pos") else None)
                    if key not in badge_cache:
                        badge_cache[key] = draw_speed_badge(
                            layout, key[0], wait_sec=src_len, show_wait=key[2], pos=key[3], accent=accent
                        )
                    badge = badge_cache[key]
                mid_k = n // 2
                for k in range(n):
                    t = seg["start"] + (k / fps) * speed
                    if t >= seg["end"]:
                        t = max(seg["start"], seg["end"] - 1.0 / fps)
                    im = layout.place(get_raw_frame(t))
                    if badge is not None:
                        im_rgba = im.convert("RGBA")
                        im_rgba.alpha_composite(badge)
                        im = im_rgba.convert("RGB")
                    im = apply_header(im, cur_step_idx)
                    if is_ff and k == mid_k:
                        record_still(f"ff_{ff_count:02d}.png", f"Fast-Forward {ff_count}", im)
                    write_img(im)
            elif seg["kind"] == "pause":
                cur_step_idx = seg["step_idx"]
                n = max(1, int(round(seg["dur"] * fps)))
                raw_pause = get_raw_frame(seg["t"])
                mid_k = n // 2
                for k in range(n):
                    t_in = k / fps
                    im = render_step_frame(
                        layout, raw_pause, seg["step"], seg["step_num"], total_steps,
                        t_in, seg["dur"], seg["fade"], preset, accent, safe_bounds, is_v2=is_v2,
                    )
                    im = apply_header(im, cur_step_idx)
                    if k == mid_k:
                        record_still(f"{seg['step_num']:02d}_step_{seg['step_num']}.png", f"Step {seg['step_num']}", im)
                    write_img(im)
            elif seg["kind"] == "completion":
                if comp_overlay is None:
                    comp_overlay = draw_completion_overlay(layout, seg["comp"], preset, accent, safe_bounds, coord_space=coord_space)
                n_play = int(round(seg["play"] * fps))
                comp_saved = False
                for k in range(n_play):
                    t = seg["start"] + k / fps
                    if t >= seg["end"] and seg["end"] > seg["start"]:
                        t = max(seg["start"], seg["end"] - 1.0 / fps)
                    im = layout.place(get_raw_frame(t)).convert("RGBA")
                    im.alpha_composite(comp_overlay)
                    im = apply_header(im.convert("RGB"), total_steps - 1 if total_steps else None)
                    if not comp_saved and k == min(n_play - 1, int(0.5 * fps)):
                        record_still("99_completion.png", "Completion", im)
                        comp_saved = True
                    write_img(im)
                if seg["freeze"] > 0:
                    n_fr = max(1, int(round(seg["freeze"] * fps)))
                    t_last = max(seg["start"], seg["end"] - 1.0 / fps)
                    base_fr = layout.place(get_raw_frame(t_last)).convert("RGBA")
                    base_fr.alpha_composite(comp_overlay)
                    im_fr = apply_header(base_fr.convert("RGB"), total_steps - 1 if total_steps else None)
                    if not comp_saved:
                        record_still("99_completion.png", "Completion", im_fr)
                        comp_saved = True
                    for _ in range(n_fr):
                        write_img(im_fr)

        proc.stdin.close()
        rc = proc.wait()
        if rc != 0:
            raise SystemExit(f"ffmpeg encode failed: {rc}")

        sheet_p = save_verify_sheet(verify_stills, verify_dir) if verify_dir else None
        result = {
            "output": out_path,
            "frames": written,
            "duration": round(written / fps, 3),
            "canvas": [layout.ow, layout.oh],
            "preset": preset,
            "framing": layout.framing,
            "scale": [round(layout.sx, 5), round(layout.sy, 5)],
            "offset": [round(layout.ox, 2), round(layout.oy, 2)],
            "verify_files": saved_verify_files,
            "verify_sheet": sheet_p,
            "source": info,
        }
        if narr is not None:
            result["narration"] = narration_summary(narr)
        return result
    finally:
        shutil.rmtree(work, ignore_errors=True)


def draw_grid(im, step=50):
    d = ImageDraw.Draw(im)
    w, h = im.size
    f = font(14)
    for x in range(0, w, step):
        col = (255, 80, 80) if x % 100 == 0 else (180, 180, 180)
        d.line([(x, 0), (x, h)], fill=col, width=1)
        if x % 100 == 0:
            d.rectangle([x + 2, 2, x + 40, 20], fill=(0, 0, 0))
            d.text((x + 4, 2), str(x), font=f, fill=(255, 255, 0))
    for y in range(0, h, step):
        col = (255, 80, 80) if y % 100 == 0 else (180, 180, 180)
        d.line([(0, y), (w, y)], fill=col, width=1)
        if y % 100 == 0:
            d.rectangle([2, y + 2, 46, y + 20], fill=(0, 0, 0))
            d.text((4, y + 2), str(y), font=f, fill=(255, 255, 0))
    return im


def extract_frames(src, out_dir, every, times, grid, grid_step):
    os.makedirs(out_dir, exist_ok=True)
    info = probe(src)
    dur = info["duration"]
    if times:
        ts = times
    else:
        ts = []
        t = 0.0
        while t <= dur + 1e-6:
            ts.append(round(t, 3))
            t += every
    out_files = []
    for t in ts:
        p = os.path.join(out_dir, f"t_{t:06.2f}.png")
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", src, "-frames:v", "1", p])
        if grid and os.path.exists(p):
            im = Image.open(p).convert("RGB")
            draw_grid(im, grid_step).save(p)
        if os.path.exists(p):
            out_files.append(p)
    return out_files


def parse_times(s):
    if not s:
        return None
    return [float(x.strip()) for x in s.split(",") if x.strip()]


def main():
    ap = argparse.ArgumentParser(description="Add a step-by-step operation guide to a screen recording.")
    ap.add_argument("--input", required=True)
    ap.add_argument("--plan")
    ap.add_argument("--out")
    ap.add_argument("--verify-dir", help="directory to save verification stills and contact sheet")
    ap.add_argument("--verify-only", action="store_true", help="only export verification stills without rendering MP4")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--extract-frames", help="directory to save sampled frames")
    ap.add_argument("--every", type=float, default=0.5)
    ap.add_argument("--times")
    ap.add_argument("--grid", action="store_true")
    ap.add_argument("--grid-step", type=int, default=50)
    ap.add_argument("--map-point", help="source x,y to map onto the output canvas")
    ap.add_argument("--preset", choices=["clear", "modern", "minimal"], default=None)
    ap.add_argument("--framing", choices=["max", "card", "header", "original", "crop"], default=None)
    args = ap.parse_args()

    if args.probe:
        print(json.dumps(probe(args.input), ensure_ascii=False, indent=2))
        return
    if args.extract_frames:
        files = extract_frames(args.input, args.extract_frames, args.every, parse_times(args.times), args.grid, args.grid_step)
        print(json.dumps({"frames": files}, ensure_ascii=False, indent=2))
        return
    if args.map_point:
        info = probe(args.input)
        plan = {}
        if args.plan:
            with open(args.plan) as f:
                plan = json.load(f)
        preset = args.preset or plan.get("preset") or "clear"
        framing = args.framing or plan.get("framing") or ("card" if preset == "modern" else "max")
        out_w, out_h = plan.get("output") or [1080, 1920]
        layout = Layout(info["width"], info["height"], framing, out_w, out_h, (11, 11, 15), preset=preset)
        x, y = [float(v) for v in args.map_point.split(",")]
        ox, oy = layout.map_point(x, y)
        print(json.dumps({
            "source": [x, y],
            "output": [round(ox, 2), round(oy, 2)],
            "framing": layout.framing,
            "canvas": [layout.ow, layout.oh],
            "scale": [round(layout.sx, 5), round(layout.sy, 5)],
            "offset": [round(layout.ox, 2), round(layout.oy, 2)],
        }, ensure_ascii=False, indent=2))
        return

    if not args.plan:
        ap.error("--plan is required unless using --probe, --extract-frames, or --map-point")
    if not args.verify_only and not args.out:
        ap.error("--out is required unless --verify-only is set")
    if args.verify_only and not args.verify_dir:
        ap.error("--verify-dir is required when --verify-only is set")

    with open(args.plan) as f:
        plan = json.load(f)
    if args.preset:
        plan["preset"] = args.preset
    if args.framing:
        plan["framing"] = args.framing

    result = render(args.input, plan, out_path=args.out, verify_dir=args.verify_dir, verify_only=args.verify_only)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
