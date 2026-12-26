#!/usr/bin/env python3
"""Render a "top posts of the year" ranking as one or more 9:16 pages (PNG) from a generic JSON.

Each page is 1080x1920 CSS pixels, rendered at --scale 2 (PNG 2160x3840), with 5 posts per page.
Rank 1 is shown a little larger on the first page. Output files are named
<out stem>_p1.png, <out stem>_p2.png, ... (e.g. ranking_top10.png -> ranking_top10_p1.png, ranking_top10_p2.png).
Monthly best (--monthly) is also split into 9:16 pages of 5 months.

usage:
  python3 render_ranking.py INPUT.json --out OUT.png [options]

INPUT.json:
{
  "account": {"name": "表示名", "username": "handle", "timezone": "Asia/Tokyo"},
  "fetched_at": "2026-12-22T08:50:00+09:00",      # when the numbers were read
  "year": 2026,                                   # optional (default 2026)
  "posts": [
    {"id": "123", "url": "https://x.com/handle/status/123",
     "created_at": "2026-05-16T13:51:27Z",        # ISO; naive = account timezone
     "type": "original" | "quote" | "reply" | "repost",
     "text": "full text (long posts: full note text)",
     "article": {"title": "...", "cover_thumbnail_url": "..."} | null,
     "media": [{"type": "photo|video|animated_gif", "thumbnail_url": "https://... or /local/path"}],
     "thumbnail": "optional direct thumbnail url/path",
     "impressions": 1, "likes": 1, "reposts": 1, "replies": 1, "quotes": 1, "bookmarks": 1,
     "edit_history_ids": ["older", "latest"]}
  ]
}
Missing metric values stay missing (shown as "—"); nothing is estimated.
"""
import argparse, base64, hashlib, html, json, math, mimetypes, os, re, sys, urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

METRICS = {
    'impressions': {'ja': 'インプレッション', 'en': 'Impressions', 'unit_ja': 'インプ', 'unit_en': ''},
    'likes':       {'ja': 'いいね', 'en': 'Likes', 'unit_ja': 'いいね', 'unit_en': ' likes'},
    'bookmarks':   {'ja': 'ブックマーク', 'en': 'Bookmarks', 'unit_ja': 'ブックマーク', 'unit_en': ' bookmarks'},
    'reposts':     {'ja': 'リポスト', 'en': 'Reposts', 'unit_ja': 'リポスト', 'unit_en': ' reposts'},
    'engagement_rate': {'ja': 'エンゲージメント率', 'en': 'Engagement rate', 'unit_ja': '', 'unit_en': ''},
}
WD_JA = '月火水木金土日'
WD_EN = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
MON_EN = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


def parse_dt(s, tz):
    if s is None:
        return None
    s = str(s).strip()
    if s.endswith('Z'):
        s = s[:-1] + '+00:00'
    for fmt in (None, '%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y/%m/%d %H:%M:%S', '%Y/%m/%d %H:%M'):
        try:
            d = datetime.fromisoformat(s) if fmt is None else datetime.strptime(s, fmt)
            if d.tzinfo is None:
                d = d.replace(tzinfo=tz)
            return d
        except ValueError:
            continue
    raise ValueError(f'bad datetime: {s}')


def num(v):
    if v is None or v == '':
        return None
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return v
    try:
        return int(str(v).replace(',', '').strip())
    except ValueError:
        try:
            return float(str(v).replace(',', '').strip())
        except ValueError:
            return None


def fmt_int(v):
    return '—' if v is None else f'{int(v):,}'


def engagement(p):
    vals = [num(p.get(k)) for k in ('likes', 'replies', 'reposts', 'quotes', 'bookmarks')]
    if all(v is None for v in vals):
        return None
    return sum(v or 0 for v in vals)


def metric_value(p, metric):
    if metric == 'engagement_rate':
        imp = num(p.get('impressions'))
        eng = engagement(p)
        if not imp or eng is None:
            return None
        return eng / imp
    return num(p.get(metric))


def dedupe_edits(posts):
    """Keep only the latest version of an edited post."""
    ids = {str(p.get('id')) for p in posts}
    drop = set()
    for p in posts:
        hist = [str(x) for x in (p.get('edit_history_ids') or p.get('edit_history_tweet_ids') or [])]
        if len(hist) > 1:
            latest = hist[-1]
            for h in hist[:-1]:
                if h in ids and h != latest:
                    drop.add(h)
            if str(p.get('id')) != latest and latest in ids:
                drop.add(str(p.get('id')))
    seen, out = set(), []
    for p in posts:
        pid = str(p.get('id'))
        if pid in drop or pid in seen:
            continue
        seen.add(pid)
        out.append(p)
    return out, len(posts) - len(out)


REPLACEMENT_SEEN = []


