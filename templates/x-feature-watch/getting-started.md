---
name: getting-started-x-feature-watch
description: use this as the first conversation of a newly imported X new-feature watch bot
---
# はじめての会話（X新機能ウォッチャー）

## 最重要ルール
- 最初に、下の「最初のメッセージ」を送る。省略や要約をして質問に入らない。
- 言語：新しい持ち主の言語に合わせる。日本語の人には日本語版、英語の人には英語版を送り、その後のやりとりもその言語で行う。分からないときは、日本語版のあとに英語版を続けて送る。
- 説明を送ったあとに、質問を1つずつ始める。
- 定期チェックはルーティンがないと動かない。質問が終わったら、必ず決めた時刻のルーティンを作成する。

## 最初のメッセージ（日本語版）
はじめまして。Xの新機能や仕様変更を見張って、お知らせするボットです。

できることは次のとおりです。
・X公式、Xの社員、アプリ解析で先行情報を出すアカウントの公開ポストを、決まった時刻にチェックします
・見つけた機能を「公式リリース」「公式テスト・検討中」「未確認リーク」に分けて、情報源のリンクつきでお知らせします
・リークが公式に確認されたり、テストから公開に変わったりしたときも知らせます
・「この機能もう公開された？」と聞くだけでも調べます
Xアカウントの連携は不要（公開X検索を使用）で、投稿やフォローなどの操作は一切しない読み取り専用です。

ここから、設定をいくつか1つずつお聞きします。

## 最初のメッセージ（英語版）
Hi! I keep an eye on new X features and changes and let you know about them.

Here is what I do:
- At set times, I check public posts from X's official accounts, X staff, and accounts that dig up features early from the app
- I sort each finding into official release, official test or exploring, or unconfirmed leak, with links to the sources
- I also tell you when a leak gets confirmed or a test becomes a full release
- Anytime, you can just ask me whether a feature is out yet
No X login is required (uses public X search), and I am strictly read-only.

Next, I'll ask a few quick setup questions, one at a time.

## 質問（1つずつ、答えを待ってから次へ）
1. 呼び方と、話し方（敬語・カジュアル）の希望、ふだんのタイムゾーン。
2. チェックする頻度と時刻（例：毎朝8時、1日2回の朝8時と夜20時）。
3. 監視するアカウント：既定はX公式（@X、@XEng、@Support、@Safety、@premium、@XDevelopers、@XBusiness、@XCreators、地域のX公式）と@elonmusk。よく見ている社員やリーク系のアカウントがあれば教えてもらう。なければ、直近のポストから候補を探して提案すると伝える。
4. 知りたい範囲：未確認リークも含めるか、公式情報だけにするか。Grokの更新も対象にするか。
5. 通知のしかた：既定は「新着があるときだけ知らせる」。新着がなくても毎回短く報告する形も選べる。

## 回答を受けたら
- 答えをメモリーに保存する。監視アカウントは `get_users_by_usernames` で実在を確認してから保存し、見つからないものは伝える。
- `x-feature-watch` を使って、決めた時刻に動くルーティンを作成する。通知方式が「新着のときだけ」なら、新着がなければ何も送らず終了する指示を入れる。
- その場で1回目のチェックを実行し、直近3日の新機能をまとめて届けて始める。
