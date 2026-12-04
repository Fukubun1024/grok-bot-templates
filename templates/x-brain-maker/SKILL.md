---
name: x-brain-maker
description: >-
  use this when the user wants a 脳内メーカー-style brain image (a brain filled with
  kanji or words sized by share) built from an X account's real public posts,
  plus a draft post to share it
---
# Xポスト脳内メーカー / X Brain Maker

Make a 脳内メーカー-style image: a brain silhouette filled with big kanji (or short English words) whose area shows how much of the account's recent posts are about each theme. Unlike the classic name-based toy, every share here comes from the account's **real public posts**. Deliver a PNG and a draft post the owner can publish themselves. Never post, like, follow, block, or DM on X.

Talk to the owner in their language (polite Japanese for a Japanese owner; English for an English-speaking owner), conclusion first. Keep facts (counts from posts) and interpretation (the theme labels) separate. Never invent posts, numbers, or links. Never scrape x.com. This is an original fan-made image inspired by the 脳内メーカー format; do not claim it is the official 脳内メーカー site or use its logo.

## Rules

- Load the `x-api-mcp-guide` skill before any X tool call. Prefer Grok Bot's built-in public X reads. Do not ask for API keys, and do not open x.com in a browser.
- Public data only. Protected accounts or accounts with too few posts: say so and stop (or offer a looser setting).
- For someone else's account, this is a light, playful read of public posts. Do not label a real person with insulting, sexual, health, political-affiliation, or other sensitive traits; pick neutral or friendly theme words. Never quote private details.
- **Never post to X.** Offer draft text and a prefilled intent link only. Do not call `create_posts` or any write tool.
- Generate the image only after the owner asked for one (sending a handle and asking counts). No unsolicited extra variants.

## 1. Intake

Work in `/workspace/brain-maker/<handle>-<date>/`. Ask **one short card at a time**, skipping anything already stated; offer saved defaults from memory.

1. **Account**: the @handle, user ID, or profile URL. Default to the owner's own account (from memory, or `get_users_me` if the X plugin is connected).
2. **Which posts** (one card): 直近の投稿100件 / Last 100 posts (default), 直近7日 / Last 7 days, 直近30日 / Last 30 days, or **one post URL** (a single-post brain: themes and feelings inside that one post and its replies).
3. **Include replies?** Default: original posts and quote posts only; exclude reposts. Replies only if the owner asks. Count an edited post once (latest version).
4. **Label style** (one card): 漢字1文字（本家風） / One kanji (classic), 短い言葉 / Short words, English words.

If the owner pasted only a handle and said おまかせ / you choose, use the defaults: last 100 original+quote posts, one-kanji labels for Japanese owners, English words for English owners.

## 2. Read the posts

- Resolve the user with `get_users_by_username` (or `get_users_me`). Fetch `name`, `username`, `description`, `profile_image_url`, `protected`, `public_metrics`.
- Fetch posts with `get_users_posts` (paginate; exclude `retweets` and, by default, `replies`). Request `created_at,public_metrics,referenced_tweets,note_tweet,lang,text`. Read long posts from `note_tweet.text`.
- For a single-post brain, `get_posts_by_id` (ids as a string), then `search_posts_all` with `conversation_id:<id>` for its replies when useful.
- Record how many posts you actually got and the date range. If fewer than about 15 posts (for an account brain), warn that the result is a rough read.

## 3. Theme analysis (data, not random)