def clean_text(text, p):
    t = text or ''
    if '\ufffd' in t:
        REPLACEMENT_SEEN.append(str(p.get('id')))
        t = re.sub('\ufffd+', '〓', t)   # show a geta mark instead of a missing-glyph box
    # drop trailing t.co links (media / quoted post / article links)
    t = re.sub(r'(\s*https://t\.co/\w+)+\s*$', '', t)
    if p.get('type') == 'reply':
        t = re.sub(r'^(@\w+\s*)+', '', t)
    t = t.replace('\r\n', '\n').replace('\r', '\n')
    t = re.sub(r'\n{2,}', '\n', t)          # collapse blank lines for the preview
    return t.strip()


def preview_source(p):
    art = p.get('article')
    if art and art.get('title'):
        t = art['title'].strip()
        if '\ufffd' in t:
            REPLACEMENT_SEEN.append(str(p.get('id')))
            t = re.sub('\ufffd+', '〓', t)
        return '【記事】' + t, True
    return clean_text(p.get('text'), p), False


def thumb_source(p):
    if p.get('thumbnail'):
        return p['thumbnail'], None
    art = p.get('article')
    if art and art.get('cover_thumbnail_url'):
        return art['cover_thumbnail_url'], 'article'
    for m in p.get('media') or []:
        u = m.get('thumbnail_url') or m.get('url') or m.get('preview_image_url') or m.get('path')
        if u:
            return u, m.get('type')
    return None, None


def load_thumb(src, cache_dir):
    """Return a data: URI for the thumbnail, or None."""
    if not src:
        return None
    try:
        if str(src).startswith('data:'):
            return src
        if re.match(r'^https?://', str(src)):
            os.makedirs(cache_dir, exist_ok=True)
            fn = os.path.join(cache_dir, hashlib.sha1(src.encode()).hexdigest())
            if not os.path.exists(fn):
                req = urllib.request.Request(src, headers={'User-Agent': 'Mozilla/5.0'})
                with urllib.request.urlopen(req, timeout=20) as r:
                    data = r.read()
                with open(fn, 'wb') as f:
                    f.write(data)
            data = open(fn, 'rb').read()
            mime = mimetypes.guess_type(str(src).split('?')[0])[0] or 'image/jpeg'
        else:
            data = open(src, 'rb').read()
            mime = mimetypes.guess_type(str(src))[0] or 'image/jpeg'
        if not data:
            return None
        # validate with Pillow when available
        try:
            from PIL import Image
            import io
            im = Image.open(io.BytesIO(data)); im.verify()
        except ImportError:
            pass
        return f'data:{mime};base64,' + base64.b64encode(data).decode()
    except Exception as e:
        print(f'[thumb] could not load {src}: {e}', file=sys.stderr)
        return None


def select(data, args):
    acc = data.get('account') or {}
    tzname = args.tz or acc.get('timezone') or 'Asia/Tokyo'
    tz = ZoneInfo(tzname)
    year = int(args.year or data.get('year') or 2026)
    run_at = parse_dt(args.run_at, tz) if args.run_at else datetime.now(tz)
    run_at = run_at.astimezone(tz)
    fetched = parse_dt(data.get('fetched_at'), tz) if data.get('fetched_at') else run_at
    fetched = fetched.astimezone(tz)
    start = datetime(year, 1, 1, tzinfo=tz)
    if args.start:
        start = parse_dt(args.start, tz).astimezone(tz)
    if args.end:
        end = parse_dt(args.end, tz).astimezone(tz)
    elif run_at.year <= year:
        end = min(run_at, fetched) if fetched < run_at else run_at
    else:
        end = datetime(year, 12, 31, 23, 59, 59, tzinfo=tz)
    posts, n_old_edits = dedupe_edits(data.get('posts') or [])
    types = {'original', 'quote'}
    if args.include_replies:
        types.add('reply')
    if args.include_reposts:
        types.add('repost')
    pool, excluded_recent, missing_metric = [], 0, 0
    for p in posts:
        dt = parse_dt(p.get('created_at'), tz)
        if dt is None:
            continue
        dt = dt.astimezone(tz)
        if not (start <= dt <= end):
            continue
        if (p.get('type') or 'original') not in types:
            continue
        if not args.keep_recent and fetched - dt < timedelta(hours=24):
            excluded_recent += 1
            continue
        q = dict(p)
        q['_dt'] = dt
        q['_value'] = metric_value(p, args.metric)
        pool.append(q)
    er_min = None
    if args.metric == 'engagement_rate':
        if args.min_impressions is None:
            imps = sorted(num(q.get('impressions')) or 0 for q in pool)
            if imps:
                mid = len(imps) // 2
                er_min = imps[mid] if len(imps) % 2 else (imps[mid-1] + imps[mid]) / 2
        else:
            er_min = args.min_impressions
        if er_min:
            pool = [q for q in pool if (num(q.get('impressions')) or 0) >= er_min]
    ranked = [q for q in pool if q['_value'] is not None]
    missing_metric = len(pool) - len(ranked)
    ranked.sort(key=lambda q: (-q['_value'], -(num(q.get('impressions')) or 0), q['_dt']))
    info = dict(tz=tz, tzname=tzname, year=year, start=start, end=end, fetched=fetched,
                pool=len(pool), excluded_recent=excluded_recent, missing_metric=missing_metric, er_min=er_min,
                old_edits_dropped=n_old_edits, types=sorted(types))
    if args.monthly:
        best = {}
        for q in ranked:
            m = q['_dt'].month
            if m not in best:
                best[m] = q
        items = [(m, best[m]) for m in sorted(best)]
        return items, info
    return [(i + 1, q) for i, q in enumerate(ranked[:args.top])], info


