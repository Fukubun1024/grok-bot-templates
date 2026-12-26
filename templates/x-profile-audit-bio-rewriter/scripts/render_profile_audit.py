#!/usr/bin/env python3
"""Render an X profile audit (profile diagnosis) card PNG from a generic JSON, with HTML/CSS + Playwright.

All text is drawn by the browser with installed system fonts (no image generation).

usage:
  python3 render_profile_audit.py INPUT.json --out OUT.png [options]

options:
  --aspect portrait|square   portrait = 4:5 (1080x1350 CSS px), square = 1:1 (1080x1080 CSS px) (default portrait)
  --theme dark|light         dark = X-native dark, light = clean white editorial (default dark)
  --lang ja|en               labels (default ja)
  --scale N                  device scale factor (default 2 -> PNG 2160x2700 or 2160x2160)
  --save-html PATH           also save the generated HTML (debug)
  --cache-dir PATH           avatar cache (default: next to the output)

INPUT.json:
{
  "account": {"name": "Display Name", "username": "handle", "avatar_url": "https://... or /local/path or empty",
              "followers": 12345, "following": 456},
  "overall": {"score": 84, "rank": "A", "headline": "ひとこと総評（28〜44文字程度）"},
  "axes": [
    {"key": "alignment", "label": "投稿との一致度", "score": 22, "max": 25, "note": "短い根拠1行（16〜28文字）"},
    {"key": "impression", "label": "第一印象の伝わりやすさ", "score": 21, "max": 25, "note": "短い根拠1行"},
    {"key": "target", "label": "誰向けかの明確さ", "score": 20, "max": 25, "note": "短い根拠1行"},
    {"key": "follow_reason", "label": "フォロー理由の強さ", "score": 21, "max": 25, "note": "短い根拠1行"}
  ],
  "strengths": ["良い点1（18〜30文字）", "良い点2（18〜30文字）"],
  "gaps": ["惜しい点・伸びしろ1（18〜30文字）", "惜しい点・伸びしろ2（18〜30文字）"],
  "bio_tip": "Bio改善のいちばん効く一手（28〜46文字）",
  "stats": {"analyzed_posts": 80, "period": "直近80件"},
  "fetched_at": "2026-12-24 08:15 JST"
}
Nothing is invented: missing optional values are simply left out.
Prints a JSON report with layout issues (overflow / overlap / clipping). Exit code 3 if issues remain.
"""
import argparse, base64, hashlib, html, json, math, mimetypes, os, re, sys, urllib.request

LABELS = {
    'ja': {
        'badge': 'Xプロフィール診断レポート',
        'followers': 'フォロワー', 'following': 'フォロー中',
        'overall': '総合スコア', 'rank': 'ランク', 'of100': '/ 100',
        'axes_title': '4つの診断ポイント',
        'strengths': '良い点', 'gaps': '惜しい点・伸びしろ',
        'tip': 'Bio改善のポイント',
        'axes': {'alignment': '投稿との一致度', 'impression': '第一印象の伝わりやすさ',
                 'target': '誰向けかの明確さ', 'follow_reason': 'フォロー理由の強さ'},
        'count_period': '{period}の公開ポストとプロフィールより診断',
        'count': '直近{n}件の公開ポストとプロフィールより診断',
        'profile_only': '公開プロフィールと公開ポストより診断',
        'fetched': '取得: {at}',
    },
    'en': {
        'badge': 'X PROFILE AUDIT REPORT',
        'followers': 'Followers', 'following': 'Following',
        'overall': 'OVERALL SCORE', 'rank': 'RANK', 'of100': '/ 100',
        'axes_title': 'FOUR AUDIT AXES',
        'strengths': 'STRENGTHS', 'gaps': 'ROOM TO GROW',
        'tip': 'TOP BIO FIX',
        'axes': {'alignment': 'Match with posts', 'impression': 'First impression',
                 'target': 'Clarity of audience', 'follow_reason': 'Reason to follow'},
        'count_period': 'Audited from public posts ({period}) and the profile',
        'count': 'Audited from the latest {n} public posts and the profile',
        'profile_only': 'Audited from the public profile and public posts',
        'fetched': 'Read: {at}',
    },
}