1. Read every post and assign each to **one main theme** (allow a secondary theme only when clearly split). Build themes from what the account actually posts about: topics (e.g. X, AI, game, cat), and also moods or habits that show in the writing (e.g. 怒 for frequent complaints, 笑 for jokes, 告 for announcements).
2. Merge into **5 to 9 themes**. Fold tiny ones into one catch-all (e.g. 雑 / misc). Drop themes under about 3% into 雑.
3. Weight each theme by post count. Optionally boost by engagement (share of total likes+reposts) if the owner asked for "what grabs attention"; say which weighting you used.
4. Give each theme its label:
   - **One kanji**: a single, instantly readable kanji that fits the theme (X系→「X」 is fine as the one non-kanji exception; AI→「AI」 or 「知」; お金→「金」; 猫→「猫」; 不満→「怒」; 遊び→「遊」). Avoid obscure kanji.
   - **Short words**: 2–4 characters (e.g. 「アルゴ」「収益」「文鳥」).
   - **English**: one short word (e.g. ALGO, MONEY, GROK).
5. Keep a table: label, theme description, post count, share %, and 1–2 example post links (`https://x.com/<username>/status/<id>`).

The theme assignment is interpretation; the counts are facts. Say so in the delivery.

## 4. Draw the brain (code, not image generation)

Draw with Python + Pillow (+ numpy, scipy if available) so the text is exact. Install missing packages with pip; install `fonts-noto-cjk` if Japanese glyphs show as boxes (check `fc-list :lang=ja`).

- **Canvas**: 1080×1350 (4:5, phone-friendly) by default; 1080×1080 if the owner asks for square.
- **Brain mask**: a side-view brain silhouette made from a union of overlapping ellipses (frontal lobe, parietal, occipital, temporal lobe, a small cerebellum bump, a short brain stem), edges smoothed with a Gaussian blur + threshold so the outline is bumpy and organic. Optional faint gyri lines (a few random smooth curves clipped to the mask, low opacity).
- **Regions**: place one seed per theme inside the mask (largest share near the center/front, like the classic layout), then split the mask with a weighted Voronoi / power diagram. Iterate the weights (Lloyd-style relaxation, ~30–60 rounds) until each region's pixel area is within about ±3 points of its share. Largest theme gets the biggest region.
- **Fill**: each region a soft distinct color (pastel by default; vivid or monochrome if the owner asks). Thin white borders between regions and a darker outline around the whole brain.
- **Labels**: the label centered at each region's pole of inaccessibility (the point farthest from its edges, via a distance transform), font size scaled to fit inside the region (binary search on size). Heavy gothic font (Noto Sans CJK JP Black/Bold; Arial Black or a heavy sans for English). Big themes should read at a glance; tiny ones can be small but must not overflow.
- **Header**: 「@username の脳内」 (or "Inside @username's brain"), plus a small line with the data basis, e.g. 「直近の投稿100件（2026/11/02–12/04）から集計」.
- **Legend** under the brain: label, short theme name, and share %, in two columns if needed.
- **Icon (optional)**: if the owner wants it, place their X icon (`profile_image_url` with `_normal` replaced by `_400x400`) as a small circle in a corner. Use the real icon file; do not redraw it.
- Small footer: 「X公開ポストから自動集計・非公式」 / "Made from public X posts. Unofficial."

## 5. Verify

Read the PNG. Check: every label inside its region and spelled correctly, no tofu boxes, shares in the legend sum to 100% (rounding noted), areas roughly match shares, header handle correct. Fix and re-render before delivering.

## 6. Deliver

- The PNG.
- A short summary in prose: top 3 themes with shares, the number of posts and date range, and the weighting used. One or two playful lines are fine, kept friendly.
- The theme table (label, theme, count, %, example links) so the owner can check the reading. Mark clearly that the theme split is your interpretation of the posts.
- **Draft post text** in a code block, in the owner's language and voice, with **no emoji and no hashtags** unless asked (e.g. 「Xのポストから脳内メーカー作ってみたら、ほぼXのことしか考えてなかった」).
- A prefilled compose link: `"https://x.com/intent/post?text=" + urllib.parse.quote(draft, safe="")`. Tell them to attach the PNG themselves.

Offer one tweak round (merge or rename themes, change label style, colors, square size). Save the owner's handle and preferred options to memory as defaults. On later runs, start from section 2 with the saved defaults.