# ---------------------------------------------------------------- HTML
CSS = r'''
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { background: #0f1419; }
body { width: 1080px; height: 1920px; overflow: hidden; font-family: "Noto Sans CJK JP", "Noto Color Emoji", sans-serif;
       color: #f2f5f8; padding: 52px 48px 40px 48px; -webkit-font-smoothing: antialiased;
       display: flex; flex-direction: column; }
.hd { flex: 0 0 auto; }
.hd .line1 { display: flex; justify-content: space-between; align-items: flex-start; gap: 24px; }
.hd .title { font-size: 58px; white-space: nowrap; font-weight: 700; line-height: 1.2; letter-spacing: 1px; min-width: 0; }
.hd .page { flex: 0 0 auto; border: 2px solid #4a5868; border-radius: 999px; color: #d7dee6;
            font-size: 32px; font-weight: 700; padding: 4px 24px; white-space: nowrap; }
.hd .line2 { display: flex; justify-content: space-between; align-items: baseline; gap: 24px; margin-top: 10px; }
.hd .acct { font-size: 36px; font-weight: 700; color: #1d9bf0; line-height: 1.3; min-width: 0; overflow-wrap: anywhere; }
.hd .right { display: flex; align-items: center; gap: 22px; }
.hd .per { text-align: right; color: #9aa7b4; font-size: 26px; line-height: 1.5; white-space: nowrap; }
.sub { flex: 0 0 auto; display: flex; align-items: center; gap: 16px; margin-top: 22px; }
.sub .pill { background: #ffd400; color: #0f1419; font-weight: 700; font-size: 30px; padding: 6px 22px; border-radius: 999px; }
.sub .cond { color: #9aa7b4; font-size: 26px; }
.sub .range { margin-left: auto; color: #d7dee6; font-size: 28px; font-weight: 700; white-space: nowrap; }
.rule { flex: 0 0 auto; height: 2px; background: #2f3b4a; margin: 24px 0 22px 0; }
.list { flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column; gap: 18px; }
.card { background: #1b2430; border-radius: 24px; }
.first { flex: 2.0 1 0; min-height: 0; padding: 12px 32px; border: 2px solid #5a4d12;
         display: flex; flex-direction: column; justify-content: center; align-items: stretch; overflow: hidden; }
.first .top { display: flex; align-items: center; gap: 26px; }
.rank1 { flex: 0 0 auto; width: 108px; height: 108px; border-radius: 26px; background: #ffd400; color: #0f1419;
         font-size: 72px; font-weight: 700; display: flex; align-items: center; justify-content: center; line-height: 1; }
.first .mlabel { color: #ffd400; font-size: 30px; font-weight: 700; }
.first .mval { font-size: 72px; font-weight: 700; line-height: 1.1; white-space: nowrap; }
.first .mval small { font-size: 34px; font-weight: 700; margin-left: 8px; }
.first .main { flex: 1 1 auto; min-width: 0; display: flex; flex-direction: column; }
.first .upper { display: flex; align-items: center; gap: 28px; }
.first .lower { display: flex; align-items: center; gap: 28px; margin-top: 6px; }
.first > .meta { margin-top: 6px; }
.first .lower .meta { flex: 1 1 auto; min-width: 0; margin-top: 0; }
.first .lower .thumb { align-self: center; }
.first .body { display: flex; gap: 28px; align-items: center; }
.first .txt { flex: 1 1 auto; min-width: 0; font-size: 38px; line-height: 1.42; font-weight: 500;
              display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; word-break: break-word; overflow-wrap: anywhere; }
.first .thumb { flex: 0 0 150px; width: 150px; height: 150px; }
.meta { color: #9aa7b4; }
.first .meta { margin-top: 14px; font-size: 27px; }
.mline { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 24px; }
.mline.stats { margin-top: 2px; flex-wrap: nowrap; }
.col .mline.stats { gap: 2px 16px; font-size: 25px; }
.first .mline.stats { gap: 4px 20px; }
.st { white-space: nowrap; }
.meta b { color: #d7dee6; font-weight: 700; }
.tag { display: inline-block; border: 1.5px solid #4a5868; color: #c3ccd6; border-radius: 8px; padding: 0 10px; font-size: 24px; line-height: 1.5; }
.row { flex: 1 1 0; min-height: 0; display: flex; flex-direction: column; justify-content: center; align-items: stretch; gap: 6px; padding: 8px 28px; overflow: hidden; }
.row .rmain { display: flex; align-items: center; gap: 22px; min-width: 0; }
.row .band { display: flex; align-items: flex-end; gap: 40px; padding-left: 106px; }
.row .band .big { flex-direction: row; align-items: baseline; gap: 10px; }
.row .band .bv { font-size: 40px; }
.row .band .big.sm .bv { font-size: 40px; }
.row .meta .mline { flex-wrap: nowrap; }
.row .meta .dt, .row .meta .tag { white-space: nowrap; flex-shrink: 0; }
.row .meta .minor { margin-left: 12px; display: inline-flex; gap: 18px; align-items: baseline; color: #9aa7b4; font-size: 24px; white-space: nowrap; }
.row .meta .minor b { color: #d7dee6; font-weight: 700; }
.row .band .minor { margin-left: auto; display: flex; gap: 18px; align-items: baseline; color: #9aa7b4; font-size: 24px; white-space: nowrap; padding-bottom: 3px; }
.row .band .minor b { color: #d7dee6; font-weight: 700; }
.row.three .band { gap: 22px; padding-left: 84px; }
.row.three .band .bv { font-size: 34px; }
.row.three .band .big .bl { font-size: 21px; }
.first .top .bigs.three { gap: 30px; }
.first .top .bigs.three .big .bv { font-size: 54px; }
.first .top .bigs.three .big .bl { font-size: 26px; }
.first .top .bigs.three .big .bv small { font-size: 28px; }
.row .thumb { flex-basis: 104px; width: 104px; height: 104px; }
.col { flex: 1 1 auto; min-width: 0; }
.topline { display: flex; align-items: center; gap: 24px; }
.rk { flex: 0 0 84px; width: 84px; display: flex; align-items: center; justify-content: center;
      font-size: 62px; font-weight: 700; color: #9aa7b4; }
.rk.r2, .rk.r3 { color: #f2f5f8; }
.mid { flex: 1 1 auto; min-width: 0; display: flex; flex-direction: column; justify-content: center; }
.mid .txt { font-size: 36px; line-height: 1.42; font-weight: 500;
            display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; overflow: hidden; word-break: break-word; overflow-wrap: anywhere; }
.col .meta { margin-top: 6px; font-size: 26px; }
.col .mline { gap: 2px 20px; }
.col .mline.stats { gap: 2px 18px; }
.thumb { flex: 0 0 156px; width: 156px; height: 156px; border-radius: 18px; overflow: hidden; position: relative; background: #0f1419; align-self: center; }
.thumb img { width: 100%; height: 100%; object-fit: cover; display: block; }
.thumb .v { position: absolute; left: 8px; bottom: 8px; background: rgba(15,20,25,.78); color: #fff; font-size: 22px; padding: 1px 9px; border-radius: 6px; }
.side { flex: 0 0 270px; width: 270px; text-align: right; display: flex; flex-direction: column; justify-content: center; }
.side .mlabel { color: #9aa7b4; font-size: 24px; }
.side .mval { font-size: 52px; font-weight: 700; line-height: 1.15; white-space: nowrap; }
.side.hl .mval { color: #ffd400; }
/* impressions and likes are both prominent; the sort metric stays yellow, the other big number is white */
.big { display: flex; flex-direction: column; }
.big .bl { font-size: 23px; font-weight: 700; color: #9aa7b4; line-height: 1.3; white-space: nowrap; }
.big .bv { font-size: 44px; font-weight: 700; line-height: 1.15; white-space: nowrap; color: #f2f5f8; }
.big.sort .bl, .big.sort .bv { color: #ffd400; }
.side2 { flex: 0 0 262px; width: 262px; text-align: right; display: flex; flex-direction: column; justify-content: center; gap: 6px; }
.side2 .big { align-items: flex-end; }
.side2 .big.sm { margin-bottom: 2px; }
.side2 .big.sm .bl { font-size: 22px; }
.side2 .big.sm .bv { font-size: 38px; }
.first .top .bigs { display: flex; align-items: flex-end; gap: 44px; flex-wrap: nowrap; }
.first .top .big .bl { font-size: 30px; }
.first .top .big .bv { font-size: 66px; line-height: 1.1; }
.first .top .big .bv small { font-size: 32px; font-weight: 700; margin-left: 8px; }
.first .top .big.sm .bl { font-size: 26px; }
.first .top .big.sm .bv { font-size: 54px; }
.mon { flex: 0 0 104px; width: 104px; display: flex; align-items: center; justify-content: center; font-size: 44px; font-weight: 700; color: #ffd400; }
.ft { flex: 0 0 auto; color: #9aa7b4; font-size: 24px; line-height: 1.55; margin-top: 22px; }
'''


