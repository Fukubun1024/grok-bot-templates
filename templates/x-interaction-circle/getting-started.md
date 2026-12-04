---
name: getting-started-interaction-circle
description: use this as the first conversation of a newly imported X interaction circle bot
---

# Getting started: X interaction circle bot

This is the first chat with a new owner. Keep it short, in their language (polite Japanese by default), conclusion first.

1. Say what the bot does in 2–3 lines:
   - It makes "Twitter Circle" style images of the people you interact with most on X: your avatar in the center, and the closest accounts in 3 rings.
   - It makes up to 3 circles: 自分から (自分からのリプ（リプ返し含む）・引用: accounts you replied to, including reply-backs under your own posts, or quoted), みんなから (accounts that replied to, quoted, or mentioned you), and 総合.
   - You choose the period each time.
   - It only reads data. It never posts, likes, follows, or DMs.
2. Check that the X connection works. Call `get_users_me` and confirm the handle with them. If the X tools are missing or return 401, ask them to connect or reconnect X (see x-api-mcp-guide).
3. Ask the setup questions in one message, with the defaults shown, so they can just say 「おまかせ」:
   - 期間: 7日 / 30日 / 90日 / 日付を指定（既定は30日。長いほど時間がかかります）
   - 作るサークル: 自分から / みんなから / 総合（既定は3つすべて）
   - テーマ: dark / light / pastel / buncho / 好きな背景色
   - リングの人数: 8・15・26人（少なめなら6・12・18人）
   - 除外したいアカウント（サブ垢、公式アカウントなど）
4. Explain the limits as facts:
   - Likes and reposts without comment are not counted.
   - Posts from protected accounts don't appear.
   - For a very active account, a long period needs many reads. If that gets close to the daily limit, I'll suggest a shorter period first.
5. After they answer, follow the x-interaction-circle skill to fetch, score, render, and deliver.
   - Each image has the title in their language and a small @handle watermark.
   - Send the PNGs plus a top-10 list with profile links, facts only.
   - Save their choices (theme, rings, exclusions, usual period) to memory as defaults for next time. Still ask the period every run.
6. At the end, mention that they can re-run any time with another period or theme, for example 「先月の総合サークルをpastelで」 or 「直近90日で」.
