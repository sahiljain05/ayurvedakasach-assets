# Pool V2: refill the empty queue (6 Dec 2026)

Problem: on 5 Dec the queue had 0 ready clips, so every IG/FB/YT slot logged "No ready clips". All source lists are marked done. The old pool filter (SOURCE_POOL.md §1) still drops every title that names a disease. That filter predates RULES_V2.md, which the user approved on 26 Nov and which allows diet and lifestyle advice for a named disease. RULES_V2.md wins.

## 1. Rebuild the pool
- List all regular uploads of @acharyamanishji with yt-dlp --flat-playlist (listing still works). Fields: id, title, duration, views, date.
- Keep videos that are 4–60 min long. **Include titles that name a disease** (sugar, BP, thyroid, joints, liver, kidney, PCOD, gas/acidity, weight, etc.). Clips from them must stay on diet, routine, home habits or the Ayurveda view.
- Still drop: testimonials/patient stories, hospital/centre/package/price/promo, product launches, mantra/havan, Dr. Biswaroop, and Dr. Neha / Dr. Neha Sharma.
- Skip any ID already in pool_videos.txt, new_videos.txt, live_videos.txt, webinar_log.md, long_log.md or queue.json.
- Rank by views. Write the top 200 to sources/pool_v2.txt (id | title | length | views | date | status=todo). Commit.

## 2. Process
- yt-dlp downloads are blocked, so fetch each source with the vidIQ import path from SOURCE_POOL.md. Skip a source if it is over 299 MB or if vidIQ returns a file below 480p, and mark it `skip-size` or `skip-res`.
- Use the same selection, QC, speaker crop, caption, CTA and SEO-check rules as now. Reels are 30–180 s. Up to 3 clips per video.
- Every window must pass the 3 hard lines in RULES_V2.md: no cure/guarantee claims; no advice to stop or avoid medicine, chemo, dialysis, biopsy or surgery; no identifiable patients without consent. No herb dosages for a disease. Captions and titles must not promise a cure.
- Source order for the nightly run and the 07:30 buffer run: live_videos.txt todo → pool_v2.txt todo → pool_videos.txt todo → new_videos.txt todo.

## 3. Now
- Start a run right away (setsid nohup, single-instance lock) on pool_v2.txt. Target: 12 ready clips. Push each clip as soon as it is ready, as run.sh v2 already does, so the 6 Dec slots can post the first ones.
- Don't touch the long-video crons.
- When the run ends, add a line to logs/buffer_alert.log and review/BUFFER_ALERT.md with the ready count.
- Commit and push. Print one line: POOL V2 READY with pool size, run PID and the current ready count.

## 4. Pool order (user decision, 6 Dec 2026 IST)
- pool_v2.txt and pool_videos.txt are no longer taken top-down. Alternate by IST day-of-year: even day = newest upload first (date column, newest first), odd day = most-viewed first. in_progress lines always first; ties by views, then file order.
- app/run.sh (used by the nightly run, the 07:30 buffer run and one-off runs) computes the mode at run start with tools/pool_order.py, logs `POOL ORDER: newest|views` in the run log and appends the ordered ID list to the prompt. Note: the date column comes from yt-dlp approximate dates, so "newest" ordering is approximate for older uploads.

## 5. Refill (14 Dec 2026, user request)
- The top 200 were all used (0 ready since 13 Dec). Re-listed the channel (2471 uploads; newest still GxzIZQZLaJQ, no new upload) and appended ALL remaining eligible uploads (321, same filter, 4–60 min) to pool_v2.txt as todo. Builder saved as tools/pool_v2_build.py. "| HiiMS" in a title is a channel tag, not a drop; "HiiMS therapy", camps, treatment-result / success / healing stories are dropped.
- Order is unchanged: tools/pool_order.py (IST day: even = newest, odd = views).
- One-off run: app/pool_v2b_run.sh (TARGET=12, run.sh lock, push per clip, buffer_alert line at the end).
- Git fix: tools/__pycache__/*.pyc were tracked; the long build rewrote them, so post scripts' `git pull --rebase` failed ("unstaged changes", 40 times in post.log). Untracked them, added .gitignore, set rebase.autoStash=true in this repo, and the app post scripts now pull with --autostash.

## 6. yt-dlp unblock, server side (14 Dec 2026, user OK 10:55 IST)
- deno installed for aksbot (/opt/aks/.deno/bin, official deno.land installer), on the crontab PATH and in ~/.profile; yt-dlp in /opt/aks/venv upgraded to the latest release.
- All yt-dlp calls in app/ and tools/ go through /opt/aks/app/ytdlp.sh, which adds deno and `--cookies /opt/aks/secrets/yt_cookies.txt` when that file exists (non-empty). /opt/aks/secrets is mode 700; the cookies file is in .gitignore and must never be committed.
- Cookies: Netscape cookies.txt from a throwaway Google account (not created by Claude). No yt-dlp download tests until the file exists.