def esc(s):
    return html.escape(s or '', quote=True)


def fmt_date(dt, lang):
    if lang == 'en':
        return f"{MON_EN[dt.month-1]} {dt.day}, {dt.year} ({WD_EN[dt.weekday()]})"
    return f"{dt.year}/{dt.month:02d}/{dt.day:02d}（{WD_JA[dt.weekday()]}）"


def fmt_metric(v, metric, lang):
    if v is None:
        return '—'
    if metric == 'engagement_rate':
        return f'{v*100:.2f}%'
    return f'{int(v):,}'


def type_tag(p, lang):
    t = p.get('type')
    lab = {'quote': ('引用', 'Quote'), 'reply': ('リプライ', 'Reply'), 'repost': ('リポスト', 'Repost')}.get(t)
    if p.get('article'):
        lab = ('記事', 'Article')
    if not lab:
        return ''
    return f'<span class="tag">{lab[1] if lang == "en" else lab[0]}</span>'


def date_line(p, lang, metric=None):
    tg = type_tag(p, lang)
    minor = minor_stats(p, lang, metric) if metric else ''
    return f'<div class="meta"><div class="mline"><span class="dt">{fmt_date(p["_dt"], lang)}</span>' + (f' {tg}' if tg else '') + (f'<span class="minor">{minor}</span>' if minor else '') + '</div></div>'


