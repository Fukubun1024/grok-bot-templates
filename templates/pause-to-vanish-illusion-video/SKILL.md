---
name: pause-to-vanish-illusion-video
description: >-
  use this when the user wants a "pause-to-vanish" motion-defined form
  perception optical illusion video (MP4) where moving subjects pop out during
  playback and disappear completely into a dense static pattern when paused
---
# Pause-to-Vanish Optical Illusion Video Maker (一時停止で消える錯視動画メーカー)

Create a seamless, high-craft **motion-defined form perception** optical illusion video (MP4): while playing, the moving subject(s) pop out unmistakably; the instant the viewer pauses the video, every moving subject vanishes completely into the static background texture.

Never publish or post the video to X or any external platform. Always generate, verify, and deliver the MP4 file to the owner.

## 1. Confirm inputs (keep it light)
Gather or default the following from the owner's request:
- **Moving subject(s):** What moves inside the illusion (e.g., a flock of Java sparrows, a flying eagle, hopping cats, swimming whales/fish, dancing silhouettes, a mascot silhouette from an uploaded image, or bold moving shapes/icons). Default if unspecified: a small flock of plump birds.
- **Count & motion:** Single hero subject or multiple subjects (e.g., 10–14 small creatures hopping, fluttering, swimming, or gliding across the frame).
- **Background pattern style:** Any dense, colorful or monochrome **non-periodic** scatter texture—for example:
  - Traditional Japanese wagara scatter (和柄の小紋・散らし模様: sakura/ume blossoms, petals, tiny fans, diamonds, waves, gold leaf flecks on deep indigo `#0D1526`)
  - Rainbow sprinkles / confetti on dark navy or black
  - Sakura petals / autumn leaves scatter
  - Starry night / celestial micro-icons
  - Retro geometric dots / Terrazzo / botanical micro-motifs
- **Format:** Default `1080x1080` square (great for X), `30 fps`, `12 seconds` seamless loop, no audio. Support `16:9` (`1280x720` or `1920x1080`) or `9:16` (`1080x1920`) if requested.

If the owner already specified subject and pattern, proceed directly without unnecessary back-and-forth.

## 2. Core optical-illusion engineering rules (CRITICAL)
To ensure subjects **completely disappear on any paused frame** while **popping out clearly in motion**:

1. **Strictly non-periodic randomized scatter texture (NEVER a periodic grid):**
   - Never use an aligned/periodic tile grid (such as regular aligned Seigaiha, Asanoha, checkerboard, or evenly spaced polka dots). Shifting a periodic grid inside a moving silhouette creates immediate phase discontinuities that expose the outline even when paused.
   - Instead, generate a **dense, uniform, non-periodic scatter texture** with thousands of tiny, randomly placed, randomly rotated micro-motifs (~10–26 px at 1080×1080) using jittered scatter so there are no empty patches, no grid lines, and no large repeating landmarks.
   - Build an oversized seamlessly wrapping texture canvas (e.g., `2160x2160` toroidal wrap for `1080x1080` output) so every moving subject can sample an independent, boundary-free region of the exact same statistical texture.
2. **Unmistakable silhouettes & crisp motion:**
   - Give each subject a clean, instantly recognizable silhouette (e.g., distinct beak/tail/wings for birds, ears/tail for cats, fins/tail for fish).
   - If using multiple subjects, space them across rows/lanes with varied sizes and directions so they stay readable rather than clumping into one blob.
   - Move subjects smoothly at roughly **3–5 px per frame at 30 fps** (fast enough for the human visual system to lock onto coherent motion immediately, slow enough to read the shape clearly).
   - Align crossing distances and animation cycles (hops, wing flaps, swimming waves) to divide evenly into the total frame count (e.g., 360 frames for 12 s) for a clean seamless loop.
3. **Zero-seam hard binary mask compositing:**
   - Keep the background texture **100% static** on every frame.
   - Render each moving subject as a **hard binary mask** (no anti-aliased feathering, no outline, no stroke, no glow, no drop shadow, no brightness/color shift).
   - Inside each subject's mask, paste pixels from an independent offset slice of the same wrapping texture that **translates rigidly with the subject by whole pixels** `(int(x(t)), int(y(t)))`, so the texture moves as one cohesive surface with the silhouette.
   - Composite overlapping subjects in consistent z-order.
4. **High-bitrate X-friendly encoding:**
   - Encode with `ffmpeg` using `-c:v libx264 -pix_fmt yuv420p -crf 15 -preset medium -movflags +faststart` (high quality prevents H.264 macroblock/ringing artifacts from revealing ghost outlines when paused).

## 3. Mandatory verification before delivery
Never send an unverified video:
1. Extract a mid-video frame from the encoded MP4 (`still_frame_check.png`, e.g., frame 120) and export a matching white-on-dark silhouette preview (`silhouette_debug.png`).
2. Inspect **both** images with `Read`:
   - Confirm in `silhouette_debug.png` that the silhouettes are cute, well-spaced, and unmistakable.
   - Confirm in `still_frame_check.png` that the subjects are **invisible**—no visible outline, halo, density shift, or compression seam.
   - If outlines are visible on the paused frame, tighten motif size/uniformity, remove any periodicity or feathering, and re-render before delivering.
3. Run `videoReview` on the final MP4 to verify clean frames, pattern quality, and absence of glitches or artifacts.

## 4. Delivery & easy iteration
- Send the final MP4 as an attachment message before the accompanying text explanation.
- Briefly describe the subject, pattern, loop length, and invite quick tweaks (speed, count, size, color palette, aspect ratio, or another theme).