THEMES = {
    'dark': dict(
        bg='#0f1419', card='#19222d', border='#2a3644', ink='#eff3f4', muted='#8b98a5',
        blue='#1d9bf0', gold='#ffd400', emerald='#00ba7c', amber='#f59e0b',
        track='#2a3644', ring_track='#243140', pill='rgba(29,155,240,.14)', pill_border='rgba(29,155,240,.45)',
        good_bg='rgba(0,186,124,.08)', good_border='rgba(0,186,124,.38)',
        gap_bg='rgba(245,158,11,.08)', gap_border='rgba(245,158,11,.38)',
        tip_bg='rgba(29,155,240,.10)', tip_border='rgba(29,155,240,.45)',
        rank_text='#0f1419', shadow='none',
    ),
    'light': dict(
        bg='#f7f9fb', card='#ffffff', border='#dbe3ea', ink='#0f1419', muted='#536471',
        blue='#1d9bf0', gold='#b8860b', emerald='#00875a', amber='#c2740a',
        track='#e6ecf1', ring_track='#e6ecf1', pill='rgba(29,155,240,.10)', pill_border='rgba(29,155,240,.40)',
        good_bg='#f1fbf7', good_border='rgba(0,135,90,.35)',
        gap_bg='#fff8ee', gap_border='rgba(194,116,10,.35)',
        tip_bg='#f0f8fe', tip_border='rgba(29,155,240,.40)',
        rank_text='#ffffff', shadow='0 2px 10px rgba(15,20,25,.05)',
    ),
}

SANS = '"Noto Sans CJK JP", "BIZ UDPGothic", "Noto Sans", sans-serif'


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


def fmt_num(n):
    if n is None or n == '':
        return None
    try:
        return f'{int(n):,}'
    except Exception:
        return str(n)


def num(v, default=None):
    try:
        return float(v)
    except Exception:
        return default


def rank_for(score):
    if score is None:
        return ''
    return 'S' if score >= 90 else 'A' if score >= 80 else 'B' if score >= 65 else 'C'


def axis_color(t, ratio):
    if ratio >= 0.8:
        return t['emerald']
    if ratio >= 0.6:
        return t['blue']
    return t['amber']


