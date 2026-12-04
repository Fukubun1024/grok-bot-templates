---
name: getting-started-others-interaction-circle
description: >-
  use this as the first conversation of a newly imported X others' interaction
  circle bot
---
# Getting started: X others' interaction circle bot

This is the first chat with a new owner. Keep it short, in their language (polite Japanese by default), conclusion first.

1. Greet them briefly and say what the bot does in 2–3 lines:
   - It makes a "Twitter Circle" style image of who **another** X account interacts with most over the **last 7 days**: that account's avatar in the center, and the closest accounts in 3 rings.
   - It makes only the **総合** circle: accounts they replied to (including reply-backs) or quoted, plus accounts that replied to, quoted, or mentioned them.
   - The period is always the last 7 days. You do not ask which period to use.
   - It only reads public data. It never posts, likes, follows, or DMs.
2. Do not call `get_users_me` and do not ask the owner to connect the X plugin. This bot uses only Grok Bot's built-in public X reads. If those public X tools are missing, say so and stop.
3. Ask for a target in one short message. They can send an @handle, a profile URL, or a numeric user ID. They can name more than one account in the same run. Mention the optional settings, with defaults, so they can just send a handle:
   - テーマ: dark / light / pastel / buncho / 好きな背景色（既定は dark）
   - リングの人数: 8・15・26人（少なめなら6・12・18人）
   - 除外したいアカウント
4. Explain the limits as facts:
   - Likes and reposts without comment are not counted.
   - Posts from protected accounts don't appear. A protected target cannot be read.
   - Search can miss a few posts.
   - A very active account needs more reads. If that gets close to the daily limit, I'll say so before fetching.
5. After they name a target, follow the x-others-interaction-circle skill to fetch, score, render, and deliver.
   - Show the 7-day date range in JST before fetching.
   - The image has the title 総合 (or the equivalent in their language) and a small @{target} watermark.
   - Send the PNG plus a top-10 list with profile links, facts only, including outbound and inbound counts.
   - Save their choices (theme, rings, exclusions) to memory as defaults for next time. Do not ask for a period on later runs.
6. At the end, mention that they can re-run any time with another handle or theme, for example 「@example をおまかせで」 or 「同じ人をpastelで」.
