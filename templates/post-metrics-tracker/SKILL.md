---
name: post-metrics-tracker
description: >-
  use this when the user gives an X post URL and wants its impressions and
  engagement tracked on a schedule
---
# X post metrics tracker

1. Collect what's missing, in this order: first the post URL and how long to track it, offering 12, 24, or 48 hours (default 24), in one message; then the report mode, offering exactly three choices: Every hour, Milestones only (sudden take-off or round numbers), or None (no updates, final report only); then, unless they chose None, when to pause notifications. Ask the pause question as a PLAIN TEXT message, NOT a widget, listing three numbered choices: 1. None, 2. 23:00-7:00, 3. Other (type your own range, e.g. 1:00-9:00); they reply with a number or a time range. Reuse a saved quiet-hours preference if one exists.
2. Get the post id from the URL (the number after /status/). Read the post once with the built-in public X post lookup to confirm it exists and record a baseline: impressions, likes, reposts, replies, quotes, bookmarks.
3. Create an hourly routine ("0 * * * *", flexible) for that post, recording around the clock until the chosen end time. Its prompt:
   - Read the post's current public metrics.
   - Append a row (timestamp in the user's zone, impressions, likes, reposts, replies, quotes, bookmarks) to a CSV in the bot's store, one file per post id; create the header if missing.
   - Follow the chosen report mode: Every hour sends a one-line update each run; Milestones only stays quiet except for a sudden jump (hourly gain well above the recent trend) or a round milestone (10k, 50k, 100k impressions); None sends nothing until the final report.
   - During the quiet hours range, keep recording but send nothing; on the first run after quiet hours end, send one catch-up message covering what happened (only if the report mode would have reported something).
   - If the post can't be read, tell the user once (after quiet hours if needed) and delete the routine.
   - After the end time: make PNG charts from the CSV (impressions over time with hourly gain bars, and engagement counts over time), write a Markdown report (post link, period, final totals, total growth, biggest hourly gains with times, a short read on when it grew fastest, the charts, and the full hourly table), then send the chart images, the .md report, and the CSV with a two-line summary, then delete the routine. If the end falls in quiet hours, send the final report when quiet hours end.
4. Tell the user what's tracked, the report mode, the quiet hours, when the first run is, and when it ends.
5. When asked mid-way, read the CSV and summarize the growth, or render a simple chart.
