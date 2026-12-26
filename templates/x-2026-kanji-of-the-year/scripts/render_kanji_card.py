#!/usr/bin/env python3
"""Render a "Kanji of the Year" card (PNG) from a generic JSON, with HTML/CSS + Playwright.

All text is drawn by the browser with installed system fonts (no image generation).

usage:
  python3 render_kanji_card.py INPUT.json --out OUT.png [options]

options:
  --aspect portrait|square   portrait = 4:5 (1080x1350 CSS px), square = 1080x1080 CSS px (default portrait)
  --theme washi|dark         washi = warm paper + sumi ink + vermilion seal, dark = dark mode (default washi)
  --lang ja|en               labels (default ja)
  --scale N                  device scale factor (default 2 -> PNG 2160x2700 or 2160x2160)
  --save-html PATH           also save the generated HTML (debug)

INPUT.json:
{
  "year": 2026,
  "account": {"name": "Display Name", "username": "handle", "avatar_url": "https://... or /local/path or empty"},
  "kanji": {"char": "解", "reading": "かい / ゲ", "headline": "短いひとこと解説"},
  "runners_up": [{"char": "験", "label": "キーワード"}, {"char": "変", "label": "..."}, {"char": "作", "label": "..."}],
  "stats": {"post_count": 312, "period": "2026/01/01 - 2026/12/24"},   # post_count may be null
  "fetched_at": "2026-12-24 07:40 JST",
  "seal": "optional seal text override"
}
Nothing is invented: missing optional values are simply left out.
"""
import argparse, base64, hashlib, html, json, mimetypes, os, re, sys, urllib.request

LABELS = {
    'ja': {
        'header': '{year}年のX 今年の漢字',
        'runners': '次点',
        'count': '{year}年の公開ポスト {n}件から選出',
        'period_only': '対象期間 {period}',
        'fetched': '取得: {at}',
    },
    'en': {
        'header': '{year} X KANJI OF THE YEAR',
        'runners': 'RUNNERS-UP',
        'count': 'Chosen from {n} public posts in {year}',
        'period_only': 'Period {period}',
        'fetched': 'Read: {at}',
    },
}

THEMES = {
    'washi': dict(bg='#f7f4ec', ink='#1a1816', sub='#5c564e', seal='#c83e2b', seal_text='#fbf7ee',
                  frame='#fbf8f1', line='rgba(26,24,22,.55)', line_soft='rgba(26,24,22,.16)',
                  card='rgba(255,253,247,.72)', card_line='rgba(26,24,22,.18)', accent='#c83e2b',
                  grain='0.055', shadow='rgba(60,45,20,.10)'),
    'dark': dict(bg='#0f1419', ink='#f4f6f8', sub='#9aa4af', seal='#c83e2b', seal_text='#fff6ec',
                 frame='#1b2430', line='rgba(255,255,255,.38)', line_soft='rgba(255,255,255,.12)',
                 card='#1b2430', card_line='rgba(255,212,0,.28)', accent='#ffd400',
                 grain='0.035', shadow='rgba(0,0,0,.45)'),
}

KANJI_FONT = '"Noto Serif CJK JP", "BIZ UDPMincho", "Sawarabi Mincho", serif'
BODY_FONT = '"Noto Sans CJK JP", "Noto Serif CJK JP", sans-serif'


def esc(s):
    return html.escape(str(s if s is not None else ''), quote=True)


def load_image(src, cache_dir):
    """Return a data: URI for an avatar (http(s) URL or local path), or None if it cannot be loaded."""
    if not src:
        return None
    try:
        src = str(src)
        if src.startswith('data:'):
            return src
        if re.match(r'^https?://', src):
            os.makedirs(cache_dir, exist_ok=True)
            fn = os.path.join(cache_dir, hashlib.sha1(src.encode()).hexdigest())
            if not os.path.exists(fn):
                req = urllib.request.Request(src, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req, timeout=20) as r:
                    data = r.read()
                with open(fn, 'wb') as f:
                    f.write(data)
            data = open(fn, 'rb').read()
            mime = mimetypes.guess_type(src.split('?')[0])[0] or 'image/jpeg'
        else:
            data = open(src, 'rb').read()
            mime = mimetypes.guess_type(src)[0] or 'image/jpeg'
        if not data:
            return None
        try:
            from PIL import Image
            import io
            Image.open(io.BytesIO(data)).verify()
        except ImportError:
            pass
        except Exception:
            return None
        return f'data:{mime};base64,' + base64.b64encode(data).decode()
    except Exception as e:
        print(f'[avatar] could not load {src}: {e}', file=sys.stderr)
        return None