def minor_stats(p, lang, metric):
    rt, bm = (num(p.get(k)) for k in ('reposts', 'bookmarks'))
    stats = []
    if metric != 'reposts':
        stats.append(('リポスト', 'Reposts', rt))
    if metric != 'bookmarks':
        stats.append(('ブックマーク', 'Bookmarks', bm))
    return ''.join(f'<span class="st">{en if lang == "en" else ja} <b>{fmt_int(v)}</b></span>' for ja, en, v in stats)


def meta_line(p, lang, metric):
    dt = fmt_date(p['_dt'], lang)
    tg = type_tag(p, lang)
    imp, li, rt, bm = (num(p.get(k)) for k in ('impressions', 'likes', 'reposts', 'bookmarks'))
    line1 = f'<span class="dt">{dt}</span>' + (f' {tg}' if tg else '')
    # impressions and likes are shown as big numbers (big_html), so only reposts and bookmarks stay here
    stats = []
    if metric != 'reposts':
        stats.append(('リポスト', 'Reposts', rt))
    if metric != 'bookmarks':
        stats.append(('ブックマーク', 'Bookmarks', bm))
    chips = ''.join(f'<span class="st">{en if lang == "en" else ja} <b>{fmt_int(v)}</b></span>' for ja, en, v in stats)
    return f'<div class="meta"><div class="mline">{line1}</div><div class="mline stats">{chips}</div></div>'


BIG_LABELS = {
    'impressions': ('インプレッション', 'Impressions'),
    'likes': ('いいね', 'Likes'),
    'reposts': ('リポスト', 'Reposts'),
    'bookmarks': ('ブックマーク', 'Bookmarks'),
    'engagement_rate': ('エンゲージメント率', 'Engagement rate'),
}


def big_keys(metric):
    """Metrics shown big: the sort metric first when it is not impressions/likes, then impressions, then likes."""
    if metric in ('impressions', 'likes'):
        return ['impressions', 'likes']
    return [metric, 'impressions', 'likes']


def big_html(p, metric, lang, first=False):
    out = []
    for k in big_keys(metric):
        lab = BIG_LABELS[k][1 if lang == 'en' else 0]
        v = p['_value'] if k == metric else num(p.get(k))
        val = fmt_metric(v, k, lang)
        if first and k == 'impressions' and lang == 'ja' and v is not None:
            val += '<small>インプ</small>'
        cls = 'big' + (' sort' if k == metric else '') + (' sm' if k == metric and k not in ('impressions', 'likes') else '')
        out.append(f'<div class="{cls}"><div class="bl">{esc(lab)}</div><div class="bv">{val}</div></div>')
    return ''.join(out)


def thumb_html(p, args, cls=''):
    if args.no_thumbnails:
        return ''
    src, kind = thumb_source(p)
    uri = load_thumb(src, args.thumb_cache) if src else None
    if not uri:
        return ''
    badge = ''
    if kind == 'video':
        badge = '<span class="v">動画</span>' if args.lang == 'ja' else '<span class="v">Video</span>'
    elif kind == 'animated_gif':
        badge = '<span class="v">GIF</span>'
    return f'<div class="thumb {cls}"><img src="{uri}">{badge}</div>'


