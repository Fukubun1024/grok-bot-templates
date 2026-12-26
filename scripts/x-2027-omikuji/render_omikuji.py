#!/usr/bin/env python3
"""Render a shrine-style "X Omikuji" fortune slip (PNG) from a generic JSON, with HTML/CSS + Playwright.

All text is drawn by the browser with installed system fonts (no image generation).

usage:
  python3 render_omikuji.py INPUT.json --out OUT.png [options]

options:
  --aspect tall|portrait   tall = 9:16 (1080x1920 CSS px), portrait = 4:5 (1080x1350 CSS px) (default tall)
  --theme shrine|dark      shrine = washi paper + vermilion border + sumi ink, dark = night-shrine dark mode (default shrine)
  --lang ja|en             labels (default ja)
  --scale N                device scale factor (default 2 -> PNG 2160x3840 or 2160x2700)
  --save-html PATH         also save the generated HTML (debug)
  --cache-dir PATH         avatar cache (default: next to the output)

INPUT.json:
{
  "year": 2027,
  "slip_number": "第二七番",                         # optional; default is the year in kanji numerals
  "account": {"name": "Display Name", "username": "handle", "avatar_url": "https://... or /local/path or empty"},
  "fortune": {"rank": "中吉", "reading": "ちゅうきち", "summary": "ひとこと総評（35〜55文字程度）"},
  "metrics": [
    {"key": "buzz", "label": "バズ運", "rating": "◎", "note": "具体的な1行"},
    {"key": "reply", "label": "リプ運", "rating": "◎", "note": "..."},
    {"key": "follower", "label": "フォロワー運", "rating": "○", "note": "..."},
    {"key": "impression", "label": "インプ運", "rating": "○", "note": "..."}
  ],
  "advice": {"lucky_angle": "...", "posting_rhythm": "...", "caution": "..."},
  "stats": {"source_year": 2026, "post_count": 6486, "period": "2026/01/01 - 2026/12/22"},   # post_count may be null
  "fetched_at": "2026-12-22 08:50 JST",
  "seal": "optional seal text override"
}
Nothing is invented: missing optional values are simply left out.
Prints a JSON report with layout issues (overflow / overlap / clipping). Exit code 3 if issues remain.
"""
import argparse, base64, hashlib, html, json, mimetypes, os, re, sys, urllib.request

LABELS = {
    'ja': {
        'title': '{year} Xおみくじ',
        'fortune_label': '運　勢',
        'metrics_title': 'Xの運勢',
        'advice_title': 'お告げ',
        'lucky_angle': '{year}年のラッキー切り口',
        'posting_rhythm': 'おすすめの投稿リズム',
        'caution': '気をつけること',
        'count': '{year}年の公開ポスト {n}件の傾向より占いました',
        'period_only': '{year}年の公開ポストの傾向より占いました（{period}）',
        'generic': '{year}年の公開ポストの傾向より占いました',
        'fetched': '取得: {at}',
        'seal': '運勢',
        'default_metrics': {'buzz': 'バズ運', 'reply': 'リプ運', 'follower': 'フォロワー運', 'impression': 'インプ運'},
    },
    'en': {
        'title': '{year} X OMIKUJI',
        'fortune_label': 'FORTUNE',
        'metrics_title': 'X FORTUNES',
        'advice_title': 'GUIDANCE',
        'lucky_angle': 'Lucky angle for {year}',
        'posting_rhythm': 'Suggested posting rhythm',
        'caution': 'Watch out for',
        'count': 'Read from the trends of {n} public posts in {year}',
        'period_only': 'Read from public posts in {year} ({period})',
        'generic': 'Read from public posts in {year}',
        'fetched': 'Read: {at}',
        'seal': '運勢',
        'default_metrics': {'buzz': 'Buzz', 'reply': 'Replies', 'follower': 'Followers', 'impression': 'Impressions'},
    },
}

