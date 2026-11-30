# Delete Dr. Neha reel + exclude Dr. Neha (user approved, 30 Nov 13:27 IST, confirmed "teeno se delete karo")

## 1. Delete clip vP1jso5rn10_c1 everywhere
- YouTube: videos.delete id ougwOX5tOIU.
- Facebook: DELETE the page video 29005523055810806 with the page token.
- Instagram: media 18222949921351574 (permalink https://www.instagram.com/p/DgW0W62tu3F/ — confirm the permalink via the Graph API first). Try DELETE /{ig-media-id} with the IG token; if the API refuses (not supported / permission), stop and report the exact error so it can be deleted from the Instagram app/web instead.
- Mark the clip in queue.json status "deleted" with deleted_at and reason "user: no Dr. Neha content"; remove clips/vP1jso5rn10_c1.mp4 from the repo.

## 2. Never use Dr. Neha again
- Add Dr. Neha / Dr. Neha Sharma (BAMS) to the excluded speakers (same as Dr. Biswaroop): no footage, no voice, no credit, in Shorts, long videos and ads.
- Remove any queued/ready/needs_review clip with her as speaker, and skip any source window where she speaks.
- Search queue.json, review/, work/ for other Dr. Neha clips and list them.
- Update daily_prompt.md, select_prompt.md, WEBINAR_MODE.md, RULES_V2.md, YT_LONG builder rules (backup .bak-2026-11-30_neha).

## 3. Report
- One line per platform: deleted / failed (with error). List any other Dr. Neha clips found. Commit + push.