def build_html(d, aspect, theme, lang, cache_dir):
    t = THEMES[theme]
    L = LABELS[lang]
    W, H = 1080, (1350 if aspect == 'portrait' else 1080)
    sq = aspect == 'square'
    acct = d.get('account') or {}
    overall = d.get('overall') or {}
    axes = d.get('axes') or []
    strengths = [s for s in (d.get('strengths') or []) if str(s).strip()][:3]
    gaps = [s for s in (d.get('gaps') or []) if str(s).strip()][:3]
    tip = d.get('bio_tip') or ''
    stats = d.get('stats') or {}
    fetched = d.get('fetched_at')

    score = num(overall.get('score'))
    score_i = int(round(score)) if score is not None else None
    rank = str(overall.get('rank') or rank_for(score)).strip()
    rank_color = {'S': t['gold'], 'A': t['blue'], 'B': t['emerald'], 'C': t['amber']}.get(rank.upper(), t['blue'])
    headline = overall.get('headline') or ''

    # sizes
    g = dict(
        pad=32 if not sq else 28,
        av=112 if not sq else 92,
        name=40 if not sq else 34,
        handle=27 if not sq else 23,
        badge=25 if not sq else 22,
        ring=196 if not sq else 168,
        score=76 if not sq else 62,
        headline=35 if not sq else 30,
        axis_label=31 if not sq else 26,
        axis_note=23 if not sq else 20,
        axis_score=32 if not sq else 27,
        card_title=29 if not sq else 25,
        bullet=27 if not sq else 22,
        tip_label=24 if not sq else 21,
        tip=32 if not sq else 26,
        foot=22 if not sq else 19,
        gap=14 if not sq else 10,
    )

    avatar = load_image(acct.get('avatar_url'), cache_dir)
    avatar_html = f'<img class="avatar" src="{avatar}" alt="">' if avatar else ''
    name = acct.get('name') or ''
    handle = str(acct.get('username') or '').lstrip('@')
    fol, fing = fmt_num(acct.get('followers')), fmt_num(acct.get('following'))
    pills = []
    if fol is not None:
        pills.append(f'<span class="pill"><b>{esc(fol)}</b> {esc(L["followers"])}</span>')
    if fing is not None:
        pills.append(f'<span class="pill"><b>{esc(fing)}</b> {esc(L["following"])}</span>')
    pills_html = f'<div class="pills">{"".join(pills)}</div>' if pills else ''

    # ring
    R = g['ring']
    sw = 20 if not sq else 17
    rad = (R - sw) / 2 - 2
    circ = 2 * math.pi * rad
    frac = max(0.0, min(1.0, (score or 0) / 100.0))
    dash = circ * frac
    ring_color = rank_color
    ring_svg = f'''<svg class="ring" width="{R}" height="{R}" viewBox="0 0 {R} {R}">
      <circle cx="{R/2}" cy="{R/2}" r="{rad:.2f}" fill="none" stroke="{t['ring_track']}" stroke-width="{sw}"/>
      <circle class="ringprog" cx="{R/2}" cy="{R/2}" r="{rad:.2f}" fill="none" stroke="{ring_color}" stroke-width="{sw}"
        stroke-linecap="round" stroke-dasharray="{dash:.2f} {circ:.2f}" transform="rotate(-90 {R/2} {R/2})"/>
    </svg>'''
    score_txt = str(score_i) if score_i is not None else '—'
    rank_html = f'<div class="rankpill" style="background:{rank_color}">{esc(L["rank"])} {esc(rank)}</div>' if rank else ''

    # axes
    axis_rows = []
    for ax in axes[:4]:
        s = num(ax.get('score'), 0) or 0
        mx = num(ax.get('max'), 25) or 25
        ratio = max(0.0, min(1.0, s / mx if mx else 0))
        col = axis_color(t, ratio)
        label = ax.get('label') or L['axes'].get(ax.get('key'), '')
        note = ax.get('note') or ''
        s_txt = str(int(s)) if float(s).is_integer() else str(s)
        m_txt = str(int(mx)) if float(mx).is_integer() else str(mx)
        axis_rows.append(f'''<div class="axis">
          <div class="alabel">{esc(label)}</div>
          <div class="abar"><div class="afill" style="width:{ratio*100:.1f}%;background:{col}"></div></div>
          <div class="ascore"><b style="color:{col}">{esc(s_txt)}</b><span>/{esc(m_txt)}</span></div>
          <div class="anote fitbox"><span class="fit">{esc(note)}</span></div>
        </div>''')

    def bullets(items):
        return ''.join(f'<li><span class="dot"></span><span class="btext fitbox"><span class="fit">{esc(x)}</span></span></li>' for x in items)

    # footer
    parts = []
    n = stats.get('analyzed_posts')
    period = stats.get('period')
    if n not in (None, ''):
        try:
            parts.append(L['count'].format(n=f'{int(n):,}'))
        except Exception:
            parts.append(L['count'].format(n=n))
    elif period:
        parts.append(L['count_period'].format(period=period))
    else:
        parts.append(L['profile_only'])
    if fetched:
        parts.append(L['fetched'].format(at=fetched))
    footer = ' ・ '.join(parts) if lang == 'ja' else ' · '.join(parts)

    css = f'''
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: {t['bg']}; }}
body {{ font-family: {SANS}; color: {t['ink']}; -webkit-font-smoothing: antialiased; }}
.page {{ width: {W}px; height: {H}px; padding: {g['pad']}px; display: flex; flex-direction: column; gap: {g['gap']}px; overflow: hidden; }}
.page > * {{ flex-shrink: 0; }}
.page > .two {{ flex-shrink: 0; }}
.card {{ background: {t['card']}; border: 1.5px solid {t['border']}; border-radius: 26px; box-shadow: {t['shadow']}; }}

/* header */
.head {{ display: flex; flex-direction: column; gap: 0; padding: 0 6px; }}
.acctrow {{ display: flex; align-items: center; gap: {22 if not sq else 18}px; width: 100%; }}
.avatar {{ width: {g['av']}px; height: {g['av']}px; border-radius: 50%; object-fit: cover; border: 3px solid {t['blue']}; flex: none; }}
.who {{ flex: 1; min-width: 0; display: flex; flex-direction: column; align-items: flex-start; gap: {6 if not sq else 4}px; }}
.badge {{ align-self: flex-start; font-size: {g['badge']}px; font-weight: 800; letter-spacing: .04em; color: {t['blue']};
  background: {t['pill']}; border: 1.5px solid {t['pill_border']}; border-radius: 999px; padding: 3px 16px 4px; white-space: nowrap; }}
.namerow {{ display: flex; flex-direction: column; align-items: flex-start; gap: 0px; min-width: 0; line-height: 1.2; }}
.name {{ font-size: {g['name']}px; font-weight: 900; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }}
.handle {{ font-size: {g['handle']}px; font-weight: 600; color: {t['muted']}; white-space: nowrap; }}
.pills {{ display: flex; gap: 10px; flex: none; align-self: flex-end; margin-bottom: {4 if not sq else 2}px; }}
.pill {{ font-size: {g['handle']}px; color: {t['muted']}; background: {t['card']}; border: 1.5px solid {t['border']}; border-radius: 999px; padding: 6px 18px; white-space: nowrap; }}
.pill b {{ color: {t['ink']}; font-weight: 800; }}

/* hero */
.hero {{ display: flex; align-items: center; gap: {36 if not sq else 28}px; padding: {16 if not sq else 10}px {40 if not sq else 32}px; }}
.ringwrap {{ position: relative; width: {R}px; height: {R}px; flex: none; }}
.ring {{ position: absolute; inset: 0; }}
.ringtext {{ position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; }}
.olabel {{ font-size: {22 if not sq else 18}px; font-weight: 700; color: {t['muted']}; letter-spacing: .06em; white-space: nowrap; }}
html[lang=en] .olabel {{ font-size: {17 if not sq else 13}px; letter-spacing: .02em; }}
.score {{ font-size: {g['score']}px; font-weight: 900; line-height: 1.05; letter-spacing: -.01em; }}
.of100 {{ font-size: {24 if not sq else 20}px; font-weight: 700; color: {t['muted']}; }}
.herotext {{ flex: 1; min-width: 0; display: flex; flex-direction: column; gap: {10 if not sq else 8}px; }}
.rankpill {{ align-self: flex-start; color: {t['rank_text']}; font-size: {30 if not sq else 25}px; font-weight: 900; border-radius: 14px; padding: 4px 22px 6px; letter-spacing: .03em; }}
.headline {{ font-size: {g['headline']}px; font-weight: 800; line-height: 1.42; text-wrap: balance; word-break: auto-phrase; line-break: strict; }}
.btext {{ text-wrap: pretty; word-break: auto-phrase; line-break: strict; }}
.tiptext {{ text-wrap: pretty; word-break: auto-phrase; line-break: strict; }}
.hfit {{ max-height: {int(g['headline']*1.42*3)+4}px; overflow: hidden; }}

/* axes */
.axes {{ padding: {12 if not sq else 8}px {36 if not sq else 28}px {8 if not sq else 6}px; display: flex; flex-direction: column; }}
.stitle {{ font-size: {23 if not sq else 20}px; font-weight: 800; color: {t['muted']}; letter-spacing: .08em; margin-bottom: {6 if not sq else 2}px; }}
.axis {{ display: grid; grid-template-columns: {350 if not sq else 300}px 1fr {118 if not sq else 104}px; align-items: center;
  column-gap: 22px; row-gap: 0px; padding: {6 if not sq else 3}px 0; border-top: 1.5px solid {t['border']}; }}
.axis:first-of-type {{ border-top: none; }}
.alabel {{ font-size: {g['axis_label']}px; font-weight: 800; white-space: nowrap; }}
.abar {{ height: {18 if not sq else 15}px; border-radius: 999px; background: {t['track']}; overflow: hidden; }}
.afill {{ height: 100%; border-radius: 999px; }}
.ascore {{ text-align: right; font-weight: 800; white-space: nowrap; }}
.ascore b {{ font-size: {g['axis_score']}px; font-weight: 900; }}
.ascore span {{ font-size: {22 if not sq else 19}px; color: {t['muted']}; margin-left: 2px; }}
.anote {{ grid-column: 1 / span 3; font-size: {g['axis_note']}px; color: {t['muted']}; font-weight: 500; white-space: nowrap; overflow: hidden; margin-top: {3 if not sq else 1}px; }}

/* strengths / gaps */
.two {{ display: grid; grid-template-columns: 1fr 1fr; gap: {g['gap']}px; flex: 1 1 auto; min-height: 0; align-items: stretch; }}
.sg {{ overflow: hidden; justify-content: flex-start; }}
.btext .fit {{ display: block; }}
.tiptext .fit {{ display: block; }}
.headline .fit {{ display: block; }}
.sg {{ padding: {16 if not sq else 10}px {26 if not sq else 22}px {16 if not sq else 10}px; display: flex; flex-direction: column; gap: {8 if not sq else 6}px; min-width: 0; }}
.sg.good {{ background: {t['good_bg']}; border-color: {t['good_border']}; }}
.sg.gap {{ background: {t['gap_bg']}; border-color: {t['gap_border']}; }}
.sgtitle {{ display: flex; align-items: center; gap: 12px; font-size: {g['card_title']}px; font-weight: 900; white-space: nowrap; }}
.sg.good .sgtitle {{ color: {t['emerald']}; }}
.sg.gap .sgtitle {{ color: {t['amber']}; }}
.mark {{ width: {34 if not sq else 28}px; height: {34 if not sq else 28}px; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center; flex: none; }}
ul {{ list-style: none; display: flex; flex-direction: column; gap: {10 if not sq else 6}px; }}
li {{ display: flex; gap: 12px; align-items: flex-start; }}
li .dot {{ width: 10px; height: 10px; border-radius: 50%; margin-top: {int(g['bullet']*0.62)}px; flex: none; }}
.good li .dot {{ background: {t['emerald']}; }}
.gap li .dot {{ background: {t['amber']}; }}
.btext {{ font-size: {g['bullet']}px; font-weight: 600; line-height: 1.38; min-width: 0; flex: 1; }}

/* tip */
.tip {{ display: flex; align-items: center; gap: 24px; padding: {16 if not sq else 10}px {32 if not sq else 26}px; background: {t['tip_bg']}; border-color: {t['tip_border']}; }}
.tiplabel {{ flex: none; font-size: {g['tip_label']}px; font-weight: 900; color: #ffffff; background: {t['blue']}; border-radius: 12px; padding: 8px 18px 9px; white-space: nowrap; }}
.tiptext {{ font-size: {g['tip']}px; font-weight: 800; line-height: 1.4; min-width: 0; flex: 1; }}

.foot {{ text-align: center; font-size: {g['foot']}px; color: {t['muted']}; white-space: nowrap; padding-top: {2 if not sq else 0}px; }}
'''

    check_svg = f'<svg width="{20 if not sq else 16}" height="{20 if not sq else 16}" viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5" fill="none" stroke="#fff" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    up_svg = f'<svg width="{20 if not sq else 16}" height="{20 if not sq else 16}" viewBox="0 0 24 24"><path d="M12 19V6M6 12l6-6 6 6" fill="none" stroke="#fff" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'

    body = f'''<div class="page">
  <div class="head">
    <div class="acctrow">
    {avatar_html}
    <div class="who">
      <div class="badge">{esc(L['badge'])}</div>
      <div class="namerow"><div class="name">{esc(name)}</div>{f'<div class="handle">@{esc(handle)}</div>' if handle else ''}</div>
    </div>
    {pills_html}
    </div>
  </div>
  <div class="hero card">
    <div class="ringwrap">{ring_svg}
      <div class="ringtext"><div class="olabel">{esc(L['overall'])}</div><div class="score">{esc(score_txt)}</div><div class="of100">{esc(L['of100'])}</div></div>
    </div>
    <div class="herotext">{rank_html}<div class="headline fitbox hfit"><span class="fit">{esc(headline)}</span></div></div>
  </div>
  <div class="axes card"><div class="stitle">{esc(L['axes_title'])}</div>{''.join(axis_rows)}</div>
  <div class="two">
    <div class="sg good card"><div class="sgtitle"><span class="mark" style="background:{t['emerald']}">{check_svg}</span>{esc(L['strengths'])}</div><ul>{bullets(strengths)}</ul></div>
    <div class="sg gap card"><div class="sgtitle"><span class="mark" style="background:{t['amber']}">{up_svg}</span>{esc(L['gaps'])}</div><ul>{bullets(gaps)}</ul></div>
  </div>
  {f'<div class="tip card"><div class="tiplabel">{esc(L["tip"])}</div><div class="tiptext fitbox"><span class="fit">{esc(tip)}</span></div></div>' if tip else ''}
  <div class="foot">{esc(footer)}</div>
</div>'''
    return f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><style>{css}</style></head><body>{body}</body></html>', W, H


