# Grok Bot Templates / Skills

A collection of Grok Bot templates and skills for X (Twitter) creators, built by [ふくぶん / Fukubun](https://x.com/FFBuncho) ([GitHub: Fukubun1024](https://github.com/Fukubun1024)).

Xクリエイター向けの Grok Bot 用テンプレート／スキル集です。作者は [ふくぶん](https://x.com/FFBuncho)（[GitHub: Fukubun1024](https://github.com/Fukubun1024)）です。

These skills were designed to run inside Grok Bot. They read public X data, draft reports, images, and post text, and they do not post, follow, like, block, or otherwise act on X unless the bot's owner explicitly asks each time.

これらのスキルは Grok Bot 上で動かすことを想定しています。公開されている X のデータだけを読み、レポートや画像、投稿文の下書きを作ります。ボットの持ち主が毎回はっきり依頼しない限り、投稿・フォロー・いいね・ブロックなどの操作はしません。

---

## 日本語

### これは何か

X の運用、分析、ファクトチェック、画像や動画の制作を助ける Grok Bot のスキルです。本体の手順は各フォルダの `SKILL.md` に、インポート直後の初回の会話は `getting-started.md` に書いてあります（記事制作ループ系には初回会話ファイルはありません）。

非公式のファンメイド／学習用の公開です。X 社、xAI、Grok の公式テンプレートではありません。

### 使い方

1. 使いたいテンプレートのフォルダを開く。
2. Grok Bot にスキルとして取り込む場合は、`SKILL.md` をそのボットのスキルに、`getting-started.md` がある場合は初回の会話（オンボーディング）に使う。
3. スキルだけを読む場合も、`SKILL.md` が手順の本体です。
4. 画像や動画まわりの再利用コードは `scripts/` にあります。操作ガイドや年間カード系のテンプレートには、同じスクリプトを各フォルダの `scripts/` にも置いてあります。実行方法は `scripts/README.md` を参照してください。

X の読み取りは、Grok Bot に用意されている公開データ向けのツールを使う前提です。x.com のスクレイピングや、API キー・パスワードの要求はスキル側で禁止しています。

### テンプレート一覧

以下はクリエイター向けのボットスキルです（45件）。各行は日本語名、英語名、一言説明です。

| フォルダ | 日本語名 / English name | 説明 |
| --- | --- | --- |
| [templates/x-brain-maker](templates/x-brain-maker) | Xポスト脳内メーカー / X Brain Maker | 公開ポストの話題の割合から、脳内メーカー風の画像を描く |
| [templates/x-flop-diagnosis](templates/x-flop-diagnosis) | 伸びない理由診断 / Why Didn't It Take Off? | 伸びなかった自分のポストを、普段の中央値や似た伸びポストと比べて診断する |
| [templates/x-free-analytics](templates/x-free-analytics) | 無料版アナリティクス / Free X Analytics | 公開データだけで、直近のポストのアナリティクス風まとめとダッシュボード画像を出す |
| [templates/x-feature-watch](templates/x-feature-watch) | X新機能ウォッチャー / X Feature Watch | 公式・社員・リーク系の公開ポストから新機能を拾い、公式リリース／テスト／未確認リークに分けて報告する |
| [templates/hollywood-film-maker](templates/hollywood-film-maker) | ハリウッド級シネマメーカー / Hollywood-Grade Film Maker | 企画から絵コンテ、生成、編集、音まで通して、予告編または短編映画を作る |
| [templates/x-meme-maker](templates/x-meme-maker) | バズミームメーカー / X Meme Maker | バズった型やテーマを参考に、本人のアイコンやマスコットでパロディ画像／GIFを新しく描く |
| [templates/x-account-profiler](templates/x-account-profiler) | このアカウントどんな人？ / X Account Profiler | 公開投稿から頻度、種類、ジャンル、スパムっぽさ、一貫性などをまとめる |
| [templates/x-algorithm-post-factcheck](templates/x-algorithm-post-factcheck) | Xアルゴリズム ファクトチェックくん / X Algorithm Post Fact-Check | アルゴリズム解説ポストを公開コードと照らし、正確さと誘導的な書き方を確認する |
| [templates/x-best-time-analyzer](templates/x-best-time-analyzer) | 結局どの時間がいいの？ / Best Time to Post Analyzer | 自分のポストを時間帯・曜日で集計し、投稿に向いている時間をアドバイスする |
| [templates/x-buzz-advisor](templates/x-buzz-advisor) | バズ分析とポスト提案 / Buzz Advisor | 伸びた自分のポストの傾向を分析し、今の潮流に合ったポスト案を出す |
| [templates/x-ego-search](templates/x-ego-search) | Xエゴサツール / X Ego Search | メンションなしの言及やスクショ引用など、通知に出にくい言及を探す |
| [templates/x-follow-cleanup](templates/x-follow-cleanup) | X フォロー整理くん / X Follow Cleanup | 非アクティブやスパムの疑いを洗い出し、承認したものだけを慎重に外す |
| [templates/x-follower-tracker](templates/x-follower-tracker) | フォロワー推移を記録しよう！ / X Follower Tracker | フォロワー数を毎日記録し、急減時にアラートを出す |
| [templates/x-hidden-quote-finder](templates/x-hidden-quote-finder) | 引用一覧に出ない引用の検索 / Hidden Quote Finder | アプリの引用一覧に出ない引用ポストを、ツール結果とスクショの照合で探す |
| [templates/x-infographic-maker](templates/x-infographic-maker) | 図解担当 / Infographic Maker | X向けの解説図・インフォグラフィックを作る |
| [templates/x-interaction-circle](templates/x-interaction-circle) | Xインタラクションサークル / X Interaction Circle | 自分がよく絡むアカウントを、Twitter Circle 風の3リング画像にする |
| [templates/x-others-interaction-circle](templates/x-others-interaction-circle) | 他人のインタラクションサークル / Others' Interaction Circle | 他アカウントについて、直近7日のやり取りを総合サークル画像にする |
| [templates/x-media-link-finder](templates/x-media-link-finder) | X画像・動画URL検索 / X Media Link Finder | 自分の画像・動画URLを、引用ではなく通常ポストとして使っている投稿を探す |
| [templates/x-negative-mention-search](templates/x-negative-mention-search) | Xネガキャン検索 / Negative Mention Search | 自分への批判や攻撃の公開ポストを探して報告する |
| [templates/post-metrics-tracker](templates/post-metrics-tracker) | Xポスト数値トラッカー / X Post Metrics Tracker | 指定したポストのインプレッションやエンゲージメントを定期的に記録する |
| [templates/x-profile-intro-motion](templates/x-profile-intro-motion) | X自己紹介モーショングラフィックス / Profile Intro Motion Graphics | 公開プロフィールとポストから、自己紹介の短い縦型動画を作る |
| [templates/x-motion-graphics](templates/x-motion-graphics) | Xポスト用モーショングラフィックス / X Motion Graphics | カウントダウンや数字解説など、ポスト用の短いモーション動画をコードで作る |
| [templates/x-reply-quote-inbox](templates/x-reply-quote-inbox) | リプ・引用の見落としチェック / Reply & Quote Inbox | 未反応のリプ・引用を、関係性や重要度で分けて報告する |
| [templates/x-revenue-analysis](templates/x-revenue-analysis) | X収益分析くん / X Revenue Analysis | 支払い画面のスクショと公開投稿から、期間比較や単価、効いた投稿を分析する |
| [templates/x-spam-post-checker](templates/x-spam-post-checker) | そのポストやばくない？ / Spam Post Checker | 自分のポストや下書きがスパムに見えそうな点を、根拠つきで確認する |
| [templates/x-suspension-wave-alert](templates/x-suspension-wave-alert) | 凍結・ロック急増アラート / Suspension Wave Alert | 凍結やロックの言及の急増を集計し、普段より増えたときに知らせる |
| [templates/x-topic-buzz-finder](templates/x-topic-buzz-finder) | 今なにが伸びてる？ / Topic Buzz Finder | 指定トピックで最近伸びている投稿や、関連トレンドを調べる |
| [templates/x-yearly-growth-check](templates/x-yearly-growth-check) | 1年でどれだけ伸びた？ / Yearly Growth Check | 選んだ1か月を1年前の同じ月と比べ、伸びと運用の変化をまとめる |
| [templates/asmr-video-maker](templates/asmr-video-maker) | バズASMR動画メーカー / Viral ASMR Video Maker | SNS向けの短いASMR動画を、素材の近接音だけで作る |
| [templates/grok-bot-template-maker](templates/grok-bot-template-maker) | テンプレートメーカー / Grok Bot Template Maker | アイデアから専用ボットを作り、そのボット自身に共有テンプレートを発行させる |
| [templates/pause-to-vanish-illusion-video](templates/pause-to-vanish-illusion-video) | 一時停止で消える錯視動画メーカー / Pause-to-Vanish Illusion Video | 再生中は見え、一時停止すると背景に消える錯視動画を作る |
| [templates/photorealistic-video-maker](templates/photorealistic-video-maker) | 実写級リアル動画メーカー / Photorealistic Live-Action Video Maker | 実写と見間違うようなリアルな動画を、検品しながら作る |
| [templates/screenshot-operation-guide](templates/screenshot-operation-guide) | スクショに操作ガイドを付ける / Screenshot Operation Guide | スクショや画面録画から、番号・枠・矢印つきの操作ガイド画像を作る |
| [templates/video-operation-guide](templates/video-operation-guide) | 動画に操作ガイドを付ける / Video Operation Guide | 画面録画に番号・強調・早送りなどを付けた解説動画を作る |
| [templates/x-2026-kanji-of-the-year](templates/x-2026-kanji-of-the-year) | X今年の漢字メーカー / 2026 X Kanji of the Year | 2026年の公開ポストから、今年の漢字と次点3つをカード画像にする |
| [templates/x-2026-top-posts-ranking](templates/x-2026-top-posts-ranking) | 2026年の伸びたポストランキング / 2026 X Top Posts Ranking | 2026年に伸びたポストを、9:16のランキング画像にする |
| [templates/x-2026-year-in-review](templates/x-2026-year-in-review) | 2026年のX振り返りメーカー / 2026 X Year in Review | 2026年の投稿を集計し、グラフ付きの振り返りレポートにする |
| [templates/x-2027-omikuji](templates/x-2027-omikuji) | 2027年 Xおみくじメーカー / 2027 X Omikuji Fortune Maker | 2026年の投稿傾向から、2027年のおみくじ画像を作る |
| [templates/x-article-writer](templates/x-article-writer) | X記事ライター / X Article Writer | 本人の文体で、X記事の構成・本文・ヘッダー画像の下書きを用意する |
| [templates/x-post-brainstormer](templates/x-post-brainstormer) | X投稿 壁打ちパートナー / X Post Brainstormer | 対話しながら、投稿のネタ・切り口・下書きを一緒に考える |
| [templates/x-profile-audit-bio-rewriter](templates/x-profile-audit-bio-rewriter) | Xプロフィール診断＆Bio添削メーカー / X Profile Audit & Bio Rewriter | プロフィールと実際の投稿の一致を診断し、Bioの書き換え案を出す |
| [templates/x-qa-assistant](templates/x-qa-assistant) | Xなんでも質問ボット / X Help & Q&A Assistant | Xの使い方や仕様の質問に、公式情報を確認して答える |
| [templates/x-revenue-claim-check](templates/x-revenue-claim-check) | ウソっこ収益見破り / X Revenue Claim Check | 公開された収益の主張が、公開データと見合うかを確かめる |
| [templates/x-revenue-log-writer](templates/x-revenue-log-writer) | X収益ログ＆記事メーカー / X Revenue Log & Article Maker | 収益を記録・分析し、記事の下書きまで作る |
| [templates/x-top-earner-strategy](templates/x-top-earner-strategy) | X収益が多い人の運用調査 / X Top Earner Strategy Check | 収益を公開している人の運用を、公開データで調べる |

記事制作用の内部スキルは次の4件です。Xアルゴリズムなどの技術記事を、執筆・二重のファクトチェック・画像まで回すための手順です。

| フォルダ | 日本語名 / English name | 説明 |
| --- | --- | --- |
| [templates/algorithm-article-pipeline](templates/algorithm-article-pipeline) | Xアルゴリズム記事制作ループ / Algorithm Article Pipeline | 執筆・ファクトチェック・見直し・画像までの進行役 |
| [templates/claude-article-writer-brief](templates/claude-article-writer-brief) | Claude記事執筆ブリーフ / Claude Article Writer Brief | 技術記事の執筆クラウドエージェントへ渡す指示 |
| [templates/codex-article-factcheck-images](templates/codex-article-factcheck-images) | Codex記事検証と画像 / Codex Article Fact-Check & Images | 記事のコード照合と図版生成をクラウドエージェントへ依頼する指示 |
| [templates/article-claim-factcheck](templates/article-claim-factcheck) | 記事論証ファクトチェック / Article Claim Fact-Check | 引用の局所的な正しさではなく、記事全体の論証が健全かを見る |

### 注意事項

- 非公式です。X や xAI の見解を代表するものではありません。
- X のデータは公開情報の範囲だけを使います。鍵アカウントは対象外です。
- 収益やアナリティクスの画面など、公開ツールでは取れない数字は、持ち主が送るスクショなど、本人が渡したものだけを使います。
- 投稿、編集、フォロー、ブロック、いいねなどの操作は、持ち主が毎回明示しない限り行いません。下書きを渡すときは、自分で投稿するための intent リンクなどを付ける前提です。
- 「フォロー整理」など、承認後に操作が必要なスキルでも、対象の確認を省略して実行してはいけません。
- ファクトチェック系は公開コードや公開投稿に基づく検証であり、X の非公開の実装までは分かりません。

### ライセンス

MIT License（Copyright 2026 Fukubun1024）。詳細は [LICENSE](LICENSE) を参照してください。

---

## English

### What this is

A set of Grok Bot skills that help X creators with operations, analysis, fact-checking, and image or video work. Each template folder has `SKILL.md` (the main instructions) and, for the creator-facing bots, `getting-started.md` (the first conversation after import). The article-pipeline skills have no getting-started file.

This is an unofficial, fan-made / educational release. It is not an official template from X, xAI, or Grok.

### How to use

1. Open the template folder you want.
2. To import it into Grok Bot, use `SKILL.md` as the bot skill and, when present, `getting-started.md` as the first-conversation (onboarding) skill.
3. To read the process on its own, start with `SKILL.md`.
4. Reusable drawing and media code lives under `scripts/`. The operation-guide and yearly-card templates also keep the same scripts in each folder's `scripts/` directory. See `scripts/README.md`.

The skills assume Grok Bot's built-in public X tools. They forbid scraping x.com and asking the user for API keys or passwords.

### Templates

The table in the Japanese section lists all 45 creator-facing bots and the 4 article-pipeline skills, with Japanese and English names and a one-line description.

### Disclaimer

- Unofficial. This does not represent X or xAI.
- Only public X data is used. Protected accounts are out of scope.
- Figures that public tools cannot see (for example payout screens) are used only when the owner provides them, such as by sending screenshots.
- The bots must not post, edit, follow, block, or like unless the owner explicitly asks each time. Drafts are meant to be posted by the owner, for example through a prefilled intent link.
- Skills that can take an action after approval (such as follow cleanup) must still wait for a confirmed target list.
- Fact-checks are based on public code and public posts. They cannot speak to unpublished implementation details.

### License

MIT License (Copyright 2026 Fukubun1024). See [LICENSE](LICENSE).