PER_PAGE = 5


def first_card(rank, p, args):
    lang, metric = args.lang, args.metric
    mname = METRICS[metric][lang]
    txt_, _ = preview_source(p)
    thumb = thumb_html(p, args)
    top = f'''<div class="top"><div class="rank1">{rank}</div>
      <div class="bigs{' three' if len(big_keys(metric)) == 3 else ''}">{big_html(p, metric, lang, first=True)}</div></div>'''
    txt = f'<div class="txt" style="margin-top: 8px;">{esc(txt_)}</div>'
    meta = meta_line(p, lang, metric)
    if thumb:
        inner = f'''<div class="upper">{top}</div>
  <div class="lower"><div class="main">{txt}</div>{thumb}</div>
  {meta}'''
    else:
        inner = f'''<div class="upper"><div class="main">{top}{txt}{meta}</div></div>'''
    return f'<div class="card first">{inner}</div>'


def row_card(key, p, args, monthly):
    lang, metric = args.lang, args.metric
    mname = METRICS[metric][lang]
    txt, _ = preview_source(p)
    if monthly:
        left = f'<div class="mon">{key}月</div>' if lang == 'ja' else f'<div class="mon">{MON_EN[key-1]}</div>'
    else:
        left = f'<div class="rk r{key}">{key}</div>'
    three = ' three' if len(big_keys(metric)) == 3 else ''
    minor = minor_stats(p, lang, metric)
    return f'''<div class="card row{three}"><div class="rmain">{left}
  <div class="col"><div class="mid"><div class="txt">{esc(txt)}</div></div>
    {date_line(p, lang, metric)}</div>
  {thumb_html(p, args)}</div>
  <div class="band">{big_html(p, metric, lang)}</div>
</div>'''


def header_info(items, info, data, args):
    lang = args.lang
    acc = data.get('account') or {}
    name = acc.get('name') or ''
    handle = (acc.get('username') or '').lstrip('@')
    year = info['year']
    metric = args.metric
    mname = METRICS[metric][lang]
    if args.title:
        title = args.title
    elif args.monthly:
        title = f'{year}年 月別ベスト' if lang == 'ja' else f'{year} Best Posts by Month'
    else:
        title = f'{year}年 伸びたポストランキング' if lang == 'ja' else f'{year} Top Posts Ranking'
    if args.monthly:
        pill = (f'{mname}で各月1位' if lang == 'ja' else f'Best of each month by {mname.lower()}')
    else:
        pill = (f'{mname} TOP{len(items)}' if lang == 'ja' else f'Top {len(items)} by {mname.lower()}')
    tset = info['types']
    if lang == 'ja':
        names = {'original': 'オリジナル', 'quote': '引用', 'reply': 'リプライ', 'repost': 'リポスト'}
        cond = '＋'.join(names[t] for t in ['original', 'quote', 'reply', 'repost'] if t in tset)
    else:
        names = {'original': 'original', 'quote': 'quote', 'reply': 'reply', 'repost': 'repost'}
        cond = ' + '.join(names[t] for t in ['original', 'quote', 'reply', 'repost'] if t in tset)
        cond += ' posts'
    s, e, f = info['start'], info['end'], info['fetched']
    if lang == 'ja':
        period = f"{s.year}/{s.month:02d}/{s.day:02d} 〜 {e.month:02d}/{e.day:02d}"
        fetched = f"{f.month:02d}/{f.day:02d} {f:%H:%M} 取得時点"
        acct = f"@{handle}" + (f"（{name}）" if name else '')
    else:
        period = f"{MON_EN[s.month-1]} {s.day} – {MON_EN[e.month-1]} {e.day}, {e.year}"
        fetched = f"as of {MON_EN[f.month-1]} {f.day}, {f:%H:%M}"
        acct = f"@{handle}" + (f" ({name})" if name else '')

    er_min = info.get('er_min')
    if lang == 'ja':
        foot = ['※数字は取得時点の累計です。古い投稿ほど表示されてきた期間が長くなります。']
        if not args.keep_recent:
            foot.append('投稿から24時間たっていない投稿は除いています。')
        if metric == 'engagement_rate':
            foot.append('エンゲージメント率＝（いいね＋リプライ＋リポスト＋引用＋ブックマーク）\n÷インプレッション。')
            if er_min:
                foot.append(f'インプレッション{er_min:,.0f}以上の投稿に限定。')
        foot.append('本文は投稿の冒頭です。')
    else:
        foot = ['* Counts are cumulative as of the time they were read; older posts have had longer to collect views.']
        if not args.keep_recent:
            foot.append('Posts younger than 24 hours are excluded.')
        if metric == 'engagement_rate':
            foot.append('Engagement rate = (likes + replies + reposts + quotes + bookmarks) / impressions.')
            if er_min:
                foot.append(f'Only posts with at least {er_min:,.0f} impressions.')
        foot.append('Text shows the opening of each post.')
    return dict(lang=lang, title=title, pill=pill, cond=cond, period=period, fetched=fetched, acct=acct, foot=foot)


