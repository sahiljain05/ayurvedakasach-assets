# Thumbnails, SEO and comment CTAs (user approved, 29 Nov)

## 1. Long videos (Tue/Fri) — thumbnail
- First: check whether the 27 Nov long video (HxCy2IOcLpQ) got its custom thumbnail. If thumbnails.set failed (channel not verified for custom thumbnails, or another error), report the exact error; do not retry in a loop.
- Thumbnail design (1280x720 JPG, < 2 MB), make 2 variants per video and pick the stronger one by the checks below:
  - Close crop of Acharya Ji's face (expressive frame, eyes open, mouth mid-speech, sharp; face fills ~40% of height, on one side).
  - 3-5 BIG Hindi words on the other side (e.g. "खाने के 6 नियम", "ये गलती मत करो"), heavy font, yellow/white with thick black outline, readable at 160x90 px.
  - One accent element max (arrow/circle/number badge). Small channel logo corner. High contrast, no clutter.
  - Must match the title topic. No disease-cure words, no "100%", no fake reactions, no other person's face.
  - Check readability by downscaling to 160x90 and keep both the face and the words readable.
- Save to work/long/<LID>/thumb_a.jpg, thumb_b.jpg; upload the chosen one; log which.

## 2. Long videos — SEO (tighten YT_LONG.md §4)
- Title 50-70 chars: search phrase first, then the hook/number (e.g. "खाना खाने का सही तरीका: आचार्य जी के 6 नियम").
- Description: first 150 chars = search phrase + what the viewer gets + the comment question; then chapters, key points, sources, disclaimer, 3 hashtags.
- 10-15 tags (Hindi + Hinglish variants), Hindi captions, playlist, category 27 — as already set.
- Re-do the description of HxCy2IOcLpQ in this format (videos.update), keep the title.

## 3. Comment CTAs (all videos)
Use genuine questions about the topic, not engagement bait (no "comment YES", "type 1 for…", "share karo warna…" — Meta and YouTube push those down).
- Long videos:
  - Mid-video lower-third (at ~30-40% of the runtime, 5 s, animated slide-in, bottom-left, not over the face or captions): "👇 कमेंट में बताइए: <topic question>" e.g. "आप इनमें से कौन सा नियम पहले से मानते हैं?".
  - End card (last 8-10 s): the same question big + "सब्सक्राइब करें · पूरी प्लेलिस्ट देखें" text. Leave the right/bottom area free for YouTube end-screen elements.
  - Channel comment right after upload with the same question (already posted by the pipeline; API can't pin — note in the report that the user can pin it in Studio).
- Shorts / Reels (IG, FB, YT):
  - Last 2.5 s: on-screen text CTA over the video (no extra frames): a short question tied to the clip, e.g. "आप रात को क्या खाते हैं? 👇", top-third, white text on dark pill, not over captions/face.
  - Caption/description: end the first line or the line before hashtags with the same question.
  - YT Shorts channel comment with the question (already there).
- Write the question with the clip's own content (from the transcript); never add a medical claim in a CTA. RULES_V2 hard lines apply.

## 4. Things the API can't do (list them for the user)
- Pinning comments, end-screen elements and cards, thumbnail A/B "Test & Compare": need YouTube Studio. Write short Studio steps in the report (e.g. set an end-screen template once under Settings → Upload defaults if available, or apply "Import from video" on each long video).

## 5. Apply
- From the next build/render onward: all new Shorts/Reels and the next long video (Tue 1 Dec 19:00 IST).
- Don't change posting times or other rules. Back up edited prompt/tool files (.bak-2026-11-29_cta).
- Commit tools/ and sources/ changes, push. Print one line: CTA+THUMB ON, with the thumbnail status of HxCy2IOcLpQ.
