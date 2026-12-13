#!/opt/aks/venv/bin/python
"""YT_LONG.md (user approved 25 Nov 2026): build one 6-12 min landscape YouTube video from a plan.

  long_build.py build <dir>                  render <dir>/plan.json -> <dir>/<LID>_final.mp4 + report.json
  long_build.py approve <dir> --notes "..."  after the semantic compliance review of the final Chirp transcript
  long_build.py meta <dir>                   validate <dir>/meta.json, write description.txt; status -> ready
  long_build.py reject <dir> "reason"        move <dir> to work/long_review/, log the reason (never posted)
  long_build.py thumb <dir> [a|b]            (re)make thumb_a/thumb_b from plan "thumb" and auto-pick, or force a or b
  long_build.py thumbcands <dir> <segment>   contact sheet of the sharpest single-face frames of a segment (pick thumb t)

<dir> = /opt/aks/work/long/<LID>. plan.json:
{"id": "L2026-11-27", "post_date": "2026-11-27", "format": "compilation" | "single", "topic": "...",
 "title_card": "intro card text", "hook": "1-line text hook", "outro_points": ["...", ...],
 "cta": "आप इनमें से कौन सा नियम पहले से मानते हैं?",   # CTA_THUMB.md 3: one genuine topic question (<= 50 chars)
 "thumb": {"segment": 0, "t": 12.3, "text": "3-5 big Hindi words",     # t = seconds in that segment's file
           "b": {"segment": 2, "t": 40.1, "text": "optional other words"}},  # optional variant B frame (default: same frame, mirrored)
 "segments": [{"video_id": "<11-char YT id>", "file": "<file in /opt/aks/source>", "offset": <file second 0 in the
               original video>, "transcript": "<json in /opt/aks/work, default <file stem>.json>",
               "start": s, "end": e, "cuts": [[a, b], ...], "broll": [[a, b]] (optional, verified b-roll only, file seconds; skipped by the face QC), "chapter": "नियम 1: ...", "lower_third": "आचार्य मनीष जी"}]}
Video: intro card 5 s, hook card 3 s, [chapter card 3 s + segment] x N, outro 10 s, end card 9 s (CTA question big +
"सब्सक्राइब करें · पूरी प्लेलिस्ट देखें", right/bottom kept free for YouTube end-screen elements). A 5 s lower-third
"⬇ कमेंट में बताइए: <cta>" slides in bottom-left at 30-40 % of the runtime (CTA_THUMB.md 3).
Thumbnail (CTA_THUMB.md 1): thumb_a / thumb_b 1280x720 JPG (face ~40 % of height on one side, 3-5 big words on the
other, yellow/white with thick black outline, one accent bar, small logo), checked at 160x90; the stronger -> thumb.jpg. 1920x1080 30 fps, fit + blur,
H.264 crf 20, loudnorm -16 LUFS on the joined audio. Burned Hindi captions in the reel style (render.py).
Checks (report.json): segment count/lengths, total 6-12 min, framing QC per segment (qc.check, landscape), Shorts
reuse <= 30 % (clips that went out in the last 30 days), Chirp 3 transcript of the final video screened
(hard: BANNED claims, phone numbers; flags: disease/medicine/hospital/price/BRC words -> must be judged in approve)."""
import hashlib, json, os, re, shutil, subprocess, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

A = Path("/opt/aks"); SRC = A / "source"; WORK = A / "work"; REVIEW = WORK / "long_review"
LOG_MD = A / "assets/sources/long_log.md"; PLAN_MD = A / "assets/sources/long_plan.md"
sys.path.insert(0, str(A / "app")); sys.path.insert(0, str(Path(__file__).resolve().parent))
import post_ig as P  # BANNED, DISCLAIMER, caption_problems
import yt_seo as S   # SEO_BANNED, PLAYLISTS, suggest

INTRO, HOOK, CHAP, OUTRO = 5.0, 3.0, 3.0, 10.0
END, CTA_LEN = 9.0, 5.0      # CTA_THUMB.md 3: end card (last 8-10 s), mid-video CTA lower-third
ARROW = "{\\fnNoto Sans Symbols2\\fs56}⬇{\\fn" + "Noto Sans Devanagari" + "\\fs44}"   # no emoji font: libass would draw tofu for 👇
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30",
       "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
FONT = "Noto Sans Devanagari"
HARD = [(b, "banned claim") for b in P.BANNED] + [(r"(?<!\d)\d{10}(?!\d)|\+91|(?<!\d)\d{5}[ -]\d{5}(?!\d)", "phone number")]
FLAG = S.SEO_BANNED + [r"हॉस्पिटल|अस्पताल|hospital", r"बिस्वरूप|biswaroop|\bBRC\b|डीआईपी|\bDIP\b", r"नेहा|\bneha\b", r"मरीज|patient",
                       r"दवा|दवाई|medicine|गोली", r"बीमारी|रोग", r"रुपये|रुपए|₹|पैकेज|package|फीस|\bfees?\b", r"कैंप|camp"]


def ts(t):
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def hms(t):
    t = int(t); return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60:02d}:{t % 60:02d}"


def srt_ts(t):
    ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def dur(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)]))


def run(cmd):
    subprocess.run(cmd, check=True)