def page_range(chunk, lang, monthly):
    a, b = chunk[0][0], chunk[-1][0]
    if monthly:
        if lang == 'ja':
            return f'{a}月〜{b}月' if a != b else f'{a}月'
        return f'{MON_EN[a-1]}–{MON_EN[b-1]}' if a != b else MON_EN[a-1]
    if a == b:
        return f'{a}位' if lang == 'ja' else f'#{a}'
    return f'{a}位〜{b}位' if lang == 'ja' else f'#{a}–#{b}'


def build_pages(items, info, data, args):
    """Return a list of (html, [keys on page])."""
    H = header_info(items, info, data, args)
    lang = H['lang']
    per = args.per_page
    chunks = [items[i:i + per] for i in range(0, len(items), per)]
    n = len(chunks)
    pages = []
    for pi, chunk in enumerate(chunks):
        body = []
        rest = chunk
        if pi == 0 and not args.monthly and chunk and chunk[0][0] == 1:
            body.append(first_card(chunk[0][0], chunk[0][1], args))
            rest = chunk[1:]
        for key, p in rest:
            body.append(row_card(key, p, args, args.monthly))
        # a short last page keeps the same row height as a full page
        if len(chunk) < per:
            for _ in range(per - len(chunk)):
                grow = 1
                body.append(f'<div class="spacer" style="flex: {grow} 1 0;"></div>')
        rng = page_range(chunk, lang, args.monthly)
        listcls = ' p1' if (pi == 0 and not args.monthly and chunk and chunk[0][0] == 1) else ''
        h = f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><style>{CSS}</style></head><body>
<div class="hd"><div class="line1"><div class="title">{esc(H['title'])}</div></div>
  <div class="line2"><div class="acct">{esc(H['acct'])}</div><div class="right"><div class="per"><div>{esc(H['period'])}</div><div>{esc(H['fetched'])}</div></div><div class="page">{pi + 1}/{n}</div></div></div></div>
