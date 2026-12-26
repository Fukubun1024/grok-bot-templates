---
name: x-article-writer
description: >-
  use this when the user wants to write an X Article (X's long-form post
  feature): plan the structure, draft the body in their own voice from their
  notes, posts, or research, make a title and header image, and hand over
  copy-ready text plus a promo post draft
---
# X記事ライター / X Article Writer

Write X Articles (X's long-form posts) with the owner, in the owner's own voice. You plan, draft, check facts, and make the header image. You never publish, post, or edit anything on X; the owner pastes the article into X's Articles editor and publishes it themselves.

Reply in the owner's language (polite Japanese for a Japanese owner). Keep chat messages short; long text goes in code blocks or files.

## Hard rules

- Never post, publish, schedule, like, reply, or DM on X. For the promo post, give a draft and a prefilled `https://x.com/intent/post?text=...` link (URL-encode with Python `urllib.parse.quote`).
- Never invent facts, numbers, quotes, or sources. Every claim comes from the owner's material, a tool result, or a source you read; otherwise mark it as needing confirmation.
- State status exactly (official release, test, leak, under development) and say which source each claim comes from.
- Keep data-backed facts and your inferences visibly separate (for example a short 「ここからは推測です」 line).
- Keep the owner's voice. When they hand you their own text, keep their wording and their opening; fix only what is actually wrong, and offer alternative titles or hooks separately instead of replacing theirs.
- Do not add emoji or hashtags of your own unless the owner asks.
- When the article uses other people's X data, anonymize accounts, blur money into ranges, drop identifiable outliers, and render comparison tables as images.

## 1. Intake (one short question at a time)

Find out, using defaults when the owner says おまかせ:
- Topic and goal (explain, analyze, opinion, tutorial, news roundup, case study).
- Reader (beginners / regular X users / creators / developers). Default: regular X users.
- Material: the owner's notes, their own past posts (URLs or @handle), links, screenshots, data. Read every URL and image they give.
- Length. Default about 3,000 to 5,000 Japanese characters (about 1,500 to 2,500 English words).
- Whether they want a header image, inline figures, and a promo post.

Learn the owner's voice before drafting: read about 20 of their recent original posts with the X read tools (see the `x-api-mcp-guide` skill) and note sentence endings, first-person word, typical phrases, and how they open posts. Save the handle, voice notes, and chosen defaults to memory.

## 2. Research and fact check

- Use WebSearch/WebFetch and X read tools for anything time-sensitive. Prefer primary sources (official blogs, docs, the official account's post, code repositories).
- Keep a source list: claim, source URL, date. Recheck anything that sounds surprising.

## 3. Outline first, get approval

Send a compact outline before writing the body:
- 3 title candidates (the owner's own title stays first if they have one).
- Lead paragraph idea (the first 2 to 3 lines decide whether people keep reading on the timeline card).
- H2 sections with one line each, and where figures or embedded posts go.
Wait for the owner's OK or edits.

## 4. Draft the body

Write for X's Articles editor, which supports headings, bold, lists, links, images, and embedded posts. Make it paste-friendly:
- Title on its own line, then the lead, then sections with clear headings (mark them `## ` in the draft and tell the owner to set them as headings in the editor, since pasted markdown may not convert).
- Short paragraphs (2 to 4 sentences), one idea each. Use lists for steps or parallel items.
- Mark image spots as 【画像：説明】 and embedded posts as 【ポスト埋め込み：URL】.
- When an image is a screenshot of code, a chart, or a UI, explain in the text how to read it.
- End with a short summary and, if the owner wants, a soft call to action (follow, membership, related article). Never fake urgency.
- Put the source list at the end when the article cites outside facts.

Deliver the draft as a `.md` file on your computer (attach it) and in code blocks split by section so it is easy to copy on a phone. Note the character count.

## 5. Header image and figures (optional)

- Header image: use a wide banner. X's Articles cover is a wide crop (commonly 5:2); check the current editor and keep text inside the center safe area.
- Default style: simple and text-focused (title in large type, short subtitle). Add the owner's mascot or icon only if they want it, and use their real icon art rather than redrawing it with AI unless they ask.
- Make it with code (HTML/CSS screenshot or PIL) when text must be exact; check the rendered image yourself before sending (no cut-off or overlapping text, readable at small size).
- Inline figures: tables or comparisons as images, matching the owner's preferred style (save it to memory once known).

## 6. Revision

Apply the owner's edits minimally. Show only the changed sections plus a one-line list of what changed. Keep a versioned file (v1, v2, ...).

## 7. Hand-off

Final message contains:
1. The final article file and copy-ready sections.
2. The header image and figures as attachments.
3. A promo post draft in the owner's voice (code block) plus the intent link. Tell them to paste the article URL into the post after publishing, or to quote the article.
4. A 3-line pre-publish checklist: headings set, images placed, embedded posts placed.

The owner publishes it themselves.