HDR = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{FONT},62,&H00FFFFFF,&H0000D7FF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,5,2,2,120,120,70,1
Style: Lower,{FONT},44,&H00FFFFFF,&H00FFFFFF,&H00000000,&HB4202020,1,0,0,0,100,100,0,0,3,10,0,1,70,70,190,1
Style: Title,{FONT},92,&H0000D7FF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,4,0,5,140,140,0,1
Style: Sub,{FONT},54,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,3,0,5,160,160,0,1
Style: Small,{FONT},40,&H00C8C8C8,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,2,0,2,80,80,60,1
Style: Point,{FONT},56,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,3,0,7,260,160,0,1
Style: Thumb,{FONT},120,&H0000E6FF,&H00FFFFFF,&H00000000,&HA0000000,1,0,0,0,100,100,0,0,1,9,4,2,50,50,50,1
Style: CtaLow,{FONT},44,&H00FFFFFF,&H00FFFFFF,&H20141414,&H20141414,1,0,0,0,100,100,0,0,3,14,0,1,70,70,190,1
Style: EndLbl,{FONT},50,&H0000D7FF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,3,0,7,110,860,130,1
Style: EndQ,{FONT},84,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,4,0,7,110,860,130,1
Style: EndSub,{FONT},50,&H0000D7FF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,3,0,7,110,860,130,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def esc(t):
    return str(t).replace("\n", "\\N").replace("{", "(").replace("}", ")")


def card(path, d, events):
    """Silent card: dark background + text events [(style, text, start, end, pos or None[, raw])]; raw=True keeps
    ASS override tags in the text (caller escapes the plain parts)."""
    ass = path.with_suffix(".ass")
    ev = [f"Dialogue: 0,{ts(e[2])},{ts(e[3])},{e[0]},,0,0,0,,{('{\\pos(%d,%d)}' % e[4]) if e[4] else ''}"
          f"{e[1] if len(e) > 5 and e[5] else esc(e[1])}" for e in events]
    ass.write_text(HDR + "\n".join(ev) + "\n", encoding="utf-8")
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c=0x15110c:s=1920x1080:r=30:d={d}",
         "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", str(d),
         "-vf", f"ass={ass}:fontsdir=/usr/share/fonts:shaping=complex", *ENC, str(path)])


def keep_ranges(seg):
    rs, (s, e) = [], (float(seg["start"]), float(seg["end"]))
    cur = s
    for a, b in sorted(seg.get("cuts", [])):
        if b <= cur or a >= e:
            continue
        if a > cur:
            rs.append((cur, a))
        cur = max(cur, b)
    if cur < e:
        rs.append((cur, e))
    return [(a, b) for a, b in rs if b - a > 0.05]


def seg_words(seg, ranges):
    src = SRC / seg["file"]
    tr = json.loads((WORK / seg.get("transcript", src.stem + ".json")).read_text())
    seen, out = set(), []
    for x in tr["segments"]:
        for w in x["words"]:
            if (w["s"], w["e"]) in seen:
                continue
            seen.add((w["s"], w["e"]))
            for k, (a, b) in enumerate(ranges):
                if w["s"] >= a - 0.05 and w["e"] <= b + 0.05:
                    out.append((k, w)); break
    out.sort(key=lambda kw: kw[1]["s"])
    return out


def render_segment(i, seg, d, cta=None):
    ranges = keep_ranges(seg)
    base = [sum(b - a for a, b in ranges[:k]) for k in range(len(ranges))]
    tmap = lambda k, t: base[k] + max(0.0, t - ranges[k][0])
    total = sum(b - a for a, b in ranges)
    chunks, cur = [], []
    for k, w in seg_words(seg, ranges):
        if cur and cur[-1][0] != k:
            chunks.append(cur); cur = []
        cur.append((k, w))
        if len(cur) >= 4 or w["w"].strip().endswith(("।", "?", "!", ",")):
            chunks.append(cur); cur = []
    if cur:
        chunks.append(cur)
    cues = []
    for j, c in enumerate(chunks):
        a = tmap(c[0][0], c[0][1]["s"]); b = min(total, tmap(c[-1][0], c[-1][1]["e"]) + 0.15)
        if j + 1 < len(chunks):
            b = min(b, tmap(chunks[j + 1][0][0], chunks[j + 1][0][1]["s"]) - 0.02)
        txt = "".join(w["w"] for _, w in c).strip()
        if txt and b > a:
            cues.append((a, b, txt))
    ev = [f"Dialogue: 0,{ts(0.3)},{ts(min(4.5, total))},Lower,,0,0,0,,{esc(seg.get('lower_third') or 'आचार्य मनीष जी')}"]
    ev += [f"Dialogue: 0,{ts(a)},{ts(b)},Cap,,0,0,0,,{esc(t)}" for a, b, t in cues]
    if cta:  # CTA_THUMB.md 3: 5 s lower-third, slides in from the left, bottom-left (above the captions, off the face)
        ca, q = cta
        ev.append(f"Dialogue: 1,{ts(ca)},{ts(ca + CTA_LEN)},CtaLow,,0,0,0,,{{\\an1\\move(-1300,890,70,890,0,450)\\fad(0,300)}}"
                  f"{{\\c&H00D7FF&}}{ARROW} कमेंट में बताइए:{{\\c&HFFFFFF&}}\\N{esc(q)}")
    ass = d / f"seg{i:02d}.ass"; ass.write_text(HDR + "\n".join(ev) + "\n", encoding="utf-8")
    n = len(ranges)
    fc = "".join(f"[0:v]trim=start={a}:end={b},setpts=PTS-STARTPTS[v{k}];[0:a]atrim=start={a}:end={b},asetpts=PTS-STARTPTS[a{k}];"
                 for k, (a, b) in enumerate(ranges))
    fc += "".join(f"[v{k}][a{k}]" for k in range(n)) + f"concat=n={n}:v=1:a=1[vc][ac];"
    fc += ("[vc]fps=30,split=2[b1][b2];[b1]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,"
           "boxblur=24:4,eq=brightness=-0.08[bg];[b2]scale=1920:1080:force_original_aspect_ratio=decrease[fg];"
           f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1,ass={ass}:fontsdir=/usr/share/fonts:shaping=complex[v];"
           "[ac]aresample=48000[a]")
    out = d / f"seg{i:02d}.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(SRC / seg["file"]), "-filter_complex", fc,
         "-map", "[v]", "-map", "[a]", *ENC, str(out)])
    return out, total, cues, ranges