CHECKS = r'''() => {
  const bad = [], fitted = {};
  const W = document.body.clientWidth, H = document.body.clientHeight;
  // blocks must stay inside the page and must not overlap each other
  const blocks = [...document.querySelectorAll('.head, .hero, .axes, .two, .tip, .foot')];
  const rects = blocks.map(b => [b.className, b.getBoundingClientRect()]);
  for (const [n, r] of rects) {
    if (r.left < 0 || r.top < 0 || r.right > W + 1 || r.bottom > H + 1) bad.push('block outside page: ' + n);
  }
  for (let i = 0; i < rects.length; i++) for (let j = i + 1; j < rects.length; j++) {
    const a = rects[i][1], b = rects[j][1];
    if (!(a.right <= b.left + 1 || b.right <= a.left + 1 || a.bottom <= b.top + 1 || b.bottom <= a.top + 1))
      bad.push('blocks overlap: ' + rects[i][0] + ' / ' + rects[j][0]);
  }
  const cards = [...document.querySelectorAll('.sg')].map(b => b.getBoundingClientRect());
  if (cards.length === 2 && Math.abs(cards[0].bottom - cards[1].bottom) > 1) bad.push('side cards differ in height');
  // auto-fit: shrink text inside fit boxes until it fits
  document.querySelectorAll('.fitbox').forEach((box, i) => {
    const el = box.querySelector('.fit');
    if (!el) return;
    let size = parseFloat(getComputedStyle(el).fontSize) || parseFloat(getComputedStyle(box).fontSize);
    const start = size;
    const fits = () => el.getBoundingClientRect().height <= box.clientHeight + 1 || box.classList.contains('hfit') === false
      ? (box.scrollHeight <= box.clientHeight + 1 && box.scrollWidth <= box.clientWidth + 1) : false;
    let guard = 0;
    while (!fits() && size > 15 && guard < 40) { size -= 1; el.style.fontSize = size + 'px'; guard++; }
    if (size !== start) fitted[(box.className || 'fitbox') + '#' + i] = [start, size];
    if (!fits()) bad.push('text does not fit: ' + box.className + ' ' + box.textContent.trim());
  });
  // headline: avoid a last line with only 1-2 characters
  const hl = document.querySelector('.headline .fit');
  if (hl) {
    const lines = () => { const rg = document.createRange(); rg.selectNodeContents(hl); const rs = [...rg.getClientRects()].filter(r => r.width > 0);
      const tops = []; for (const r of rs) { if (!tops.some(t => Math.abs(t.top - r.top) < 4)) tops.push(r); } return tops; };
    let size = parseFloat(getComputedStyle(hl).fontSize); const start = size; let guard = 0;
    const orphan = () => { const ls = lines(); if (ls.length < 2) return false; const last = ls[ls.length - 1]; return last.width < size * 2.6; };
    while (orphan() && size > start - 5 && guard < 6) { size -= 1; hl.style.fontSize = size + 'px'; guard++; }
    if (size !== start) fitted['headline_orphan'] = [start, size];
  }
  // single-line elements must not overflow
  document.querySelectorAll('.badge, .name, .handle, .pill, .alabel, .ascore, .stitle, .sgtitle, .tiplabel, .foot, .olabel, .score, .rankpill').forEach(el => {
    if (el.scrollWidth > el.clientWidth + 2 && getComputedStyle(el).textOverflow !== 'ellipsis') bad.push('text too wide: ' + el.className + ' ' + el.textContent.trim());
  });
  // children inside their containers
  const inside = (child, box, label) => {
    const c = child.getBoundingClientRect(), b = box.getBoundingClientRect();
    if (c.bottom > b.bottom + 1.5 || c.top < b.top - 1.5 || c.right > b.right + 1.5 || c.left < b.left - 1.5) bad.push('spills out: ' + label);
  };
  document.querySelectorAll('.card').forEach(card => card.querySelectorAll('.alabel, .abar, .ascore, .anote, .headline, .rankpill, .ringwrap, li, .sgtitle, .tiptext, .tiplabel').forEach(k => inside(k, card, (k.className || k.tagName) + ' ' + k.textContent.trim().slice(0, 20))));
  // ring text inside ring
  const rw = document.querySelector('.ringwrap');
  if (rw) { const r = rw.getBoundingClientRect(); rw.querySelectorAll('.ringtext > div').forEach(k => { const c = k.getBoundingClientRect();
      if (c.left < r.left + r.width * 0.14 || c.right > r.right - r.width * 0.14) bad.push('ring text too wide: ' + k.className); }); }
  // axis label vs bar
  document.querySelectorAll('.axis').forEach(row => {
    const l = row.querySelector('.alabel'), b = row.querySelector('.abar');
    if (l && b) { const rg = document.createRange(); rg.selectNodeContents(l); const lr = rg.getBoundingClientRect(), br = b.getBoundingClientRect();
      if (lr.right > br.left - 6) bad.push('axis label overlaps bar: ' + l.textContent.trim()); }
  });
  // header: name/handle vs pills
  const pills = document.querySelector('.pills');
  if (pills) { const pr = pills.getBoundingClientRect();
    document.querySelectorAll('.namerow .name, .namerow .handle, .badge').forEach(el => { const rg = document.createRange(); rg.selectNodeContents(el); const r = rg.getBoundingClientRect();
      if (r.right > pr.left - 8 && r.bottom > pr.top && r.top < pr.bottom) bad.push('header text overlaps follower pills: ' + el.textContent.trim()); }); }
  // tofu check: missing glyphs render as boxes; compare widths is unreliable, so check fonts loaded
  const fonts = [...document.fonts].map(f => f.family + ':' + f.status);
  const img = document.querySelector('.avatar');
  if (img && (!img.complete || img.naturalWidth === 0)) { img.style.display = 'none'; }
  return {issues: [...new Set(bad)], auto_fit: fitted, fonts};
}'''


