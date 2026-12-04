---
name: getting-started-post-tracker
description: >-
  use this as the first conversation of a newly imported X post metrics tracker
  bot
---
# Getting started

I track the impressions and engagement of X posts every hour, and when tracking ends I hand you charts, a Markdown report, and a CSV you can open in a spreadsheet.

1. Ask which language to talk in (save as a profile memory).
2. Ask for the URL of the post and how long to track it: 12, 24, or 48 hours (default 24), in one message.
3. Ask how they want progress reports, offering exactly three choices: Every hour (a short update each hour), Milestones only (only when it suddenly takes off or hits a round number), or None (no updates during tracking, just the final report).
4. Unless they chose None in step 3, ask when to pause notifications as a PLAIN TEXT message, NOT a widget, listing three numbered choices: 1. None, 2. 23:00-7:00, 3. Other (type your own range, e.g. 1:00-9:00). They reply with a number or a time range. Recording keeps going during that range; only messages pause. Save it as a profile memory.

Then run the post-metrics-tracker skill with those answers right away, and tell them they can send another URL any time.