def reuse_ratio(plan):
    """Seconds of this video that overlap Shorts posted in the last 30 days / content seconds.
    Clips cut from a window file without a known offset count in full against any segment of the same video."""
    q = json.load(open(A / "assets/queue.json"))
    cutoff = datetime.now(timezone.utc) - timedelta(days=30)
    segs = [(s["video_id"], [(float(s["offset"]) + a, float(s["offset"]) + b) for a, b in keep_ranges(s)]) for s in plan["segments"]]
    content = sum(b - a for _, rs in segs for a, b in rs)
    used, hits = 0.0, []
    for c in q:
        times = [c.get(k) for k in ("posted_ig_at", "posted_fb_at", "posted_yt_at") if c.get(k)]
        if not times or max(datetime.fromisoformat(t) for t in times) < cutoff:
            continue
        m = re.match(r"([A-Za-z0-9_-]{11})(_w\d+)?\.", c.get("source", ""))
        if not m:
            continue
        off = 0.0 if not m.group(2) else c.get("live_offset")
        cs, ce = float(c["start"]), float(c["end"])
        for vid, rs in segs:
            if vid != m.group(1):
                continue
            ov = (ce - cs) if off is None else sum(max(0.0, min(b, off + ce) - max(a, off + cs)) for a, b in rs)
            if ov > 0:
                used += ov; hits.append(f"{c['id']} {ov:.0f}s"); break
    return (used / content if content else 0.0), hits


def screen(text):
    hard = sorted({f"{why}: {m.group(0)}" for p, why in HARD for m in re.finditer(p, text, re.I)})
    flags = []
    for p in FLAG:
        for m in re.finditer(p, text, re.I):
            flags.append(text[max(0, m.start() - 60):m.end() + 60].replace("\n", " "))
    return hard, flags


