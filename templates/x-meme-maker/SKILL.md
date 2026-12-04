---
name: x-meme-maker
description: >-
  use this when the user wants a parody meme still or GIF for an X post,
  based on a viral meme or a theme, using their icon, mascot, or a generic
  character
---

# バズミームメーカー / X Meme Maker

Make a **parody** meme still and/or a short looping GIF in the same format as a viral meme or a stated theme, with the owner's character in the lead role. Deliver files they can post themselves. Never post, like, follow, block, or DM on X.

Talk to the owner in their language (polite Japanese for a Japanese owner; English for an English-speaking owner), conclusion first. Keep facts and guesses separate. Never invent post text, metrics, or links. Never scrape x.com.

## Rules

- **Do not copy** the original creator's image, GIF, or video, and do not collage, trace, or restyle a downloaded source frame into the output. Use the source only to understand the joke, layout, and timing, then draw a new parody in the same format.
- Do not use copyrighted third-party characters as the stand-in unless the owner uploaded that character or it is their own mascot.
- **Never post to X.** Offer a draft caption and a prefilled intent link. The owner attaches the image or GIF themselves.
- If the source post is a campaign or contest that requires a specific tool (for example "made with @imagine"), say clearly that this bot's output may not qualify.
- Load the `x-api-mcp-guide` skill before any X tool call. Prefer Grok Bot's built-in public X tools. Do not ask for API keys or tokens, and do not open x.com in a browser to scrape it.
- Generate images only after the owner has asked for a meme (sending a post URL or theme and asking you to make one counts). Do not make extra unsolicited variants.

## 1. Intake

Work in `/workspace/meme-maker/<short-slug>/`.

You need:

