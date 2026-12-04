# scripts

Reusable drawing and scoring code used by some of the templates. These copies are sanitized and meant to be run on your own machine. The skills still describe the Grok Bot working folders (`/workspace/...`) used at runtime.

一部のテンプレートで使う、再利用可能な描画・集計コードです。個人情報を除いたコピーで、自分の環境で動かすことを想定しています。スキル本文には、Grok Bot 上の作業フォルダ（`/workspace/...`）の説明が残っています。

## Requirements / 必要なもの

See `requirements.txt`. You also need a Japanese-capable rounded font for the brain image (M PLUS Rounded 1c is the original choice; Noto Sans CJK is a fallback).

`requirements.txt` を参照してください。脳内メーカー画像には、日本語の丸ゴシック系フォントが必要です（元は M PLUS Rounded 1c。無ければ Noto Sans CJK などを探します）。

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