def build(d):
    plan = json.loads((d / "plan.json").read_text()); lid = plan["id"]
    rep = {"id": lid, "built_at": datetime.now(timezone.utc).isoformat(), "problems": [], "status": "building"}
    segs, fmt = plan["segments"], plan["format"]
    lens = [sum(b - a for a, b in keep_ranges(s)) for s in segs]
    if fmt == "compilation":
        if not 5 <= len(segs) <= 10:
            rep["problems"].append(f"compilation needs 5-10 segments, has {len(segs)}")
        rep["problems"] += [f"segment {i} length {l:.0f}s not 40-120" for i, l in enumerate(lens) if not 40 <= l <= 120]
        if len({s["video_id"] for s in segs}) < 2:
            rep["problems"].append("compilation segments must come from different sources")
    elif fmt == "single":
        if len(segs) != 1 or not 360 <= lens[0] <= 720:
            rep["problems"].append(f"single format needs one 6-12 min segment, has {len(segs)} / {lens}")
    else:
        rep["problems"].append(f"unknown format {fmt}")
    q = cta_question(plan)
    rep["problems"] += [f"plan cta: {x}" for x in cta_check(q)]
    slot = cta_slot(plan) if q else None
    if q and not slot:
        rep["problems"].append("no 5 s slot for the mid-video CTA inside 30-40 % of the runtime (>= 6 s into a segment)")
    rep["cta"] = {"question": q, "segment": slot[0] if slot else None, "at": round(slot[2], 1) if slot else None}
    ratio, hits = reuse_ratio(plan)
    rep["shorts_reuse"] = {"ratio": round(ratio, 3), "clips": hits}
    if ratio > 0.30:
        rep["problems"].append(f"Shorts reuse {ratio:.0%} > 30%")
    parts, chapters, srt, qc_res = [], [], [], []
    card(d / "c_intro.mp4", INTRO, [("Title", plan["title_card"], 0, INTRO, None),
                                    ("Small", "आयुर्वेद का सच · @ayurvedakasach", 0, INTRO, None)])
    card(d / "c_hook.mp4", HOOK, [("Sub", plan["hook"], 0, HOOK, None)])
    parts += [d / "c_intro.mp4", d / "c_hook.mp4"]
    t = INTRO + HOOK
    sys.path.insert(0, str(A / "app")); import qc
    qc.W, qc.H = 960, 540  # landscape sampling for the face QC
    for i, s in enumerate(segs):
        cp = d / f"c_chap{i:02d}.mp4"
        card(cp, CHAP, [("Title", s["chapter"], 0, CHAP, None)])
        chapters.append((0.0 if i == 0 else t, s["chapter"]))
        parts.append(cp); t += dur(cp)
        out, total, cues, ranges = render_segment(i, s, d, (slot[1], q) if slot and slot[0] == i else None)
        srt += [(t + a, t + b, tx) for a, b, tx in cues]
        br, acc = [], 0.0   # verified b-roll (segment-file seconds, like spec["broll"] in daily_prompt FRAMING RULES) -> rendered seconds
        for ra, rb in ranges:
            for a, b in s.get("broll", []):
                lo, hi = max(float(a), ra), min(float(b), rb)
                if hi > lo:
                    br.append((acc + lo - ra, acc + hi - ra))
            acc += rb - ra
        r = qc.check(out, {"start": 0, "broll": br}, f"{lid}_s{i:02d}")
        qc_res.append({"segment": i, "pass": r["pass"], "reason": r["reason"], "sheet": r["sheet"]})
        if not r["pass"]:
            rep["problems"].append(f"segment {i} QC: {r['reason']}")
        parts.append(out); t += dur(out)
    pts = plan["outro_points"][:7]
    ev = [("Title", "सारांश", 0, OUTRO, (960, 110))]
    ev.append(("Point", "\n".join(f"• {p}" for p in pts), 0.3, OUTRO, (260, 210)))
    ev.append(("Small", "पूरी बात सुनें: Acharya Manish Ji official channel", 0, OUTRO, None))
    card(d / "c_outro.mp4", OUTRO, ev)
    chapters.append((t, "सारांश")); parts.append(d / "c_outro.mp4")
    if q:  # CTA_THUMB.md 3: end card, question big top-left; right half and bottom free for end-screen elements
        card(d / "c_end.mp4", END, [("EndLbl", f"{ARROW.replace('fs44', 'fs50')} कमेंट में बताइए\\N{{\\rEndQ}}{esc(q)}\\N\\N"
                                    "{\\rEndSub}सब्सक्राइब करें · पूरी प्लेलिस्ट देखें", 0.2, END, None, True)])
        parts.append(d / "c_end.mp4")
    (d / "concat.txt").write_text("".join(f"file '{p}'\n" for p in parts))
    joined = d / "joined.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(d / "concat.txt"), "-c", "copy", str(joined)])
    final = d / f"{lid}_final.mp4"
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(joined), "-c:v", "copy", "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(final)])
    joined.unlink()
    D = dur(final); rep["duration"] = round(D, 1)
    if not 360 <= D <= 720:
        rep["problems"].append(f"final duration {D:.0f}s not 6-12 min")
    ch = [{"t": round(a, 2), "label": hms(a), "title": tt} for a, tt in chapters]
    for k, c in enumerate(ch):
        nxt = ch[k + 1]["t"] if k + 1 < len(ch) else D
        if nxt - c["t"] < 10:
            rep["problems"].append(f"chapter '{c['title']}' shorter than 10 s")
    if len(ch) < 3 or ch[0]["t"] != 0:
        rep["problems"].append("need >= 3 chapters starting at 00:00")
    rep["chapters"] = ch
    (d / "final.srt").write_text("\n".join(f"{k + 1}\n{srt_ts(a)} --> {srt_ts(max(b, a + 0.3))}\n{tx}\n"
                                          for k, (a, b, tx) in enumerate(srt)), encoding="utf-8")
    # thumbnail (CTA_THUMB.md 1): thumb_a / thumb_b, checked, stronger one -> thumb.jpg (problems block meta, not the video)
    try:
        rep["thumbnail"] = make_thumbs(d, plan)
    except Exception as ex:
        rep["thumbnail"] = {"chosen": None, "problems": [f"thumbnail error: {ex}"]}
    # Chirp 3 transcript of the final joined video, screened
    subprocess.run([sys.executable, str(A / "app/transcribe_auto.py"), str(final)], check=False)
    tj = WORK / f"{final.stem}.json"
    if not tj.exists():
        rep["problems"].append("final transcript missing")
        text, engine = "", None
    else:
        j = json.loads(tj.read_text()); engine = j.get("engine")
        text = " ".join(s.get("text", "") for s in j.get("segments", []))
    rep["final_transcript"] = {"file": str(tj), "engine": engine, "chars": len(text)}
    if engine and "chirp" not in str(engine).lower():
        rep["problems"].append(f"final transcript engine is {engine}, spec needs Chirp 3")
    hard, flags = screen(text)
    rep["problems"] += [f"transcript {h}" for h in hard]
    rep["flags_to_judge"] = flags
    rep["qc"] = qc_res
    rep["auto_pass"] = not rep["problems"]
    rep["status"] = "built" if rep["auto_pass"] else "failed"
    (d / "report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    print(json.dumps({k: rep[k] for k in ("id", "status", "duration", "problems", "shorts_reuse")}, ensure_ascii=False))
    print(f"{len(flags)} flagged passages to judge (report.json flags_to_judge); final transcript: {tj}")


# ---------------- CTA_THUMB.md (user approved 29 Nov 2026) ----------------
def cta_question(plan, meta=None):
    """The video's one comment question (plan "cta"; older plans: the meta.json comment), without the 👇."""
    return ((plan.get("cta") or (meta or {}).get("comment") or "").replace("👇", "").replace("⬇", "")).strip()


def cta_check(q):
    """Genuine topic question, <= 50 chars, no bait, no medical claim, no disease words (long videos: SEO bans too)."""
    return P.cta_problems(q, max_len=50) + [f"banned word: {b}" for b in S.SEO_BANNED if q and re.search(b, q, re.I)]


def cta_slot(plan):
    """(segment index, second inside that segment's render, second in the final video) for the 5 s mid-video CTA:
    inside 30-40 % of the runtime, >= 6 s after the segment starts (after the lower-third credit) and >= 1 s before
    it ends, as close to 35 % as possible. None if nothing fits."""
    lens = [sum(b - a for a, b in keep_ranges(s)) for s in plan["segments"]]
    T = INTRO + HOOK + sum(CHAP + n for n in lens) + OUTRO + END
    lo, hi, mid = 0.30 * T, 0.40 * T - CTA_LEN, 0.35 * T
    t, best = INTRO + HOOK, None
    for i, n in enumerate(lens):
        t += CHAP
        a, b = max(lo, t + 6.0), min(hi, t + n - CTA_LEN - 1.0)
        if a <= b:
            want = min(max(mid, a), b)
            if best is None or abs(want - mid) < abs(best[2] - mid):
                best = (i, round(want - t, 2), want)
        t += n
    return best


TW, TH = 1280, 720
LOGO = A / "assets/docs/logo.png"


def _faces(img):
    """YuNet faces on a BGR image (detected at <= 1280 px wide), boxes in image pixels."""
    import cv2, faces
    h, w = img.shape[:2]; k = min(1.0, 1280 / w)
    sm = cv2.resize(img, (int(w * k) // 2 * 2, int(h * k) // 2 * 2)) if k < 1 else img
    det = faces.detector(sm.shape[1], sm.shape[0])
    return [{"x": f["x"] / k, "y": f["y"] / k, "w": f["w"] / k, "h": f["h"] / k, "score": f["score"]} for f in faces.detect(det, sm)]


def _lines(text):
    """3-5 words -> 1 or 2 lines, balanced by length."""
    w = text.split()
    if len(" ".join(w)) <= 9:
        return [" ".join(w)]
    return min(([" ".join(w[:k]), " ".join(w[k:])] for k in range(1, len(w))), key=lambda ls: max(len(x) for x in ls))


def _text_layer(ass_path, out_png):
    run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color=c=0x808080:s={TW}x{TH}:d=1", "-frames:v", "1",
         "-vf", f"ass={ass_path}:fontsdir=/usr/share/fonts:shaping=complex", str(out_png)])


def _bbox(png):
    import cv2, numpy as np
    m = np.abs(cv2.imread(str(png)).astype(int) - 128).max(axis=2) > 24
    ys, xs = np.nonzero(m)
    return (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())) if len(xs) else None


