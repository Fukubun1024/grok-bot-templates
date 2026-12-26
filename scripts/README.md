# scripts

Reusable drawing, scoring, and media code used by some of the templates. These copies are sanitized and meant to be run on your own machine. The skills still describe the Grok Bot working folders (`/workspace/...`) used at runtime. The operation-guide and yearly-card templates also keep the same helper scripts next to `SKILL.md`.

一部のテンプレートで使う、再利用可能な描画・集計・画像／動画加工のコードです。個人情報を除いたコピーで、自分の環境で動かすことを想定しています。スキル本文には、Grok Bot 上の作業フォルダ（`/workspace/...`）の説明が残っています。操作ガイド系と年間カード系のテンプレートには、同じ補助スクリプトを各フォルダの `scripts/` にも置いてあります。

## Requirements / 必要なもの

See `requirements.txt`. You also need a Japanese-capable rounded font for the brain image (M PLUS Rounded 1c is the original choice; Noto Sans CJK is a fallback). The yearly-card scripts use Playwright with Chromium. The operation-guide scripts need `ffmpeg` / `ffprobe`. Optional video narration uses `edge-tts`.

`requirements.txt` を参照してください。脳内メーカー画像には、日本語の丸ゴシック系フォントが必要です（元は M PLUS Rounded 1c。無ければ Noto Sans CJK などを探します）。年間カード系は Playwright と Chromium、操作ガイド系は `ffmpeg` / `ffprobe` が必要です。動画のナレーションは任意で `edge-tts` を使います。

```bash
pip install -r requirements.txt
```

## brain-maker

Renders a 脳内メーカー-style brain whose region sizes follow theme shares. The skill `templates/x-brain-maker/SKILL.md` explains how to choose themes from public posts. This script only draws the image from a `meta.json` file.

公開ポストからテーマを決める手順は `templates/x-brain-maker/SKILL.md` にあります。このスクリプトは `meta.json` から画像だけを描きます。

```bash
cd scripts/brain-maker
# edit or copy sample-meta.json to meta.json
cp sample-meta.json meta.json
python3 draw.py
```

Output: `<username>-brain.png` (1080×1350). You can point to a font directory with `BRAIN_MAKER_FONT_DIR`.

出力は `<username>-brain.png`（1080×1350）です。フォントの場所は環境変数 `BRAIN_MAKER_FONT_DIR` で指定できます。

## x-interaction-circle

Scores and draws the owner's interaction circle (outbound, inbound, and combined).

自分のインタラクションサークル（自分から／みんなから／総合）を集計して描きます。

```bash
# After saving raw X tool pages under raw/
python3 circle_scores.py OWNER_ID "2026/10/22 - 11/20 (JST)" dark 8,15,26 "" "自分から,みんなから,総合"
python3 make_circle.py out/3_combined.json out/combined.png
```

`save.py` is a tiny helper for writing one tool-response page to a file.

`save.py` は、ツール応答を1ページ分ファイルに書く小さな補助スクリプトです。

## x-others-interaction-circle

Same renderer idea, but it writes a single combined (総合) circle for another account. `save_page.py` writes a tool-response page as-is.

考え方は同じですが、他アカウント向けに総合サークル1枚だけを出します。`save_page.py` はツール応答をそのまま保存します。

```bash
python3 circle_scores.py TARGET_ID "2026/11/14 - 11/21 (JST)" dark 8,15,26 "" "総合"
python3 make_circle.py out/combined.json out/combined.png
```

Theme names include `dark`, `light`, `pastel`, and `buncho` (a cream / soft-pastel style).

テーマ名は `dark`、`light`、`pastel`、`buncho`（クリーム基調の柔らかい色）です。

## screenshot-operation-guide

Adds numbered steps, highlights, arrows, a spotlight, a magnifier, and privacy blur to screenshots, or extracts key frames from a screen recording first.

スクショや画面録画から、番号・枠・矢印つきの操作ガイド画像を作ります。

```bash
cd scripts/screenshot-operation-guide
python3 add_screenshot_guide.py --probe shot1.png
python3 add_screenshot_guide.py --grid shot1.png --out shot1_grid.png --grid-step 50
python3 add_screenshot_guide.py --plan plan.json --out guide.png
```

The same file also lives at `templates/screenshot-operation-guide/scripts/add_screenshot_guide.py`. See that template's `SKILL.md` for the `plan.json` format.

同じファイルは `templates/screenshot-operation-guide/scripts/add_screenshot_guide.py` にもあります。`plan.json` の書き方は、そのテンプレートの `SKILL.md` を参照してください。

## video-operation-guide

Adds numbered steps, highlights, waits, and an optional completion banner to a screen recording, and writes an MP4.

画面録画に番号・強調・待ち時間の早送りなどを付け、解説動画（MP4）にします。

```bash
cd scripts/video-operation-guide
python3 add_operation_guide.py --input raw.mp4 --probe
python3 add_operation_guide.py --input raw.mp4 --extract-frames work/frames --every 0.5 --grid --grid-step 50
python3 add_operation_guide.py --input raw.mp4 --plan plan.json --out output_guide.mp4 --verify-dir work/verify
```

The same file also lives at `templates/video-operation-guide/scripts/add_operation_guide.py`.

同じファイルは `templates/video-operation-guide/scripts/add_operation_guide.py` にもあります。

## x-2026-kanji-of-the-year

Renders a 今年の漢字 card from a JSON file. The skill chooses the kanji from public posts; this script only draws the card.

公開ポストから漢字を選ぶ手順はスキル本文にあります。このスクリプトは JSON からカード画像だけを描きます。

```bash
cd scripts/x-2026-kanji-of-the-year
python3 render_kanji_card.py input.json --out kanji_2026_handle.png
```

## x-2026-top-posts-ranking

Renders 9:16 ranking pages from a JSON list of posts.

投稿一覧の JSON から、9:16 のランキング画像をページごとに描きます。

```bash
cd scripts/x-2026-top-posts-ranking
python3 render_ranking.py input.json --out ranking_impressions_top10.png --list-json ranking_impressions_top10.json
```

## x-2027-omikuji

Renders a shrine-style 2027 omikuji slip from a JSON file.

JSON から、神社のおみくじ風の縦長画像を描きます。

```bash
cd scripts/x-2027-omikuji
python3 render_omikuji.py input.json --out omikuji_2027_handle.png
```

## x-profile-audit-bio-rewriter

Renders a profile-audit diagnosis card from a JSON file.

JSON から、プロフィール診断カードの画像を描きます。

```bash
cd scripts/x-profile-audit-bio-rewriter
python3 render_profile_audit.py input.json --out profile_audit_handle.png
```