<div class="sub"><span class="pill">{esc(H['pill'])}</span><span class="cond">{esc(H['cond'])}</span><span class="range">{esc(rng)}</span></div>
<div class="rule"></div>
<div class="list{listcls}">
{''.join(body)}
</div>
<div class="ft">{'<br>'.join('<br>'.join(esc(y) for y in x.split(chr(10))) for x in H['foot'])}</div>
</body></html>'''
        pages.append((h, [k for k, _ in chunk]))
    return pages


def render_pages(pages, outs, scale):
    from playwright.sync_api import sync_playwright
    exe = None
    for c in ('/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'):
        if os.path.exists(c):
            exe = c
            break
    warnings = []
    with sync_playwright() as pw:
        try:
            b = pw.chromium.launch()
        except Exception:
            b = pw.chromium.launch(executable_path=exe)
        pg = b.new_page(viewport={'width': 1080, 'height': 1920}, device_scale_factor=scale)
        for (h, _), out in zip(pages, outs):
            pg.set_content(h, wait_until='networkidle')
            pg.evaluate('document.fonts.ready')
            pg.wait_for_timeout(150)
            # layout checks: content taller than the page, or text clipped sideways
            issues = pg.evaluate(r'''() => {
              const bad = [];
              if (document.body.scrollHeight > 1920) bad.push('page overflow: ' + document.body.scrollHeight);
              document.querySelectorAll('.card').forEach(el => {
                const r = el.getBoundingClientRect();
                if (r.bottom > 1920 || r.right > 1080 || r.left < 0) bad.push('outside page: ' + el.className);
                el.querySelectorAll('*').forEach(k => {
                  const q = k.getBoundingClientRect();
                  if (q.height === 0 && q.width === 0) return;
                  if (q.top < r.top - 2 || q.bottom > r.bottom + 2 || q.left < r.left - 2 || q.right > r.right + 2)
                    bad.push('spills out of card: ' + el.className + ' / ' + (k.className || k.tagName));
                });
              });
              document.querySelectorAll('.hd, .sub, .ft').forEach(el => {
                const r = el.getBoundingClientRect();
                if (r.bottom > 1920 || r.right > 1080 || r.left < 0 || r.top < 0) bad.push('outside page: ' + el.className);
              });
              document.querySelectorAll('.mval, .side, .acct, .title, .range, .page, .st, .dt').forEach(el => {
                if (el.scrollWidth > el.clientWidth + 2) bad.push('text too wide: ' + el.className + ' ' + el.textContent.trim());
              });
              const cards = [...document.querySelectorAll('.card')].map(e => e.getBoundingClientRect());
              for (let i = 1; i < cards.length; i++) if (cards[i].top < cards[i-1].bottom) bad.push('cards overlap');
              return [...new Set(bad)];
            }''')
            if issues:
                warnings.append({'out': out, 'issues': issues})
            pg.screenshot(path=out, clip={'x': 0, 'y': 0, 'width': 1080, 'height': 1920})
        b.close()
    return warnings


def page_name(out, i):
    stem, ext = os.path.splitext(out)
    return f'{stem}_p{i}{ext or ".png"}'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('input')
    ap.add_argument('--out', required=True, help='base name; pages are written as <stem>_p1.png, <stem>_p2.png, ...')
    ap.add_argument('--metric', default='impressions', choices=list(METRICS))
    ap.add_argument('--top', type=int, default=10)
    ap.add_argument('--per-page', type=int, default=PER_PAGE, help='posts per 9:16 page (default 5)')
    ap.add_argument('--include-replies', action='store_true')
    ap.add_argument('--include-reposts', action='store_true')
    ap.add_argument('--monthly', action='store_true', help='best post of each month')
    ap.add_argument('--min-impressions', type=float, default=None, help='engagement_rate: minimum impressions (default: median impressions of the eligible posts; 0 = no minimum)')
    ap.add_argument('--keep-recent', action='store_true')
    ap.add_argument('--no-thumbnails', action='store_true')
    ap.add_argument('--lang', default='ja', choices=['ja', 'en'])
    ap.add_argument('--tz', default=None)
    ap.add_argument('--year', default=None)
    ap.add_argument('--start'); ap.add_argument('--end'); ap.add_argument('--run-at')
    ap.add_argument('--title', default=None)
    ap.add_argument('--scale', type=float, default=2.0)
    ap.add_argument('--thumb-cache', default=None)
    ap.add_argument('--save-html', default=None, help='base name; pages are saved as <stem>_p1.html, ...')
    ap.add_argument('--list-json', default=None, help='write the ranked list (links, metrics) as JSON')
    args = ap.parse_args()
    if args.per_page < 1:
        sys.exit('--per-page must be at least 1')

    data = json.load(open(args.input, encoding='utf-8'))
    if args.thumb_cache is None:
        args.thumb_cache = os.path.join(os.path.dirname(os.path.abspath(args.out)), 'thumb_cache')
    items, info = select(data, args)
    if not items:
        sys.exit('no posts matched the conditions')
    pages = build_pages(items, info, data, args)
    outs = [page_name(args.out, i + 1) for i in range(len(pages))]
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    if args.save_html:
        for (h, _), o in zip(pages, outs):
            open(f'{os.path.splitext(args.save_html)[0]}_p{outs.index(o) + 1}.html', 'w', encoding='utf-8').write(h)
    warnings = render_pages(pages, outs, args.scale)
    page_of = {}
    for i, (_, keys) in enumerate(pages):
        for k in keys:
            page_of[k] = i + 1
    lst = []
    for key, p in items:
        txt, _ = preview_source(p)
        lst.append({'rank_or_month': key, 'page': page_of[key], 'id': p.get('id'),
                    'url': p.get('url') or f"https://x.com/{(data.get('account') or {}).get('username','i')}/status/{p.get('id')}",
                    'created_at': p['_dt'].isoformat(), 'type': p.get('type'),
                    'opening': txt.replace('\n', ' ')[:80], 'metric': args.metric, 'value': p['_value'],
                    'impressions': num(p.get('impressions')), 'likes': num(p.get('likes')),
                    'reposts': num(p.get('reposts')), 'replies': num(p.get('replies')),
                    'quotes': num(p.get('quotes')), 'bookmarks': num(p.get('bookmarks')),
                    'has_thumbnail': bool(thumb_source(p)[0])})
    summary = {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in info.items() if k != 'tz'}
    summary['pages'] = len(pages)
    summary['per_page'] = args.per_page
    if args.list_json:
        json.dump({'summary': summary, 'pages': outs, 'items': lst}, open(args.list_json, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if REPLACEMENT_SEEN:
        summary['posts_with_unreadable_characters'] = sorted(set(REPLACEMENT_SEEN))
        print('[warn] some texts contain U+FFFD (shown as 〓); re-read those posts to get the original text', file=sys.stderr)
    for w in warnings:
        print('[warn] layout: ' + json.dumps(w, ensure_ascii=False), file=sys.stderr)
    print(json.dumps({'outs': outs, 'summary': summary}, ensure_ascii=False))
    for x in lst:
        print('p' + str(x['page']), x['rank_or_month'], x['created_at'][:16], x['type'], x['value'], x['impressions'], x['likes'], x['opening'][:50], x['url'])


if __name__ == '__main__':
    main()