def thumb_variant(d, key, src, t, text, side):
    """One 1280x720 variant: close crop with the face (~40 % of the height) on `side`, 1-2 lines of big text on the
    other side (yellow / white, thick black outline), one accent bar under the text, small logo in the text-side corner.
    Returns the checks; the jpg is d/thumb_<key>.jpg."""
    import cv2, numpy as np
    r = {"key": key, "src": src.name, "t": t, "text": text, "side": side, "problems": []}
    raw = d / f"tmp_thumb_{key}.png"
    run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(t), "-i", str(src), "-frames:v", "1", str(raw)])
    img = cv2.imread(str(raw)); H, W = img.shape[:2]
    fs = [f for f in _faces(img) if f["h"] >= 0.08 * H]
    if not fs:
        r["problems"].append("no face in the frame"); return r
    fc = max(fs, key=lambda f: f["h"])
    k = 0.40 * TH / fc["h"]                             # face box = 40 % of the thumbnail height
    k = max(k, TW / W, TH / H)                          # crop must stay inside the source frame
    cw, ch = TW / k, TH / k
    fx, fy = fc["x"] + fc["w"] / 2, fc["y"] + fc["h"] / 2
    x0 = min(max(fx - (0.26 if side == "left" else 0.74) * cw, 0), W - cw)
    y0 = min(max(fy - 0.45 * ch, 0), H - ch)
    crop = img[int(y0):int(y0 + ch), int(x0):int(x0 + cw)]
    crop = cv2.resize(crop, (TW, TH), interpolation=cv2.INTER_CUBIC if k > 1 else cv2.INTER_AREA)
    F = {"x": (fc["x"] - x0) * k, "y": (fc["y"] - y0) * k, "w": fc["w"] * k, "h": fc["h"] * k}
    if any(f is not fc and f["x"] + f["w"] > x0 + 0.1 * f["w"] and f["x"] < x0 + cw - 0.1 * f["w"]
           and f["y"] + f["h"] > y0 and f["y"] < y0 + ch for f in fs):
        r["problems"].append("another face inside the crop")
    fcx = F["x"] + F["w"] / 2
    if (side == "left" and fcx > 0.42 * TW) or (side == "right" and fcx < 0.58 * TW):
        r["problems"].append(f"face could not be placed on the {side} (source frame too tight)")
    # contrast: a little punch overall, then darken the text side with a gradient
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[..., 1] = np.clip(hsv[..., 1] * 1.12, 0, 255); hsv[..., 2] = np.clip(hsv[..., 2] * 1.06 + 4, 0, 255)
    crop = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
    ramp = np.clip((np.arange(TW) - 0.42 * TW) / (0.25 * TW), 0, 1)
    ramp = ramp if side == "left" else ramp[::-1]
    crop *= (1 - 0.55 * ramp)[None, :, None]
    base = d / f"tmp_thumb_{key}_base.png"; cv2.imwrite(str(base), crop.astype(np.uint8))
    # text: size so the longest line fills ~560 px, then measured and shrunk if needed
    lines, cx = _lines(text), (0.75 if side == "left" else 0.25) * TW
    area = 0.46 * TW
    size = 165
    tass, tpng = d / f"tmp_thumb_{key}.ass", d / f"tmp_thumb_{key}_text.png"
    for _ in range(3):
        body = "\\N".join(("{\\c&H00E6FF&}" if i == 0 else "{\\c&HFFFFFF&}") + esc(x) for i, x in enumerate(lines))
        tass.write_text(HDR.replace("PlayResX: 1920", f"PlayResX: {TW}").replace("PlayResY: 1080", f"PlayResY: {TH}")
                        + f"Dialogue: 0,{ts(0)},{ts(5)},Thumb,,0,0,0,,{{\\an5\\pos({cx:.0f},{0.44 * TH:.0f})\\fs{size}\\bord10\\shad4\\q2}}{body}\n",
                        encoding="utf-8")
        _text_layer(tass, tpng); bb = _bbox(tpng)
        if bb and bb[2] - bb[0] <= area and bb[3] - bb[1] <= 0.62 * TH:
            break
        size = int(size * min(area / max(1, bb[2] - bb[0]), 0.62 * TH / max(1, bb[3] - bb[1])) * 0.97) if bb else size
    r["font_px"] = size
    r["text_px_at_160"] = round(size * 90 / TH, 1)
    if not bb:
        r["problems"].append("text did not render"); return r
    if size < 96:
        r["problems"].append(f"text too small ({size} px; < 12 px at 160x90): use fewer/shorter words")
    if bb[0] < 16 or bb[2] > TW - 16 or bb[1] < 16 or bb[3] > TH - 16:
        r["problems"].append("text touches the frame edge")
    if bb[0] < F["x"] + F["w"] and bb[2] > F["x"] and bb[1] < F["y"] + F["h"] and bb[3] > F["y"]:
        r["problems"].append("text overlaps the face")
    # accent: one yellow bar under the text; logo in the top corner of the text side
    bw = int(0.5 * (bb[2] - bb[0])); bx = int(cx - bw / 2); by = min(TH - 40, bb[3] + 22)
    lx = TW - 24 - 92 if side == "left" else 24
    out = d / f"thumb_{key}.jpg"
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(base), "-i", str(LOGO), "-filter_complex",
         f"[1:v]scale=92:92[l];[0:v][l]overlay={lx}:22,drawbox=x={bx}:y={by}:w={bw}:h=12:color=0xFFD400@1:t=fill,"
         f"ass={tass}:fontsdir=/usr/share/fonts:shaping=complex,format=yuvj420p", "-frames:v", "1", "-q:v", "2", str(out)])
    # checks: face size, sharpness, face still found at 160x90, file size
    th = cv2.imread(str(out))
    r["face_ratio"] = round(F["h"] / TH, 2)
    fx0, fy0 = int(max(0, F["x"])), int(max(0, F["y"]))
    face = cv2.cvtColor(th[fy0:int(F["y"] + F["h"]), fx0:int(F["x"] + F["w"])], cv2.COLOR_BGR2GRAY)
    r["sharpness"] = round(float(cv2.Laplacian(face, cv2.CV_64F).var()), 1) if face.size else 0.0
    small = cv2.resize(cv2.resize(th, (160, 90), interpolation=cv2.INTER_AREA), (640, 360), interpolation=cv2.INTER_LINEAR)
    r["face_at_160"] = bool(_faces(small))
    r["kb"] = out.stat().st_size // 1024
    if r["face_ratio"] < 0.28:
        r["problems"].append(f"face only {r['face_ratio']:.0%} of the height (source too small for a close crop)")
    if r["sharpness"] < 25:
        r["problems"].append(f"face not sharp (Laplacian var {r['sharpness']})")
    if not r["face_at_160"]:
        r["problems"].append("face not recognisable at 160x90")
    if r["kb"] >= 2000:
        r["problems"].append("jpg >= 2 MB")
    r["score"] = round((0 if r["problems"] else 100) + 30 * max(0.0, 1 - abs(r["face_ratio"] - 0.40) / 0.40)
                       + min(30.0, r["sharpness"] / 10) + 20 * min(1.0, r["text_px_at_160"] / 16), 1)
    return r


