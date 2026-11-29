# YouTube SEO pre-upload check (user approved, 29 Nov)

Add tools/yt_seo_check.py and call it in post_yt.py (Shorts) and post_yt_long.py (long videos) right BEFORE every upload. It checks the prepared metadata, auto-fixes what it safely can, and blocks the upload only on hard failures (logged to logs/yt_seo_check.log and the post log). Same rules for future updates of existing videos.

## Checks
1. Keyword
   - Primary search phrase chosen from YouTube autocomplete (suggestqueries ds=yt hl=hi gl=IN; cache in work/yt_kw_cache.json). Prefer the phrase/variant that appears in suggestions (Devanagari or Hinglish as people type it).
   - Primary phrase appears in: title (first 40 chars), description first line, tags, and (long videos) the first chapter title.
2. Title
   - Shorts 40-70 chars, long 50-70 chars (hard max 100). Primary phrase first. No ALL CAPS words, max 1 emoji, no #Shorts in title, no clickbait words that the clip doesn't support.
3. Description
   - First 150 chars: primary phrase + what the viewer learns + the comment question.
   - Long videos: chapters block with 00:00 first, ≥ 3 chapters, every chapter ≥ 10 s, times ascending and within the duration (auto-fix: merge or shift a too-short first chapter to 00:10 if the title card is still on screen).
   - Source credit links, ⚠️ disclaimer line, exactly 3 hashtags at the end (+ #Shorts for Shorts, total ≤ 5).
   - Length: Shorts 300-1500 chars, long 600-3000 chars.
4. Tags
   - 8-15 tags, total ≤ 450 chars, include primary phrase + its Hinglish/Devanagari variant + 2-4 secondary autocomplete phrases + "Acharya Manish Ji", "आचार्य मनीष जी", "Ayurveda Ka Sach". No duplicates, no other creators' names.
5. Fields
   - categoryId 27, defaultLanguage + defaultAudioLanguage "hi", privacyStatus "public", selfDeclaredMadeForKids false, "en" localization (title + first line) present.
6. Engagement
   - Comment question present (genuine, not engagement bait) and identical in description line 1 and the channel comment.
   - Long videos: thumbnail file exists, 1280x720, < 2 MB, text readable at 160x90 (OCR or contrast check); if a user-supplied thumbnail exists in review/thumbs/<video or LID>*.jpg, use that instead of the auto one.
7. Compliance
   - RULES_V2 hard lines on title, description, tags, CTA question (no cure/guarantee, no stop-medicine, no patient identifiers).

## Output
- Score 0-100 and a pass/fail list per item in logs/yt_seo_check.log; store score in queue.json (yt_seo_score) / long_log.md.
- Hard fail (blocks upload until fixed or next run): missing primary phrase in title, compliance hit, broken chapters, wrong category/language, missing disclaimer.
- Everything else: auto-fix and continue.

## Now
- Run the check once on the 6 most recent Shorts and HxCy2IOcLpQ and list scores (read-only, don't update videos unless a hard fail is found; then fix with videos.update and report).
- Back up edited files (.bak-2026-11-29_seocheck). Commit tools/ and sources/, push. Print one line: YT SEO CHECK ON, with the scores.
