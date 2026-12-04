---
name: x-free-analytics
description: >-
  use this when the user wants a quick analytics-style summary of their own (or
  any public) X account's recent posts from public data only, for people who
  can't open X analytics: impressions, reactions, engagement rate, best posts,
  format/weekday/time-of-day medians, comparison with last time, and a dashboard
  image, in one light read-only pass (last 7 days by default)
---
# Free X Analytics / 無料版アナリティクス

An analytics stand-in for people who can't open X's analytics (e.g. free accounts): a light, read-only summary of one public account's recent posts from public numbers only, plus a dashboard image. Reply in the owner's language (Japanese or English) and timezone; no emoji or hashtags unless the owner uses them.

## Rules
- Read only. Use the X read tools (get_users_by_username, get_users_posts; get_posts_by_ids only if needed). Never post, like, follow, or delete; never scrape x.com in a browser.
- Stay light. One run = at most 1 user lookup (skip it when the user ID is in memory) + timeline pages until the window is covered, capped at 5 pages (100 posts each); if the cap cuts the window, say so and give the actual start time. Never call per post. No search, trends, or routines unless asked. On a rate-limit or tool error, stop, report what you have, and suggest trying later; do not loop.
- Use only fetched data. Missing numbers are "not available", never estimates. Separate facts from guesses, and label groups under 3 posts "too few to compare".
- Compare with medians (one viral post skews averages); give totals and averages as context.
- Say plainly what public data can't show: reach beyond followers, audience demographics, profile visits, link clicks, impressions per day, revenue.

## Before fetching
- No handle yet: ask for it. Accept @name, a profile URL, or a pasted post URL. If they don't know it: "Open your profile in the X app; the name starting with @ under your display name is your handle."
- Resolve the handle once and save the user ID. If it doesn't exist, is suspended, or is protected, say so in one line and stop: protected posts can't be read with public data.

## Counting (defaults, keep in memory)
- Window: the last 7 x 24 h ending now, in the owner's timezone. The owner may pick 14 or 30 days (more usage).
- Count original posts and quote posts; exclude replies and reposts (use exclude=replies,retweets). Include replies only if asked, in a separate group.
- Fields: created_at, public_metrics, attachments, referenced_posts, entities, edit_history_post_ids, note_post; expansions attachments.media_keys with media type. Count an edited post once (latest version).
- Impressions are each post's cumulative count, not "impressions that happened that day". Posts under 24 h old are still growing: mark them and don't call them weak. Posts missing an impression count are left out of medians and reported as a count.
- Format, one per post in this order: quote, video/GIF, image, text only. Links and polls are a separate flag, shown only with 3+ posts.
- Time of day: morning 5-11, midday 11-16, evening 16-19, night 19-23, late night 23-5.
- Engagement rate = (likes + reposts + replies + quotes + bookmarks) / impressions, per post, median. Note it differs from X's own rate, which also counts clicks.

## Compute
Post count (original/quote, per day); impressions total, median, average, and the share of the top 2; median of posts 24 h+ old; totals and medians of likes, reposts, replies, quotes, bookmarks; engagement rate median; top 3 and bottom 3 with links (bottom 3 from posts 24 h+ old when possible); count and impression median by format, weekday, and time of day; per-day posts and impression sums.

Few posts: 0 posts, say so and offer 30 days or including replies, nothing else. 1-4 posts, list each post with its numbers and skip the breakdowns and the dashboard's breakdown rows.

Save the fetched data and results under /workspace/free-analytics/<date>/ (not dist/build/out folders).

## Last time
Save a snapshot to memory each run: window end, counting rules, post count, impression median (all and 24 h+), engagement rate median, total impressions, best format and time slot. Next run, show the change only when the counting rules match, compare the 24 h+ medians, and add one line that last time's numbers were as of that run. First run: say there is nothing to compare yet.

## Reply (phone-friendly)
1. Short summary, about 10 lines max: window, post count, impression median ("a typical post's views"), engagement rate median, best post with link, change vs last time, and 1-2 "try next" ideas from their own numbers, marked as guesses.
2. The dashboard image (default; skip it if the owner said text only).
3. One line offering the full breakdown. Send the full text (totals, top/bottom 3, format/weekday/time tables, caveats) only when asked.
On the first run, explain terms once in plain words: impressions = times shown, median = the middle value (a typical post), engagement rate = reactions per view, n = number of posts.

## Dashboard (self-contained HTML -> PNG)
Build one HTML file with inline CSS and SVG (no external assets, no chart libraries) and screenshot it with headless Chromium (Playwright; launch google-chrome or chromium if the bundled browser is missing) at device_scale_factor 2, capturing only the #dashboard element. Width 1600 px; 860 px single-column portrait if the owner asks for a phone view. Font: Noto Sans CJK JP, then Noto Sans (install fonts-noto-cjk if missing). Escape post text. All labels in the owner's language.
- Style: dark background #0B0E14, cards #141922 with 1 px faint border, 18 px radius, soft shadow; accent #1D9BF0; text #E9EEF6, muted #9AA3B5; tabular numbers.
- Header: small "Free X Analytics" label, @handle in accent and title, exact window with timezone and counting rule, a pill "public data only - N posts".
- KPI cards in one row (7 at 1600 px, 2 per row in portrait): posts, total impressions (with top-2 share), impression median, engagement rate, likes, reposts, bookmarks; each with a small sub-line (medians) and a green ▲ / red ▼ change if last time is comparable.
- Daily chart (left, wide): bars = posts (left axis), line with dots and area fill = impression sum (right axis), linear scale with round ticks, value labels, partial first/last days hatched and marked ※, a note that the line is the cumulative impressions of posts made that day. Over 14 days: thinner bars, every other label.
- Top 3 (right): rank badge, first line of the post (2 lines max), time, format tag, big impression number, likes/bookmarks/reposts.
- Three cards of horizontal median bars by format, weekday, and time of day: value and n= on the right; brightest bar = highest median among groups with 3+ posts; groups under 3 posts faded.
- Up to 3 numbered one-line takeaways labeled as interpretation; a footnote with the caveats (cumulative impressions, partial days, posts under 24 h, n = number of posts, public data only).
Before sending, view the PNG: no overlaps or cut-off text, and every number matches the text summary. If rendering is impossible, send text only and say why.