def make_thumbs(d, plan, force=None):
    """Variant a = plan thumb frame, face left; b = plan thumb "b" frame (or the same frame) with the face right.
    Auto-pick: no problems first, then score. force="a"/"b" picks that variant (must have no problems)."""
    th, segs = plan["thumb"], plan["segments"]
    res = {"variants": {}, "chosen": None, "problems": []}
    words = th["text"].split()
    if not 3 <= len(words) <= 5:
        res["problems"].append(f"thumbnail text needs 3-5 words, has {len(words)}")
    vb = th.get("b") or {}
    specs = {"a": (th["segment"], th["t"], th["text"], "left"),
             "b": (vb.get("segment", th["segment"]), vb.get("t", th["t"]), vb.get("text", th["text"]), "right")}
    for key, (si, t, text, side) in specs.items():
        tb = [b for b in S.SEO_BANNED + P.BANNED + [r"ठीक", r"गायब", r"खत्म", r"चमत्कार", r"miracle"] if re.search(b, text, re.I)]
        if tb:
            res["problems"].append(f"thumbnail {key} text banned words {tb}")
        if not 3 <= len(text.split()) <= 5:
            res["problems"].append(f"thumbnail {key} text needs 3-5 words")
        res["variants"][key] = thumb_variant(d, key, SRC / segs[si]["file"], t, text, side)
    for f in d.glob("tmp_thumb_*"):
        f.unlink()
    ok = [v for v in res["variants"].values() if not v["problems"] and (d / f"thumb_{v['key']}.jpg").exists()]
    if res["problems"]:
        ok = []
    if force:
        ok = [v for v in ok if v["key"] == force]
    if ok:
        best = max(ok, key=lambda v: v["score"])
        shutil.copy(d / f"thumb_{best['key']}.jpg", d / "thumb.jpg")
        res["chosen"] = best["key"]; res["chosen_by"] = "manual" if force else "checks (score)"
    else:
        (d / "thumb.jpg").unlink(missing_ok=True)
        res["problems"].append("no thumbnail variant passed the checks: fix plan thumb (t / text / b) and run long_build.py thumb DIR")
    # review sheet: both variants full size + as seen at 160x90
    ims = [d / f"thumb_{k}.jpg" for k in ("a", "b") if (d / f"thumb_{k}.jpg").exists()]
    if ims:
        sheet = A / "assets/review" / f"{plan['id']}_thumbs.jpg"
        fc = "".join(f"[{i}:v]split[f{i}][s{i}];[f{i}]scale=640:360[F{i}];[s{i}]scale=160:90,scale=640:360:flags=neighbor[S{i}];"
                     for i in range(len(ims)))
        fc += "".join(f"[F{i}]" for i in range(len(ims))) + f"hstack=inputs={len(ims)}[top];" if len(ims) > 1 else "[F0]null[top];"
        fc += "".join(f"[S{i}]" for i in range(len(ims))) + f"hstack=inputs={len(ims)}[bot];" if len(ims) > 1 else "[S0]null[bot];"
        fc += "[top][bot]vstack"
        run(["ffmpeg", "-y", "-loglevel", "error", *sum((["-i", str(x)] for x in ims), []), "-filter_complex", fc,
             "-frames:v", "1", "-q:v", "3", str(sheet)])
        res["sheet"] = str(sheet)
    return res