def kanzen(year):
    table = '〇一二三四五六七八九'
    return ''.join(table[int(c)] for c in str(year))


def fmt_count(n):
    try:
        return f'{int(n):,}'
    except Exception:
        return esc(n)


def build_html(d, aspect, theme, lang, cache_dir):
    t = THEMES[theme]
    L = LABELS[lang]
    year = d.get('year') or 2026
    acct = d.get('account') or {}
    name = acct.get('name') or ''
    user = (acct.get('username') or '').lstrip('@')
    avatar = load_image(acct.get('avatar_url'), cache_dir)
    k = d.get('kanji') or {}
    char = (k.get('char') or '').strip()
    reading = (k.get('reading') or '').strip()
    headline = (k.get('headline') or '').strip()
    runners = [r for r in (d.get('runners_up') or []) if (r or {}).get('char')][:3]
    stats = d.get('stats') or {}
    pc = stats.get('post_count')
    period = stats.get('period') or ''
    fetched = d.get('fetched_at') or ''
    seal = d.get('seal') or (kanzen(year) if lang == 'ja' else str(year))

    W, H = (1080, 1350) if aspect == 'portrait' else (1080, 1080)
    sq = aspect == 'square'

    # layout constants
    if not sq:
        pad_top, head_h, frame, kanji_px, read_h, hl_h, run_h, foot_h = 54, 150, 640, 470, 58, 132, 214, 64
    else:
        pad_top, head_h, frame, kanji_px, read_h, hl_h, run_h, foot_h = 40, 124, 470, 350, 46, 104, 176, 56

    # headline size adapts to length
    hl_len = len(headline)
    if not sq:
        hl_px = 44 if hl_len <= 30 else (40 if hl_len <= 46 else (36 if hl_len <= 60 else 32))
    else:
        hl_px = 38 if hl_len <= 30 else (35 if hl_len <= 46 else (32 if hl_len <= 60 else 28))

    # seal text: vertical for Japanese numerals
    seal_chars = list(seal)
    seal_html = ''.join(f'<span>{esc(c)}</span>' for c in seal_chars)

    avatar_html = f'<img class="avatar" src="{avatar}" alt="">' if avatar else ''
    acct_html = ''
    if name or user:
        acct_html = f'''<div class="acct">{avatar_html}<div class="who">
          {f'<div class="name">{esc(name)}</div>' if name else ''}
          {f'<div class="handle">@{esc(user)}</div>' if user else ''}</div></div>'''

    run_cards = ''
    for r in runners:
        label = (r.get('label') or '').strip()
        run_cards += f'''<div class="rcard"><div class="rk">{esc(r.get("char"))}</div>
          <div class="rl">{esc(label)}</div></div>'''
    runners_html = ''
    if runners:
        runners_html = f'''<div class="runners"><div class="rtitle"><span class="rline"></span><span>{esc(L["runners"])}</span><span class="rline"></span></div>
        <div class="rrow n{len(runners)}">{run_cards}</div></div>'''

    foot_parts = []
    if pc not in (None, ''):
        foot_parts.append(L['count'].format(year=year, n=fmt_count(pc)))
    elif period:
        foot_parts.append(L['period_only'].format(period=period))
    if period and pc not in (None, ''):
        foot_parts.append(period)
    if fetched:
        foot_parts.append(L['fetched'].format(at=fetched))
    foot = '<span class="dot">・</span>'.join(esc(x) for x in foot_parts) if lang == 'ja' else '<span class="dot"> · </span>'.join(esc(x) for x in foot_parts)

    css = f'''
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ width: {W}px; height: {H}px; overflow: hidden; }}
body {{ background: {t["bg"]}; color: {t["ink"]}; font-family: {BODY_FONT}; position: relative; }}
.grain {{ position: absolute; inset: 0; pointer-events: none; opacity: {t["grain"]};
  background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='300' height='300'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='3' stitchTiles='stitch'/><feColorMatrix type='saturate' values='0'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>");
  mix-blend-mode: {'multiply' if theme == 'washi' else 'screen'}; }}
.border {{ position: absolute; inset: 26px; border: 2px solid {t["line_soft"]}; pointer-events: none; }}
.border2 {{ position: absolute; inset: 34px; border: 1px solid {t["line_soft"]}; pointer-events: none; }}
.page {{ position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center;
  padding: {pad_top}px 70px {28 if not sq else 22}px; }}
.head {{ width: 100%; height: {head_h}px; display: flex; flex-direction: column; align-items: center; justify-content: flex-start; }}
.htitle {{ font-family: {KANJI_FONT}; font-weight: 700; font-size: {40 if not sq else 34}px; letter-spacing: {'.22em' if lang == 'ja' else '.16em'};
  color: {t["ink"]}; padding-left: {'.22em' if lang == 'ja' else '.16em'}; white-space: nowrap; }}
.hrule {{ width: {120 if not sq else 96}px; height: 3px; background: {t["accent"]}; margin: {14 if not sq else 10}px 0 {14 if not sq else 10}px; border-radius: 2px; }}
.acct {{ display: flex; align-items: center; gap: 16px; max-width: 900px; }}
.avatar {{ width: {58 if not sq else 48}px; height: {58 if not sq else 48}px; border-radius: 50%; object-fit: cover; border: 2px solid {t["line_soft"]}; }}
.who {{ display: flex; align-items: baseline; gap: 14px; min-width: 0; }}
.name {{ font-weight: 700; font-size: {32 if not sq else 28}px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 560px; }}
.handle {{ font-size: {27 if not sq else 24}px; color: {t["sub"]}; white-space: nowrap; }}
.framewrap {{ position: relative; width: {frame}px; height: {frame}px; margin-top: {6 if not sq else 2}px; flex: none; }}
.frame {{ position: absolute; inset: 0; background: {t["frame"]}; border: 3px solid {t["line"]};
  box-shadow: 0 10px 30px {t["shadow"]}, inset 0 0 0 12px {t["frame"]}, inset 0 0 0 13px {t["line_soft"]}; }}
.kanji {{ position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
  font-family: {KANJI_FONT}; font-weight: 700; font-size: {kanji_px}px; line-height: 1; color: {t["ink"]};
  padding-bottom: {int(frame*0.02)}px; }}
.seal {{ position: absolute; right: {-26 if not sq else -20}px; bottom: {-30 if not sq else -24}px; width: {62 if not sq else 50}px;
  background: {t["seal"]}; color: {t["seal_text"]}; border-radius: 6px; display: flex; flex-direction: column; align-items: center;
  padding: {8 if not sq else 6}px 0; font-family: {KANJI_FONT}; font-weight: 700; font-size: {34 if not sq else 27}px; line-height: 1.12;
  box-shadow: inset 0 0 0 3px {t["seal"]}, inset 0 0 0 4.5px rgba(255,246,236,.75); transform: rotate(-2deg); opacity: .94; }}
.seal.latin span {{ font-size: {26 if not sq else 21}px; }}
.reading {{ height: {read_h}px; display: flex; align-items: center; justify-content: center; font-family: {KANJI_FONT};
  font-size: {34 if not sq else 28}px; color: {t["sub"]}; letter-spacing: .12em; margin-top: {8 if not sq else 4}px; white-space: nowrap; }}
.headline {{ width: 940px; overflow: hidden; height: {hl_h}px; display: flex; align-items: center; justify-content: center; text-align: center;
  font-weight: 700; font-size: {hl_px}px; line-height: 1.5; letter-spacing: .02em; word-break: auto-phrase; line-break: strict; white-space: pre-line; text-wrap: balance; }}
.runners {{ width: 940px; height: {run_h}px; display: flex; flex-direction: column; align-items: center; }}
.rtitle {{ display: flex; align-items: center; gap: 18px; font-size: {26 if not sq else 22}px; color: {t["sub"]}; letter-spacing: .3em; padding-left: .3em; font-weight: 700; }}
.rline {{ display: inline-block; width: 90px; height: 1px; background: {t["line_soft"]}; }}
.rrow {{ display: flex; gap: 22px; width: 100%; justify-content: center; margin-top: {12 if not sq else 8}px; flex: 1; }}
.rcard {{ flex: 1 1 0; max-width: 300px; background: {t["card"]}; border: 1.5px solid {t["card_line"]}; border-radius: 14px;
  display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 6px 10px; min-width: 0; }}
.rk {{ font-family: {KANJI_FONT}; font-weight: 700; font-size: {96 if not sq else 74}px; line-height: 1.05; color: {t["ink"]}; }}
.rl {{ font-size: {24 if not sq else 21}px; color: {t["sub"]}; margin-top: {6 if not sq else 4}px; text-align: center; line-height: 1.3;
  max-width: 100%; overflow-wrap: anywhere; font-weight: 500; }}
.foot {{ margin-top: auto; height: {foot_h}px; display: flex; align-items: flex-end; justify-content: center; width: 100%;
  font-size: {21 if not sq else 19}px; color: {t["sub"]}; white-space: nowrap; padding-bottom: {10 if not sq else 6}px; }}
'''
    seal_cls = 'seal' + ('' if lang == 'ja' else ' latin')
    body = f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><style>{css}</style></head><body>