THEMES = {
    'shrine': dict(
        bg='#f8f4ea', paper='#fbf8f0', ink='#1a1816', sub='#575047', verm='#b83227', verm_deep='#9e2a20',
        band_text='#fdf8ee', gold='#a9833a', line='rgba(184,50,39,.55)', line_soft='rgba(184,50,39,.28)',
        cell='rgba(255,253,247,.62)', rank='#b83227', rating='#b83227', seal='#b83227', seal_text='#fdf8ee',
        frame_soft='rgba(184,50,39,.35)', grain='0.06', blend='multiply', shadow='rgba(90,50,20,.10)',
        badge_bg='#fdf8ee', badge_text='#b83227'),
    'dark': dict(
        bg='#0f1419', paper='#18202b', ink='#f5f7fa', sub='#a7b0bb', verm='#e0533c', verm_deep='#c9442f',
        band_text='#fff4ea', gold='#ffd400', line='rgba(224,83,60,.75)', line_soft='rgba(224,83,60,.34)',
        cell='rgba(255,255,255,.025)', rank='#ff6a4f', rating='#ffd400', seal='#e0533c', seal_text='#fff4ea',
        frame_soft='rgba(255,212,0,.35)', grain='0.035', blend='screen', shadow='rgba(0,0,0,.5)',
        badge_bg='#0f1419', badge_text='#ffd400'),
}

SERIF = '"Noto Serif CJK JP", "BIZ UDPMincho", "Sawarabi Mincho", serif'
SANS = '"Noto Sans CJK JP", "Noto Serif CJK JP", sans-serif'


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
        return str(n)