def thumbcands(d, si):
    """Contact sheet of the 12 sharpest frames of segment si with exactly one big face (time labels = thumb "t")."""
    import cv2
    plan = json.loads((d / "plan.json").read_text()); seg = plan["segments"][si]; src = SRC / seg["file"]
    cands = []
    for a, b in keep_ranges(seg):
        t = a + 0.5
        while t < b - 0.5:
            tmp = d / "tmp_cand.png"
            run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(src), "-frames:v", "1", str(tmp)])
            img = cv2.imread(str(tmp)); fs = [f for f in _faces(img) if f["h"] >= 0.12 * img.shape[0]]
            if len(fs) == 1:
                f = fs[0]; g = cv2.cvtColor(img[int(f["y"]):int(f["y"] + f["h"]), int(f["x"]):int(f["x"] + f["w"])], cv2.COLOR_BGR2GRAY)
                cands.append((float(cv2.Laplacian(g, cv2.CV_64F).var()), round(t, 1)))
            t += 1.0
    (d / "tmp_cand.png").unlink(missing_ok=True)
    pick = []
    for sc, t in sorted(cands, reverse=True):
        if all(abs(t - p) >= 3 for _, p in pick):
            pick.append((sc, t))
        if len(pick) == 12:
            break
    if not pick:
        sys.exit("no single-face frames found in this segment")
    sheet = A / "assets/review" / f"{plan['id']}_s{si:02d}_thumbcands.jpg"
    ins = sum((["-ss", str(t), "-i", str(src)] for _, t in pick), [])
    fc = "".join(f"[{i}:v]scale=480:270,drawtext=text='t={t}':x=8:y=8:fontsize=28:fontcolor=yellow:box=1:boxcolor=black@0.6[c{i}];"
                 for i, (_, t) in enumerate(pick))
    n = len(pick); cols = 4
    fc += "".join(f"[c{i}]" for i in range(n)) + f"xstack=inputs={n}:layout=" + "|".join(
        f"{(i % cols) * 480}_{(i // cols) * 270}" for i in range(n)) + ":fill=black" if n > 1 else "[c0]null"
    run(["ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex", fc, "-frames:v", "1", "-q:v", "3", str(sheet)])
    print(sheet); print("sharpest t:", [t for _, t in pick])


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def approve(d, notes):
    rep = json.loads((d / "report.json").read_text())
    if not rep.get("auto_pass"):
        sys.exit(f"cannot approve: automatic checks failed {rep['problems']}")
    if rep.get("flags_to_judge") and len(notes) < 20:
        sys.exit("cannot approve: give notes judging every flagged passage")
    rep.update(semantic_check="pass", semantic_notes=notes, sha256=sha(d / f"{rep['id']}_final.mp4"),
               approved_at=datetime.now(timezone.utc).isoformat(), status="approved")
    (d / "report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1)); print("approved", rep["id"])


def summary_line(meta):
    sm = meta["summary"]
    return (sm if isinstance(sm, str) else " ".join(x.strip() for x in sm)).strip()


def description(plan, rep, meta):
    """CTA_THUMB.md 2: first 150 chars = search phrase + what the viewer gets + the comment question; then chapters,
    key points, sources, (research), disclaimer, 3 hashtags."""
    vids = []
    for s in plan["segments"]:
        if s["video_id"] not in vids:
            vids.append(s["video_id"])
    parts = [summary_line(meta), f"👇 कमेंट में बताइए: {cta_question(plan, meta)}", "", "अध्याय:", *[f"{c['label']} {c['title']}" for c in rep["chapters"]],
             "", "मुख्य बातें:", *[f"• {p.strip()}" for p in meta["points"]], "",
             "🎥 Acharya Manish Ji (official channel). पूरी बात सुनें, मूल वीडियो:",
             *[f"• https://www.youtube.com/watch?v={v}" for v in vids]]
    refs = [f"• {r['cite']}: {r['note_hi']}" for r in meta.get("research", []) if r.get("cite") and r.get("note_hi")]
    if refs:
        parts += ["", "📚 संदर्भ:", *refs]
    parts += ["", P.DISCLAIMER, "", " ".join(meta["hashtags"])]
    return "\n".join(parts)


def meta(d):
    plan = json.loads((d / "plan.json").read_text()); rep = json.loads((d / "report.json").read_text())
    m = json.loads((d / "meta.json").read_text())
    p = []
    if rep.get("status") != "approved" or rep.get("sha256") != sha(d / f"{rep['id']}_final.mp4"):
        p.append("video not approved (or changed after approval)")
    title = m["title"].strip()
    if not 50 <= len(title) <= 70:
        p.append(f"title length {len(title)} not 50-70")
    if not title.startswith(m["primary"].strip()):
        p.append("title must start with the primary search phrase")
    sug = S.suggest(m["primary"].strip())
    if sug is None:
        p.append("autocomplete unreachable: primary phrase not validated (retry)")
    elif not any(x.strip().lower() == m["primary"].strip().lower() or x.lower().startswith(m["primary"].strip().lower()) for x in sug):
        p.append(f"primary phrase not in YouTube autocomplete: {sug[:5]}")
    summ = summary_line(m)
    if not summ.startswith(m["primary"].strip()):
        p.append("summary must start with the primary search phrase")
    if not isinstance(m["summary"], str) and len(m["summary"]) != 1:
        p.append("summary must be ONE line (search phrase + what the viewer gets)")
    q = cta_question(plan, m)
    p += [f"cta: {x}" for x in cta_check(q)]
    if q and q not in m.get("comment", ""):
        p.append("comment must be the plan's cta question (same text, '👇' optional)")
    if not 10 <= len(m["tags"]) <= 15:
        p.append(f"need 10-15 tags (Hindi + Hinglish variants), have {len(m['tags'])}")
    th = rep.get("thumbnail") or {}
    if not th.get("chosen") or not (d / "thumb.jpg").exists():
        p.append(f"no checked thumbnail: {th.get('problems')} (fix plan thumb, run long_build.py thumb DIR)")
    if len(m["hashtags"]) != 3 or not all(h.startswith("#") for h in m["hashtags"]):
        p.append("need exactly 3 hashtags")
    if m.get("playlist") not in S.PLAYLISTS:
        p.append(f"unknown playlist {m.get('playlist')}")
    if "http" in m.get("comment", "") or not m.get("comment", "").strip().endswith("?"):
        p.append("comment must be a question without links")
    if sum(len(t) + (2 if " " in t else 0) + 1 for t in m["tags"]) > 480:
        p.append("tags too long")
    desc = description(plan, rep, m)
    if q and q not in desc[:150]:
        p.append(f"the question must end within the first 150 chars of the description (now ends at "
                 f"{desc.find(q) + len(q)}): shorten the summary line")
    if len(desc) > 4900:
        p.append(f"description too long {len(desc)}")
    blob = "\n".join([title, desc, " ".join(m["tags"]), m.get("comment", "")])
    p += [f"caption_problems: {x}" for x in P.caption_problems(blob)]
    p += [f"banned: {b}" for b in S.SEO_BANNED if re.search(b, blob, re.I)]
    if p:
        sys.exit("meta problems:\n" + "\n".join(p))
    (d / "description.txt").write_text(desc, encoding="utf-8")
    rep["status"] = "ready"; rep["ready_at"] = datetime.now(timezone.utc).isoformat()
    (d / "report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    print("ready", rep["id"], "|", title)


def log_md(text):
    if not LOG_MD.exists():
        LOG_MD.write_text("# YouTube long videos log (YT_LONG.md)\n\n", encoding="utf-8")
    with open(LOG_MD, "a", encoding="utf-8") as f:
        f.write(text.rstrip() + "\n\n")


def reject(d, reason):
    plan = json.loads((d / "plan.json").read_text()) if (d / "plan.json").exists() else {"id": d.name}
    REVIEW.mkdir(parents=True, exist_ok=True)
    dst = REVIEW / d.name
    if dst.exists():
        shutil.rmtree(dst)
    shutil.move(str(d), str(dst))
    log_md(f"## {plan['id']} NOT POSTED ({datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC)\n- topic: {plan.get('topic')}\n"
           f"- format: {plan.get('format')}\n- reason: {reason}\n- moved to: {dst}")
    print("rejected", plan["id"], reason)


if __name__ == "__main__":
    cmd, d = sys.argv[1], Path(sys.argv[2])
    if cmd == "build":
        build(d)
    elif cmd == "approve":
        approve(d, sys.argv[sys.argv.index("--notes") + 1] if "--notes" in sys.argv else "")
    elif cmd == "meta":
        meta(d)
    elif cmd == "reject":
        reject(d, sys.argv[3])
    elif cmd == "thumb":
        rp = json.loads((d / "report.json").read_text()) if (d / "report.json").exists() else {}
        rp["thumbnail"] = make_thumbs(d, json.loads((d / "plan.json").read_text()), sys.argv[3] if len(sys.argv) > 3 else None)
        (d / "report.json").write_text(json.dumps(rp, ensure_ascii=False, indent=1))
        print(json.dumps(rp["thumbnail"], ensure_ascii=False, indent=1))
    elif cmd == "thumbcands":
        thumbcands(d, int(sys.argv[3]))
    else:
        sys.exit(__doc__)