def render(h, out, W, H, scale):
    from playwright.sync_api import sync_playwright
    exe = None
    for c in ('/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'):
        if os.path.exists(c):
            exe = c
            break
    with sync_playwright() as pw:
        b = None
        if exe:
            try:
                b = pw.chromium.launch(executable_path=exe)
            except Exception:
                b = None
        if b is None:
            b = pw.chromium.launch()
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
    ap = argparse.ArgumentParser(description='Render an X profile audit card PNG.')
    ap.add_argument('input_json')
    ap.add_argument('--out', required=True)
    ap.add_argument('--aspect', default='portrait', choices=['portrait', 'square'])
    ap.add_argument('--theme', default='dark', choices=['dark', 'light'])
    ap.add_argument('--lang', default='ja', choices=['ja', 'en'])
    ap.add_argument('--scale', type=float, default=2.0)
    ap.add_argument('--save-html', default=None)
    ap.add_argument('--cache-dir', default=None, help='avatar cache (default: next to the output)')
    a = ap.parse_args()
    d = json.load(open(a.input_json, encoding='utf-8'))
    cache = a.cache_dir or os.path.join(os.path.dirname(os.path.abspath(a.out)), '.avatar_cache')
    h, W, H = build_html(d, a.aspect, a.theme, a.lang, cache)
    if a.save_html:
        os.makedirs(os.path.dirname(os.path.abspath(a.save_html)), exist_ok=True)
        open(a.save_html, 'w', encoding='utf-8').write(h)
    rep = render(h, a.out, W, H, a.scale)
    print(json.dumps({'out': a.out, 'css_size': [W, H], 'scale': a.scale, 'issues': rep['issues'], 'auto_fit': rep['auto_fit']}, ensure_ascii=False))
    if rep['issues']:
        sys.exit(3)


if __name__ == '__main__':
    main()