<div class="grain"></div><div class="border"></div><div class="border2"></div>
<div class="page">
  <div class="head">
    <div class="htitle">{esc(L['header'].format(year=year))}</div>
    <div class="hrule"></div>
    {acct_html}
  </div>
  <div class="framewrap"><div class="frame"></div><div class="kanji">{esc(char)}</div>
    <div class="{seal_cls}">{seal_html}</div></div>
  <div class="reading">{esc(reading)}</div>
  <div class="headline"><span class="hl">{esc(headline)}</span></div>
  {runners_html}
  <div class="foot">{foot}</div>
</div>
</body></html>'''
    return body, W, H


CHECKS = r'''() => {
  const bad = [];
  let out_ink = null;
  const W = document.body.clientWidth, H = document.body.clientHeight;
  if (document.body.scrollHeight > H + 1) bad.push('page overflow: ' + document.body.scrollHeight);
  const boxes = {};
  for (const sel of ['.head', '.framewrap', '.reading', '.headline', '.runners', '.foot']) {
    const el = document.querySelector(sel);
    if (!el) continue;
    const r = el.getBoundingClientRect();
    boxes[sel] = r;
    if (r.left < 0 || r.right > W || r.top < 0 || r.bottom > H) bad.push('outside page: ' + sel);
  }
  const order = ['.head', '.framewrap', '.reading', '.headline', '.runners', '.foot'];
  for (let i = 1; i < order.length; i++) {
    const a = boxes[order[i-1]], b = boxes[order[i]];
    if (a && b && b.top < a.bottom - 1) bad.push('overlap: ' + order[i-1] + ' / ' + order[i]);
  }
  document.querySelectorAll('.reading, .htitle, .name, .handle, .rl, .foot').forEach(el => {
    if (el.scrollWidth > el.clientWidth + 2 && getComputedStyle(el).textOverflow !== 'ellipsis') bad.push('text too wide: ' + el.className + ' ' + el.textContent.trim());
    const lh = parseFloat(getComputedStyle(el).lineHeight) || parseFloat(getComputedStyle(el).fontSize) * 1.5;
    if (el.scrollHeight > el.clientHeight + Math.max(4, lh * 0.3)) bad.push('text too tall: ' + el.className + ' ' + el.textContent.trim());
  });
  document.querySelectorAll('.rcard').forEach(el => {
    const r = el.getBoundingClientRect();
    el.querySelectorAll('*').forEach(k => { const q = k.getBoundingClientRect();
      if (q.bottom > r.bottom + 1 || q.right > r.right + 1 || q.left < r.left - 1) bad.push('spills out of runner card: ' + k.className); });
  });
  // glyph ink vs. seal overlap (canvas alpha of the drawn glyph)
  const glyphInk = (el) => {
    const cs = getComputedStyle(el);
    const rg = document.createRange(); rg.selectNodeContents(el);
    const t = rg.getBoundingClientRect();
    const size = parseFloat(cs.fontSize);
    const pad = Math.ceil(size * 0.6);
    const c = document.createElement('canvas');
    c.width = Math.ceil(t.width) + pad * 2; c.height = Math.ceil(t.height) + pad * 2;
    const ctx = c.getContext('2d');
    ctx.font = cs.fontWeight + ' ' + cs.fontSize + ' ' + cs.fontFamily;
    ctx.textBaseline = 'alphabetic';
    const txt = el.textContent.trim();
    const m = ctx.measureText(txt);
    // place baseline so the em box matches the range rect approximately
    const baseY = pad + (m.fontBoundingBoxAscent || size * 0.88);
    ctx.fillText(txt, pad, baseY);
    const d = ctx.getImageData(0, 0, c.width, c.height).data;
    let x0 = 1e9, y0 = 1e9, x1 = -1, y1 = -1;
    for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width; x++) {
      if (d[(y * c.width + x) * 4 + 3] > 40) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
    }
    if (x1 < 0) return null;
    return {left: t.left - pad + x0, right: t.left - pad + x1, top: t.top - pad + y0, bottom: t.top - pad + y1};
  };
  const kEl = document.querySelector('.kanji');
  const sEl = document.querySelector('.seal');
  if (kEl && sEl) {
    const ink = glyphInk(kEl);
    const sr = sEl.getBoundingClientRect();
    if (ink) {
      out_ink = ink;
      if (!(ink.right < sr.left - 6 || ink.left > sr.right + 6 || ink.bottom < sr.top - 6 || ink.top > sr.bottom + 6))
        bad.push('seal overlaps the kanji');
      const fr = document.querySelector('.frame').getBoundingClientRect();
      if (ink.left < fr.left + 8 || ink.right > fr.right - 8 || ink.top < fr.top + 8 || ink.bottom > fr.bottom - 8) bad.push('kanji ink too close to frame edge');
    }
  }
  // shrink the headline until it fits its box (long headlines)
  const hlBox = document.querySelector('.headline');
  const hl = document.querySelector('.hl');
  if (hlBox && hl) {
    let size = parseFloat(getComputedStyle(hlBox).fontSize);
    const fits = () => hl.getBoundingClientRect().height <= hlBox.clientHeight + 1 && hl.scrollWidth <= hlBox.clientWidth + 1;
    let guard = 0;
    while (!fits() && size > 20 && guard < 40) { size -= 1; hlBox.style.fontSize = size + 'px'; guard++; }
    if (!fits()) bad.push('headline does not fit');
  }
  const img = document.querySelector('.avatar');
  if (img && (!img.complete || img.naturalWidth === 0)) { img.style.display = 'none'; }
  return [...new Set(bad)];
}'''


def render(h, out, W, H, scale):
    from playwright.sync_api import sync_playwright
    exe = None
    for c in ('/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'):
        if os.path.exists(c):
            exe = c
            break
    with sync_playwright() as pw:
        try:
            b = pw.chromium.launch()
        except Exception:
            if not exe:
                raise
            b = pw.chromium.launch(executable_path=exe)
        pg = b.new_page(viewport={'width': W, 'height': H}, device_scale_factor=scale)
        pg.set_content(h, wait_until='networkidle')
        pg.evaluate('document.fonts.ready')
        pg.wait_for_timeout(150)
        issues = pg.evaluate(CHECKS)
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        pg.screenshot(path=out, clip={'x': 0, 'y': 0, 'width': W, 'height': H})
        b.close()
    return issues


def main():
    ap = argparse.ArgumentParser(description='Render a Kanji-of-the-Year card PNG.')
    ap.add_argument('input_json')
    ap.add_argument('--out', required=True)
    ap.add_argument('--aspect', default='portrait', choices=['portrait', 'square'])
    ap.add_argument('--theme', default='washi', choices=['washi', 'dark'])
    ap.add_argument('--lang', default='ja', choices=['ja', 'en'])
    ap.add_argument('--scale', type=float, default=2.0)
    ap.add_argument('--save-html', default=None)
    ap.add_argument('--cache-dir', default=None, help='avatar cache (default: next to the output)')
    a = ap.parse_args()
    d = json.load(open(a.input_json, encoding='utf-8'))
    cache = a.cache_dir or os.path.join(os.path.dirname(os.path.abspath(a.out)), '.avatar_cache')
    h, W, H = build_html(d, a.aspect, a.theme, a.lang, cache)
    if a.save_html:
        open(a.save_html, 'w', encoding='utf-8').write(h)
    issues = render(h, a.out, W, H, a.scale)
    print(json.dumps({'out': a.out, 'css_size': [W, H], 'scale': a.scale, 'issues': issues}, ensure_ascii=False))
    if issues:
        sys.exit(3)


if __name__ == '__main__':
    main()