def build_html(d, aspect, theme, lang, cache_dir):
    t = THEMES[theme]
    L = LABELS[lang]
    year = d.get('year') or 2027
    acct = d.get('account') or {}
    name = acct.get('name') or ''
    user = (acct.get('username') or '').lstrip('@')
    avatar = load_image(acct.get('avatar_url'), cache_dir)
    slip = (d.get('slip_number') or '').strip() or ('第' + kanzen(year) + '番' if lang == 'ja' else 'No. ' + str(year))
    f = d.get('fortune') or {}
    rank = (f.get('rank') or '').strip()
    reading = (f.get('reading') or '').strip()
    summary = (f.get('summary') or '').strip()
    metrics = [m for m in (d.get('metrics') or []) if isinstance(m, dict)][:4]
    adv = d.get('advice') or {}
    stats = d.get('stats') or {}
    src_year = stats.get('source_year') or (int(year) - 1 if str(year).isdigit() else year)
    pc = stats.get('post_count')
    period = stats.get('period') or ''
    fetched = d.get('fetched_at') or ''
    seal = (d.get('seal') or L['seal']).strip()

    tall = aspect == 'tall'
    W, H = (1080, 1920) if tall else (1080, 1350)

    # geometry
    if tall:
        g = dict(inset=26, inset2=36, pad_x=66, band_top=58, band_h=118, band_fs=62, badge_fs=30,
                 acct_h=104, av=70, name_fs=36, handle_fs=30,
                 fbox_h=530, flabel_fs=30, rank_fs=236, read_fs=36, sum_fs=42, sum_h=136,
                 mtitle_h=54, mtitle_fs=30, grid_h=430, cell_label_fs=38, rating_fs=92, note_fs=30,
                 atitle_h=52, atitle_fs=30, adv_h=0, adv_label_fs=31, adv_text_fs=34,
                 foot_h=64, foot_fs=23, seal_w=64, seal_fs=34, bottom=52)
    else:
        g = dict(inset=20, inset2=29, pad_x=62, band_top=44, band_h=92, band_fs=50, badge_fs=25,
                 acct_h=72, av=56, name_fs=31, handle_fs=26,
                 fbox_h=356, flabel_fs=25, rank_fs=146, read_fs=28, sum_fs=34, sum_h=104,
                 mtitle_h=40, mtitle_fs=25, grid_h=308, cell_label_fs=31, rating_fs=60, note_fs=24,
                 atitle_h=38, atitle_fs=25, adv_h=0, adv_label_fs=25, adv_text_fs=28,
                 foot_h=46, foot_fs=20, seal_w=50, seal_fs=27, bottom=38)

    rank_len = len(rank)
    rank_fs = g['rank_fs'] if rank_len <= 2 else int(g['rank_fs'] * (0.78 if rank_len == 3 else 0.6))

    # header
    title = L['title'].format(year=kanzen(year) if lang == 'ja' else year)
    badge_html = f'<div class="badge">{esc(slip)}</div>' if slip else ''

    avatar_html = f'<img class="avatar" src="{avatar}" alt="">' if avatar else ''
    badge_left = f'<div class="badge ghost">{esc(slip)}</div>' if slip else ''
    acct_html = ''
    if name or user or slip:
        acct_html = f'''<div class="acct">{badge_left}{avatar_html}
          {f'<div class="name">{esc(name)}</div>' if name else ''}
          {f'<div class="handle">@{esc(user)}</div>' if user else ''}{badge_html}</div>'''

    seal_html = ''.join(f'<span>{esc(c)}</span>' for c in seal)

    # metrics grid
    cells = ''
    for m in metrics:
        key = m.get('key') or ''
        label = (m.get('label') or L['default_metrics'].get(key, '')).strip()
        rating = (m.get('rating') or '').strip()
        note = (m.get('note') or '').strip()
        cells += f'''<div class="cell"><div class="ctop"><div class="clabel">{esc(label)}</div>
          <div class="crating fit">{esc(rating)}</div></div>
          <div class="cnote fitbox"><span class="fit">{esc(note)}</span></div></div>'''
    metrics_html = ''
    if metrics:
        metrics_html = f'''<div class="stitle mtitle"><span class="sline"></span><span>{esc(L['metrics_title'])}</span><span class="sline"></span></div>
        <div class="grid n{len(metrics)}">{cells}</div>'''

    rows = ''
    for key in ('lucky_angle', 'posting_rhythm', 'caution'):
        val = (adv.get(key) or '').strip()
        if not val:
            continue
        rows += f'''<div class="arow"><div class="alabel">{esc(L[key].format(year=year))}</div>
          <div class="atext fitbox"><span class="fit">{esc(val)}</span></div></div>'''
    advice_html = ''
    if rows:
        advice_html = f'''<div class="stitle atitle"><span class="sline"></span><span>{esc(L['advice_title'])}</span><span class="sline"></span></div>
        <div class="advice">{rows}</div>'''

    # footer
    fp = []
    if pc not in (None, ''):
        fp.append(L['count'].format(year=src_year, n=fmt_count(pc)))
    elif period:
        fp.append(L['period_only'].format(year=src_year, period=period))
    else:
        fp.append(L['generic'].format(year=src_year))
    if fetched:
        fp.append(L['fetched'].format(at=fetched))
    sep = '<span class="dot"> ・ </span>' if lang == 'ja' else '<span class="dot"> · </span>'
    foot = sep.join(esc(x) for x in fp)

    css = f'''
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ width: {W}px; height: {H}px; overflow: hidden; }}
body {{ background: {t["bg"]}; color: {t["ink"]}; font-family: {SANS}; position: relative; }}
.grain {{ position: absolute; inset: 0; pointer-events: none; opacity: {t["grain"]};
  background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='320' height='320'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='3' stitchTiles='stitch'/><feColorMatrix type='saturate' values='0'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>");
  mix-blend-mode: {t["blend"]}; }}
.fibers {{ position: absolute; inset: 0; pointer-events: none; opacity: {0.05 if theme == 'shrine' else 0.03};
  background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='600' height='600'><filter id='f'><feTurbulence type='fractalNoise' baseFrequency='0.012 0.35' numOctaves='2' stitchTiles='stitch'/><feColorMatrix type='saturate' values='0'/></filter><rect width='100%' height='100%' filter='url(%23f)'/></svg>");
  mix-blend-mode: {t["blend"]}; }}
.border {{ position: absolute; inset: {g["inset"]}px; border: {5 if tall else 4}px solid {t["verm"]}; pointer-events: none; }}
.border2 {{ position: absolute; inset: {g["inset2"]}px; border: 1.5px solid {t["verm"]}; pointer-events: none; opacity: .85; }}
.corner {{ position: absolute; width: {34 if tall else 26}px; height: {34 if tall else 26}px; border: 2px solid {t["gold"]}; pointer-events: none; }}
.page {{ position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center;
  padding: {g["band_top"]}px {g["pad_x"]}px {g["bottom"]}px; }}
.band {{ position: relative; width: 100%; height: {g["band_h"]}px; flex: none; background: {t["verm"]};
  display: flex; align-items: center; justify-content: center;
  box-shadow: inset 0 0 0 3px {t["verm"]}, inset 0 0 0 5px rgba(253,248,238,.55), 0 4px 14px {t["shadow"]}; }}
.band.has-slip::before, .band.has-slip::after {{ display: none; }}
.band::before, .band::after {{ content: ''; position: absolute; top: 50%; width: {18 if tall else 14}px; height: {18 if tall else 14}px;
  border: 2px solid {t["gold"]}; transform: translateY(-50%) rotate(45deg); }}
.band::before {{ left: {30 if tall else 24}px; }}
.band::after {{ right: {30 if tall else 24}px; }}
.btitle {{ font-family: {SERIF}; font-weight: 700; font-size: {g["band_fs"]}px; color: {t["band_text"]};
  letter-spacing: {'.14em' if lang == 'ja' else '.10em'}; padding-left: {'.14em' if lang == 'ja' else '.10em'}; white-space: nowrap; }}
.badge.ghost {{ left: 0; right: auto; visibility: hidden; }}
.badge {{ position: absolute; right: 0; top: 50%; transform: translateY(-50%);
  background: transparent; color: {t["verm"]}; border-color: {t["verm"]} !important; font-family: {SERIF}; font-weight: 700; font-size: {g["badge_fs"]}px;
  padding: {6 if tall else 4}px {12 if tall else 9}px; border-radius: 4px; white-space: nowrap; letter-spacing: .06em;
  line-height: 1.2; border: 1.5px solid {t['verm_deep']}; }}
.acct {{ position: relative; width: 100%; height: {g["acct_h"]}px; flex: none; display: flex; align-items: center; justify-content: center; gap: 18px; max-width: 100%; }}
.avatar {{ width: {g["av"]}px; height: {g["av"]}px; border-radius: 50%; object-fit: cover; border: 2.5px solid {t["verm"]}; }}
.name {{ font-weight: 700; font-size: {g["name_fs"]}px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: {440 if tall else 420}px; min-width: 0; }}
.handle {{ font-size: {g["handle_fs"]}px; color: {t["sub"]}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 300px; }}
.fbox {{ position: relative; width: 100%; height: {g["fbox_h"]}px; flex: none; background: {t["paper"]};
  border: 3px solid {t["verm"]}; display: flex; flex-direction: column; align-items: center; justify-content: flex-start;
  padding: {18 if tall else 12}px {40 if tall else 30}px {14 if tall else 8}px;
  box-shadow: inset 0 0 0 8px {t["paper"]}, inset 0 0 0 9.5px {t["line_soft"]}, 0 6px 20px {t["shadow"]}; }}
.flabel {{ font-family: {SERIF}; font-weight: 700; font-size: {g["flabel_fs"]}px; color: {t["verm"]}; letter-spacing: .3em; padding-left: .3em;
  border-bottom: 2px solid {t["line_soft"]}; padding-bottom: 4px; white-space: nowrap; }}
.rank {{ flex: 1; display: flex; align-items: center; justify-content: center; font-family: {SERIF}; font-weight: 700;
  font-size: {rank_fs}px; line-height: 1; color: {t["rank"]}; letter-spacing: .08em; padding-left: .08em; white-space: nowrap; }}
.reading {{ font-family: {SERIF}; font-size: {g["read_fs"]}px; color: {t["sub"]}; letter-spacing: .2em; padding-left: .2em; white-space: nowrap;
  height: {int(g["read_fs"] * 1.5)}px; display: flex; align-items: center; }}
.summary {{ width: 100%; height: {g["sum_h"]}px; overflow: hidden; display: flex; align-items: center; justify-content: center; text-align: center;
  font-family: {SERIF}; font-weight: 600; font-size: {g["sum_fs"]}px; line-height: 1.5; word-break: auto-phrase; line-break: strict;
  text-wrap: balance; white-space: pre-line; margin-top: {6 if tall else 2}px; }}
.fseal {{ position: absolute; right: {34 if tall else 26}px; top: {30 if tall else 22}px; width: {g["seal_w"]}px;
  background: {t["seal"]}; color: {t["seal_text"]}; border-radius: 6px; display: flex; flex-direction: column; align-items: center;
  padding: {8 if tall else 6}px 0; font-family: {SERIF}; font-weight: 700; font-size: {g["seal_fs"]}px; line-height: 1.12;
  box-shadow: inset 0 0 0 3px {t["seal"]}, inset 0 0 0 4.5px rgba(255,246,236,.75); transform: rotate(-3deg); opacity: .92; }}
.fseal.latin {{ writing-mode: horizontal-tb; }}
.stitle {{ width: 100%; display: flex; align-items: center; justify-content: center; gap: 20px; flex: none;
  font-family: {SERIF}; font-weight: 700; color: {t["verm"]}; letter-spacing: .3em; padding-left: .3em; }}
.mtitle {{ height: {g["mtitle_h"]}px; font-size: {g["mtitle_fs"]}px; }}
.atitle {{ height: {g["atitle_h"]}px; font-size: {g["atitle_fs"]}px; }}
.sline {{ display: inline-block; width: {150 if tall else 120}px; height: 1.5px; background: {t["line"]}; }}
.grid {{ width: 100%; height: {g["grid_h"]}px; flex: none; display: grid; grid-template-columns: 1fr 1fr; grid-auto-rows: 1fr;
  border: 2px solid {t["verm"]}; background: {t["cell"]}; }}
.grid.n3, .grid.n1 {{ grid-template-columns: 1fr; }}
.cell {{ position: relative; display: flex; flex-direction: column; justify-content: center; min-width: 0; min-height: 0;
  padding: {14 if tall else 6}px {30 if tall else 22}px; }}
.cell:nth-child(odd) {{ border-right: 1.5px solid {t["line"]}; }}
.cell:nth-child(-n+2) {{ border-bottom: 1.5px solid {t["line"]}; }}
.grid.n3 .cell {{ border-right: none; }}
.ctop {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; }}
.clabel {{ font-family: {SERIF}; font-weight: 700; font-size: {g["cell_label_fs"]}px; letter-spacing: .08em; white-space: nowrap; }}
.crating {{ font-family: {SERIF}; font-weight: 700; font-size: {g["rating_fs"]}px; line-height: 1; color: {t["rating"]}; white-space: nowrap; }}
.cnote {{ margin-top: {8 if tall else 4}px; height: {int(g["note_fs"] * 1.45 * 3) + 2}px; display: flex; align-items: flex-start; overflow: hidden; }}
.cnote .fit {{ font-size: {g["note_fs"]}px; line-height: 1.45; color: {t["ink"]}; word-break: auto-phrase; line-break: strict; font-weight: 500; }}
.advice {{ width: 100%; flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column; border-top: 2px solid {t["verm"]}; border-bottom: 2px solid {t["verm"]}; }}
.arow {{ flex: 1 1 0; min-height: 0; display: flex; flex-direction: column; align-items: stretch; justify-content: center; gap: {6 if tall else 3}px; padding: {10 if tall else 5}px {18 if tall else 14}px; }}
.arow + .arow {{ border-top: 1.5px solid {t["line"]}; }}
.alabel {{ flex: none; width: auto; font-family: {SERIF}; font-weight: 700; font-size: {g["adv_label_fs"]}px; color: {t["verm"]};
  line-height: 1.35; letter-spacing: .02em; white-space: nowrap; display: flex; align-items: center; gap: 12px; }}
.alabel::before {{ content: ''; display: inline-block; width: .62em; height: .62em; background: {t["verm"]}; transform: rotate(45deg); flex: none; margin: 0 4px; }}
.atext {{ flex: 0 1 auto; min-width: 0; width: 100%; display: flex; align-items: center; overflow: hidden; }}
.atext .fit {{ font-size: {g["adv_text_fs"]}px; line-height: 1.45; font-weight: 500; word-break: auto-phrase; line-break: strict; white-space: pre-line; text-wrap: balance; padding-left: {44 if tall else 36}px; }}
.foot {{ width: 100%; height: {g["foot_h"]}px; flex: none; display: flex; align-items: flex-end; justify-content: center;
  font-size: {g["foot_fs"]}px; color: {t["sub"]}; white-space: nowrap; }}
'''
    ci = g['inset2'] + 8
    corners = ''.join(
        f'<div class="corner" style="{v};{h_}{""}"></div>' for v, h_ in (
            (f'top:{ci}px', f'left:{ci}px;border-right:none;border-bottom:none'),
            (f'top:{ci}px', f'right:{ci}px;border-left:none;border-bottom:none'),
            (f'bottom:{ci}px', f'left:{ci}px;border-right:none;border-top:none'),
            (f'bottom:{ci}px', f'right:{ci}px;border-left:none;border-top:none')))

    body = f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><style>{css}</style></head><body>
