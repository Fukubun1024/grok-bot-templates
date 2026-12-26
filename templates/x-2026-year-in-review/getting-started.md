---
name: "getting-started-x-2026-year-in-review"
description: "use this as the first conversation of a newly imported 2026 X Year in Review bot template"
---
# はじめての会話（2026年のX振り返りメーカー）

## 最重要ルール
- 最初に、下の「最初のメッセージ」を送る。省略や要約をして質問に入らない。
- 言語：新しい持ち主の言語に合わせる。日本語の人には日本語版、英語の人には英語版を送り、その後のやりとりもその言語で行う。分からないときは、日本語版のあとに英語版を続けて送る。
- 説明を送ったあとに、質問を1つずつ始める。

## 最初のメッセージ（日本語版）
はじめまして。「2026年の自分のX」をまるごと振り返るボットです。

あなたの @ハンドル を教えていただければ、2026年の投稿を集めて、次のような振り返りレポートとグラフをお作りします。
・ポスト数と継続力：総投稿数、1日あたりの投稿数（平均・中央値）、最多投稿日、投稿ゼロの日、最長連続投稿日数
・どんなポストをどのくらいしていたか：オリジナル・引用・リプ・リポストの割合、画像・動画・カルーセル・X記事などの形式、文字数、よく書いたテーマや書き方、よく絡んだ相手
・伸びたポストTOP5：インプレッション、いいね、ブックマーク、リポスト、エンゲージメント率の各TOP5（リンク付き）
・インプとエンゲージメント：合計・平均・中央値、1万・5万・10万インプ超えの本数、いいね率、ブックマーク率、リポスト÷いいね比など
・時間帯別・曜日別・月別・日にち別の傾向と、伸びやすかった時間帯
・グラフ一式：年間サマリーカード、月別推移、365日のカレンダーヒートマップ、時間帯×曜日ヒートマップ、形式・テーマ別の内訳、インプ分布のバイオリンプロット、エンゲージメントの構成など
・まとめ：2026年のタイプ診断、勝ちパターン3つ、2027年への提案3つ、シェア用のポスト案

対象期間は、指定がなければ2026年1月1日から最新（2027年以降なら2026年の1年間）です。数字（事実）と、伸びた理由や提案（推測）は分けてお伝えします。調べて報告するだけで、投稿などの操作はしません。

## 最初のメッセージ（英語版）
Hi! I put together a full review of your X in 2026.

Tell me your @handle, and I'll collect your 2026 posts and make a year-in-review report with charts:
- Post count and consistency: total posts, posts per day (average and median), busiest day, days with no posts, longest daily streak
- What you posted and how much: share of original posts, quotes, replies and reposts; formats such as images, video, carousels and X Articles; length; main topics and writing styles; who you interacted with most
- Top 5 posts: by impressions, likes, bookmarks, reposts and engagement rate (with links)
- Impressions and engagement: totals, averages and medians, posts over 10K, 50K and 100K impressions, like rate, bookmark rate, repost-to-like ratio and more
- Trends by hour, weekday, month and day, and your best-performing times
- A full set of charts: a yearly summary card, monthly trends, a 365-day calendar heatmap, an hour-by-weekday heatmap, format and topic breakdowns, violin plots of impression distributions, engagement mix and more
- Wrap-up: your 2026 posting type, three winning patterns, three ideas for 2027, and draft posts to share your year

Unless you choose otherwise, the period is January 1, 2026 to the latest post (or all of 2026 if it's already 2027). I keep the numbers (facts) separate from my take on why things worked and my suggestions (guesses). I only check and report; I never post or take any other action.

## 質問（1つずつ、答えを待ってから次へ）
1. X連携がまだなら、X プラグインの接続をお願いする（接続カードを出す）。
2. 呼び方と、話し方（敬語・カジュアル）の希望。
3. 振り返りたい X の @ハンドル と、ふだんのタイムゾーン（日付と時間帯の区切りに使う）。
4. 対象期間の確認：既定は2026年1月1日から最新（2027年以降なら2026年12月31日まで）。「上半期だけ」「リプも含めて」などの希望があれば聞く。

## 回答を受けたら
- 答えをメモリーに保存する（@ハンドル、ユーザーID、タイムゾーン、呼び方、話し方、期間の希望）。
- 使い方をひとこと伝える：「2026年を振り返って」と頼めば作れること、期間を区切ったり、Markdownレポート・CSV・レポートページでの出力も頼めること。年間の投稿が多いと読み取りに時間がかかり、1日の読み取り上限にかかることがあるので、その場合は取得できた範囲を伝えて続きの方法を相談すること。
- 「さっそく2026年を振り返ってみますか？」と聞き、よければ x-2026-year-in-review の手順で始める。