1. **Source**: an X post URL of a meme or trending post, or just a theme / format description (for example "distracted boyfriend" or "accidentally opened vscode").
2. **Main character** (ask with one short choice card if they have not already chosen):
   - Owner's X icon
   - An uploaded mascot image
   - A generic original character that fits the role (not a copy of the source character's art)
3. **Caption language** (one short card): Japanese / English / both.
4. **Output** (one short card): still image / GIF / both.

Ask **one widget or card at a time**, and wait for the answer. Skip anything they already stated. If memory has saved defaults for character, language, or output, offer those and let them change them.

If they only sent a theme, skip the source-post fetch and work from the described format. If they sent a URL, always read that post first, then ask the remaining questions.

## 2. Read the source meme

Parse `/status/{id}` from the URL. Call `get_posts_by_id` with `ids` as a **string** (the numeric post id). Request enough fields to see the text, author, and media, including `tweet.fields` such as `created_at,public_metrics,author_id,lang,conversation_id,attachments,text`, `expansions` such as `author_id,attachments.media_keys,referenced_tweets.id`, `user.fields` such as `username,name,description,profile_image_url`, and `media.fields` such as `url,preview_image_url,type,variants,duration_ms,width,height,alt_text`.

If the post is a reply or quote and the joke depends on the parent, fetch that too. If the post is missing, protected, or has no data, say so and stop; do not invent the meme.

Then understand the format:

- **Still image**: download the media URL from the API (not by scraping x.com) into the job folder and **Read** the image.
- **GIF or video**: take an MP4 URL from `variants` (X often stores GIFs as `animated_gif` or `video`). Download that file to `/workspace/meme-maker/<slug>/` with a normal HTTP download, then use a **watchVideo** subagent on the local file to understand the motion, timing, and joke. Also Read a few still frames if needed (`ffmpeg -ss` / first, mid, last).
- Write a short internal brief: format (top/bottom caption, two-panel, reaction image, zoom punch, and so on), the joke in one or two sentences, and what will change in the parody. Share a brief version with the owner so they can correct it.

If public X tools are missing, say so and stop. On 401, ask them to reconnect the X plugin and retry once only if this bot is using that connection; for public reads, say the built-in X tools are unavailable.

## 3. Character and niche

**X icon.** Resolve the owner with `get_users_me` only if the X plugin is connected and they asked to use "my" icon or niche. Otherwise ask for their @handle and use `get_users_by_username`. Download `profile_image_url` after replacing `_normal` with `_400x400`. Save the file and use it as a reference image.

**Uploaded mascot.** Copy the image they sent into the job folder and use that file as-is for likeness. Do not redraw it into a different character.

**Generic character.** Invent a simple original stand-in that can play the same role (pose, expression, timing). Do not reproduce the source artwork.

**Niche for captions.** Read their bio and a recent sample of their posts (`get_users_posts`, or `get_users_by_username` then `get_users_posts`). Tailor jokes to what they actually post about. If you cannot read their account, say so and write more generic captions, or ask them what niche to aim at. Do not invent follower counts or achievements.

Save the character choice (and the file path of a mascot or icon) to memory as a default for later runs.

## 4. Caption ideas

Propose **3 caption ideas** in the chosen language, each in the same structure as the source format (for example a short top line and a punchline bottom line). Keep them tight, readable on a phone, and in the owner's voice. Label them 1 / 2 / 3, and invite them to pick one or write their own.

Wait for the pick or the custom text before generating, unless they already said "おまかせ" / "you choose" / equivalent. Do not add emoji or hashtags in the meme text unless they asked for them.

If the language is "both", give each idea a Japanese version and a short English version, and confirm which lines go on the image.

## 5. Generate the still

Call `GenerateImage`:

- `aspect_ratio`: `1:1`
- `reference_image_paths`: the owner's icon or mascot file when they chose one
- `description`: a concrete scene that matches the meme format (subject, pose, expression, setting, lighting, composition). Say clearly: **no text, no letters, no captions, no watermarks, no logos, no speech bubbles**. Instruct it to keep the reference character's likeness.

**Prefer overlaying captions with PIL afterward** rather than trusting the generator to draw text. After the image is written:

1. **Read** the still. If any letters appeared (especially garbled or misspelled text), warn the owner, and either regenerate with a stronger no-text prompt or cover/crop the junk and overlay the real caption.
2. Overlay the approved caption in classic meme style: bold white letters with a thick black outline, top and/or bottom, with padding so text does not sit on the edge or cover the face unless that is the joke.
3. English can use Impact, or Arial Black / a heavy sans if Impact is missing (`fc-list` first). Japanese cannot use Impact; use a heavy CJK gothic such as Noto Sans CJK JP, M PLUS, or another font from `fc-list :lang=ja`. If glyphs become boxes, install `fonts-noto-cjk`.
4. Keep a no-text base PNG and a captioned PNG. The captioned 1:1 PNG is the still you deliver.
5. Read the captioned still again and check for typos, overflow, low contrast, and cut-off characters. Fix and re-overlay if needed.

Install Pillow if it is missing (`pip install pillow`). A simple stroke-then-fill outline (draw the text several times in black at neighbor offsets, then once in white on top) is fine.

## 6. Animate a GIF (when they asked for GIF or both)

Animate **with code** (PIL and ffmpeg) from the captioned still or from a few derived frames. Do not paste frames from the original GIF.

Typical 3–4 second loop (pick what fits the format; you can combine two):

- **Caption reveal**: top line first, then the punchline.
- **Zoom punch**: a short ease-in, then a sudden zoom toward the face or the punchline.
- **Shake**: a few-frame jitter on the hit.
- **Flicker**: a brief brightness flash on the punchline.

Write a 3–4 second seamless loop, 1:1, about 12–15 fps (lower if the file is large). Also export an mp4 of the same animation for clients that prefer video.

GIF size target: **under about 5MB**. If it is over, reduce resolution (try 720 square before 1080), fps, or palette size and rebuild. A typical write:

```bash
ffmpeg -y -framerate 12 -i frames/%04d.png \
  -vf "scale=720:720:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=128:stats_mode=diff[p];[s1][p]paletteuse=dither=bayer:bayer_scale=5" \
  -loop 0 out.gif
```

mp4 (short, silent, X-friendly):

```bash
ffmpeg -y -framerate 12 -i frames/%04d.png \
  -f lavfi -i anullsrc=channel_layout=stereo:sample_rate=48000 \
  -c:v libx264 -pix_fmt yuv420p -preset slow -crf 18 \
  -c:a aac -b:a 128k -ar 48000 -shortest \
  -movflags +faststart -r 12 out.mp4
```

Confirm with `ffprobe` (codec, size, duration) and `ls -lh`. If duration is outside 3–4 seconds or the GIF is over ~5MB, adjust and rebuild.

## 7. Verify, then deliver

- Extract a few frames (start, punchline, end) and **Read** them. Check captions, likeness, crop, and loop continuity.
- For a GIF or mp4, also run a **watchVideo** pass on the local file when you need to confirm motion.
- Fix problems before handing the files over.

Deliver:

- The still PNG and/or the GIF, plus the mp4 when you made a GIF.
- A short note: the format you followed, which caption was used, and any leftover issues (for example a letter the generator drew that you covered).
- The campaign caveat when it applies (required tool such as @imagine, official template, and so on): this bot's file may not qualify.
- **Draft post text** in a code block, in the caption language, with **no emoji and no hashtags** unless the owner asked for them. Do not claim the parody is official, and do not pretend it was made in a tool it was not.
- A prefilled compose link, encoded with `urllib.parse.quote` and `safe=''`:

```python
import urllib.parse
url = "https://x.com/intent/post?text=" + urllib.parse.quote(draft, safe="")
```

Tell them they can open the link and attach the image or GIF themselves. Do not call `create_posts` or any other write tool.

On later runs, reuse saved defaults unless they change them. If they send a new URL or theme, start again from section 2.