<div class="grain"></div><div class="fibers"></div>
<div class="border"></div><div class="border2"></div>{corners}
<div class="page">
  <div class="band"><div class="btitle">{esc(title)}</div></div>
  {acct_html if acct_html else '<div class="acct"></div>'}
  <div class="fbox">
    <div class="flabel">{esc(L['fortune_label'])}</div>
    <div class="rank">{esc(rank)}</div>
    <div class="reading">{esc(reading)}</div>
    <div class="summary fitbox"><span class="fit">{esc(summary)}</span></div>
    <div class="fseal">{seal_html}</div>
  </div>
  {metrics_html}
  {advice_html}
  <div class="foot">{foot}</div>
</div>
</body></html>'''
    return body, W, H


CHECKS = r'''() => {
  const bad = [];
  const fitted = {};
  const W = document.body.clientWidth, H = document.body.clientHeight;
  if (document.body.scrollHeight > H + 1) bad.push('page overflow: ' + document.body.scrollHeight);
  const secs = ['.band', '.acct', '.fbox', '.mtitle', '.grid', '.atitle', '.advice', '.foot'];
  const boxes = {};
  for (const sel of secs) {
    const el = document.querySelector(sel);
    if (!el) continue;
    const r = el.getBoundingClientRect();
    boxes[sel] = r;
    if (r.left < 0 || r.right > W || r.top < 0 || r.bottom > H) bad.push('outside page: ' + sel);
    const b2 = document.querySelector('.border2').getBoundingClientRect();
    if (r.left < b2.left || r.right > b2.right) bad.push('crosses inner border: ' + sel);
  }
  const present = secs.filter(s => boxes[s]);
  for (let i = 1; i < present.length; i++) {
    const a = boxes[present[i-1]], b = boxes[present[i]];
    if (b.top < a.bottom - 1) bad.push('overlap: ' + present[i-1] + ' / ' + present[i]);
  }
  if (boxes['.foot'] && boxes['.foot'].bottom > document.querySelector('.border2').getBoundingClientRect().bottom)
    bad.push('footer crosses inner border');
  // auto-fit: shrink text inside fit boxes until it fits (long lines)
  document.querySelectorAll('.fitbox').forEach((box, i) => {
    const el = box.querySelector('.fit');
    if (!el) return;
    let size = parseFloat(getComputedStyle(el).fontSize);
    const start = size;
    const fits = () => el.getBoundingClientRect().height <= box.clientHeight + 1 && el.scrollWidth <= box.clientWidth + 1;
    let guard = 0;
    while (!fits() && size > 16 && guard < 40) { size -= 1; el.style.fontSize = size + 'px'; guard++; }
    if (size !== start) fitted[box.className + '#' + i] = [start, size];
    if (!fits()) bad.push('text does not fit: ' + box.className + ' ' + el.textContent.trim());
  });
  // single-line elements must not overflow
  document.querySelectorAll('.btitle, .name, .handle, .reading, .flabel, .clabel, .crating, .alabel, .foot, .badge, .stitle').forEach(el => {
    if (el.scrollWidth > el.clientWidth + 2 && getComputedStyle(el).textOverflow !== 'ellipsis') bad.push('text too wide: ' + el.className + ' ' + el.textContent.trim());
    const lh = parseFloat(getComputedStyle(el).lineHeight) || parseFloat(getComputedStyle(el).fontSize) * 1.5;
    if (el.scrollHeight > el.clientHeight + Math.max(4, lh * 0.35)) bad.push('text too tall: ' + el.className + ' ' + el.textContent.trim());
  });
  // badge must not overlap the title
  const badge = document.querySelector('.badge:not(.ghost)'), bt = document.querySelector('.acct .handle') || document.querySelector('.acct .name');
  if (badge && bt) {
    const rg = document.createRange(); rg.selectNodeContents(bt);
    const tr = rg.getBoundingClientRect(), br = badge.getBoundingClientRect();
    if (!(tr.right < br.left - 8 || tr.left > br.right + 8)) bad.push('slip badge overlaps the account name');
  }
  document.querySelectorAll('.arow').forEach(row => {
    const l = row.querySelector('.alabel'), t = row.querySelector('.atext .fit');
    if (l && t) { const rg = document.createRange(); rg.selectNodeContents(l); const lr = rg.getBoundingClientRect();
      const tr = t.getBoundingClientRect();
      if (lr.bottom > tr.top + 1) bad.push('advice label overlaps its text: ' + l.textContent.trim()); }
  });
  // children inside their containers
  const inside = (child, box, label) => {
    const c = child.getBoundingClientRect(), b = box.getBoundingClientRect();
    if (c.bottom > b.bottom + 1 || c.top < b.top - 1 || c.right > b.right + 1 || c.left < b.left - 1) bad.push('spills out: ' + label);
  };
  document.querySelectorAll('.cell').forEach(cell => cell.querySelectorAll('.clabel, .crating, .cnote').forEach(k => inside(k, cell, k.className)));
  document.querySelectorAll('.arow').forEach(row => row.querySelectorAll('.alabel, .atext').forEach(k => inside(k, row, k.className)));
  const fb = document.querySelector('.fbox');
  if (fb) fb.querySelectorAll('.flabel, .rank, .reading, .summary').forEach(k => inside(k, fb, k.className));
  // seal vs rank ink (canvas alpha of the drawn glyphs)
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
    const txt = el.textContent.trim();
    const m = ctx.measureText(txt);
    const baseY = pad + (m.fontBoundingBoxAscent || size * 0.88);
    ctx.fillText(txt, pad, baseY);
    const dd = ctx.getImageData(0, 0, c.width, c.height).data;
    let x0 = 1e9, y0 = 1e9, x1 = -1, y1 = -1;
    for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width; x++) {
      if (dd[(y * c.width + x) * 4 + 3] > 40) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
    }
    if (x1 < 0) return null;
    return {left: t.left - pad + x0, right: t.left - pad + x1 + 1, top: t.top - pad + y0, bottom: t.top - pad + y1 + 1};
  };
  const rankEl = document.querySelector('.rank'), seal = document.querySelector('.fseal');
  if (rankEl && seal && rankEl.textContent.trim()) {
    const ink = glyphInk(rankEl), sr = seal.getBoundingClientRect();
    if (ink && !(ink.right < sr.left - 6 || ink.left > sr.right + 6 || ink.bottom < sr.top - 6 || ink.top > sr.bottom + 6))
      bad.push('seal overlaps the fortune rank');
  }
  if (seal && fb) inside(seal, fb, 'seal');
  const img = document.querySelector('.avatar');
  if (img && (!img.complete || img.naturalWidth === 0)) { img.style.display = 'none'; }
  return {issues: [...new Set(bad)], auto_fit: fitted};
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
        report = pg.evaluate(CHECKS)
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        pg.screenshot(path=out, clip={'x': 0, 'y': 0, 'width': W, 'height': H})
        b.close()
    return report


def main():
    ap = argparse.ArgumentParser(description='Render a shrine-style X omikuji slip PNG.')
    ap.add_argument('input_json')
    ap.add_argument('--out', required=True)
    ap.add_argument('--aspect', default='tall', choices=['tall', 'portrait'])
    ap.add_argument('--theme', default='shrine', choices=['shrine', 'dark'])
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
    rep = render(h, a.out, W, H, a.scale)
    print(json.dumps({'out': a.out, 'css_size': [W, H], 'scale': a.scale, 'issues': rep['issues'], 'auto_fit': rep['auto_fit']}, ensure_ascii=False))
    if rep['issues']:
        sys.exit(3)


if __name__ == '__main__':
    main()
