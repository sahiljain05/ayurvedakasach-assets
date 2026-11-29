#!/usr/bin/env python3
"""YouTube SEO pre-upload check (sources/YT_SEO_CHECK.md, user approved 29 Nov 2026).

check(kind, m) runs right before every upload (post_yt.py Shorts, post_yt_long.py long videos) and before every
videos.update of an existing video. It auto-fixes what it safely can and returns (fixed_meta, report).
report["hard"] non-empty = block the upload/update (missing primary phrase in title, compliance hit, broken chapters,
wrong category/language, missing disclaimer). Everything else is auto-fixed or only lowers the score.

m (prepared metadata):
  title, description, tags, categoryId, defaultLanguage, defaultAudioLanguage, privacyStatus, selfDeclaredMadeForKids,
  localizations {"en": {title, description}}, primary, primary_alt (Hinglish/Devanagari variant), comment (channel
  comment question), duration (s, long), thumb (path, long), thumb_keys (ids to look for a user thumbnail, long),
  credit (credit line to insert if missing), card_end (s: end of the first content chapter's title card, long)

  yt_seo_check.py --videos ID[,ID..] [--long ID]   read-only check of live videos (1 unit per list call)"""
import glob, json, os, re, sys, unicodedata
from datetime import datetime, timezone
sys.path.insert(0, "/opt/aks/app"); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import post_ig as P
import yt_seo as S

A = "/opt/aks"
LOG = f"{A}/logs/yt_seo_check.log"
THUMBS = f"{A}/assets/review/thumbs"
BRAND = ["Acharya Manish Ji", "आचार्य मनीष जी", "Ayurveda Ka Sach"]
OTHER_CREATORS = [r"biswaroop", r"बिस्वरूप", r"rajiv dixit", r"राजीव दीक्षित", r"ramdev", r"रामदेव", r"sadhguru",
                  r"सद्गुरु", r"dr\.? ?bimal", r"bimal chhajer", r"dr\.? ?vivek joshi", r"dr\.? ?hansaji", r"hansaji",
                  r"satvic", r"सात्विक मूवमेंट", r"shatayupanthi", r"शतायु"]
CLICKBAIT = [r"shocking", r"\bviral\b", r"secret", r"\bmiracle", r"चमत्कार", r"जादू", r"jaadu", r"हैरान", r"\bOMG\b",
             r"you won'?t believe", r"सबसे बड़ा राज़?", r"राज़ खुल", r"डॉक्टर नहीं बताएंगे", r"doctors? (hate|won'?t)"]
PATIENT = [r"(?<!\d)(\+91[\s-]?)?[6-9]\d{9}(?!\d)", r"मरीज़? का नाम", r"patient name", r"पेशेंट का नाम"]
CHAP_RE = re.compile(r"^\s*((?:\d+:)?\d{1,2}:\d{2})\s+(.+?)\s*$")
EMOJI_RE = S.EMOJI_RE
# weights (sum 100 for long; Shorts skip the long-only items and are normalised)
W = {"autocomplete": 4, "kw_title": 10, "kw_desc": 5, "kw_tags": 4, "kw_chapter": 3, "title_len": 5, "title_first": 3,
     "title_style": 4, "desc_150": 5, "chapters": 8, "credit": 3, "disclaimer": 6, "hashtags": 4, "desc_len": 3,
     "tags": 8, "fields": 8, "en_loc": 3, "comment_q": 5, "thumbnail": 4, "compliance": 10}
HARD = {"kw_title", "compliance", "chapters", "fields", "disclaimer"}
LONG_ONLY = {"kw_chapter", "chapters", "thumbnail"}


def nfc(s):
    return unicodedata.normalize("NFC", s or "")


def _has(hay, needle):
    return bool(needle) and nfc(needle).lower() in nfc(hay).lower()


def _sec(label):
    p = [int(x) for x in label.split(":")]
    return p[0] * 3600 + p[1] * 60 + p[2] if len(p) == 3 else p[0] * 60 + p[1]


def _label(t):
    t = int(t); return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60:02d}:{t % 60:02d}"


def question(text):
    t = (text or "").replace("👇", "").replace("⬇", "").strip()
    return re.sub(r"^कमेंट में बताइए\s*:\s*", "", t).strip()


def user_thumb(keys):
    for k in keys or []:
        hits = sorted(glob.glob(f"{THUMBS}/{k}*.jpg"))
        if hits:
            return hits[0]
    return None


def thumb_problems(path):
    from PIL import Image, ImageStat
    if not path or not os.path.exists(path):
        return ["thumbnail file missing"]
    p = []
    if os.path.getsize(path) >= 2 * 1024 * 1024:
        p.append(f"thumbnail {os.path.getsize(path)} bytes >= 2 MB")
    im = Image.open(path)
    if im.size != (1280, 720):
        p.append(f"thumbnail {im.size[0]}x{im.size[1]} not 1280x720")
    # readability proxy at 160x90: luminance contrast (std dev) and dark/bright spread of the small image
    sm = im.convert("L").resize((160, 90))
    st = ImageStat.Stat(sm)
    px = sorted(sm.histogram() and [v for v, n in enumerate(sm.histogram()) for _ in range(n)])
    lo, hi = px[int(0.05 * len(px))], px[int(0.95 * len(px))]
    if st.stddev[0] < 40 or hi - lo < 120:
        p.append(f"low contrast at 160x90 (std {st.stddev[0]:.0f}, p5-p95 {hi - lo})")
    return p


def _chapters(desc):
    lines = desc.split("\n")
    idx = [(i, CHAP_RE.match(l)) for i, l in enumerate(lines)]
    return lines, [(i, _sec(m.group(1)), m.group(2)) for i, m in idx if m]


def fix_chapters(desc, duration, card_end=None, fix=True):
    """Returns (desc, problems, fixes). Merge/shift chapters shorter than 10 s; 00:00 first, ascending, in duration."""
    lines, ch = _chapters(desc)
    fixes = []
    if not ch:
        return desc, ["no chapters block"], fixes
    if not fix:
        return desc, _chap_problems([t for _, t, _ in ch], duration), fixes
    if ch[0][1] != 0:
        lines[ch[0][0]] = f"00:00 {ch[0][2]}"; fixes.append("first chapter set to 00:00")
        ch[0] = (ch[0][0], 0, ch[0][2])
    if len(ch) > 1 and ch[1][1] - ch[0][1] < 10:
        if card_end is not None and card_end >= 10 and ch[1][1] < 10:
            lines[ch[1][0]] = f"00:10 {ch[1][2]}"; ch[1] = (ch[1][0], 10, ch[1][2])
            fixes.append("2nd chapter shifted to 00:10 (title card still on screen)")
        else:
            lines[ch[1][0]] = None; ch.pop(1); fixes.append("too-short first chapter merged")
    i = 1
    while i < len(ch):
        end = ch[i + 1][1] if i + 1 < len(ch) else duration
        if end is not None and end - ch[i][1] < 10:
            lines[ch[i][0]] = None; ch.pop(i); fixes.append("chapter < 10 s merged into previous")
            continue
        i += 1
    return "\n".join(l for l in lines if l is not None), _chap_problems([t for _, t, _ in ch], duration), fixes


def _chap_problems(times, duration):
    p = []
    if times[:1] != [0]:
        p.append("first chapter not 00:00")
    if len(times) < 3:
        p.append(f"only {len(times)} chapters")
    if times != sorted(set(times)):
        p.append("chapter times not ascending")
    if duration and times and times[-1] >= duration:
        p.append("chapter beyond video duration")
    if any(b - a < 10 for a, b in zip(times, times[1:] + ([duration] if duration else []))):
        p.append("chapter shorter than 10 s")
    return p


def _suggested(phrase):
    """True/False if autocomplete has phrase (exact or as a prefix), None if unreachable."""
    sug = S.suggest(phrase.strip())
    if sug is None:
        return None
    ph = nfc(phrase).strip().lower()
    return any(nfc(x).lower() == ph or nfc(x).lower().startswith(ph) for x in sug)


def check(kind, m, fix=True):
    """kind 'short' | 'long'. Returns (fixed m, report). fix=False: score the metadata as it is (read-only)."""
    m = json.loads(json.dumps(m, ensure_ascii=False))
    items, fixes, notes = {}, [], []

    def res(k, ok, note=""):
        items[k] = {"ok": bool(ok), "note": note}

    title, desc = nfc(m.get("title", "")).strip(), nfc(m.get("description", ""))
    tags = [nfc(t).strip() for t in m.get("tags") or []]
    primary, alt = nfc(m.get("primary", "")).strip(), nfc(m.get("primary_alt", "")).strip()
    q = question(m.get("comment"))

    # 1 keyword
    if primary:
        a = _suggested(primary)
        if a is False and alt and _suggested(alt):
            primary, alt = alt, primary; a = True; notes.append(f"primary switched to autocomplete variant '{primary}'")
        res("autocomplete", a is not False, "autocomplete unreachable" if a is None else ("" if a else "primary not in autocomplete"))
    else:
        res("autocomplete", False, "no primary phrase")
    res("kw_title", _has(title[:40], primary) or (alt and _has(title[:40], alt)),
        "" if primary else "no primary phrase")
    if not items["kw_title"]["ok"] and primary:
        items["kw_title"]["note"] = f"'{primary}' not in first 40 chars of title"
    lines = desc.split("\n")
    if fix and primary and not (_has(lines[0], primary) or (alt and _has(lines[0], alt))):
        lines[0] = f"{primary}: {lines[0]}"; desc = "\n".join(lines); fixes.append("primary phrase added to description line 1")
    res("kw_desc", primary and (_has(desc.split("\n")[0], primary) or _has(desc.split("\n")[0], alt)))

    # 2 title
    if fix and "#shorts" in title.lower():
        title = re.sub(r"\s*#shorts\b", "", title, flags=re.I).strip(); fixes.append("#Shorts removed from title")
    em = EMOJI_RE.findall(title)
    if fix and len(em) > 1:
        keep = em[0]; title = EMOJI_RE.sub("", title).strip(); title = re.sub(r"\s{2,}", " ", title)
        if keep not in title:
            title = f"{title} {keep}"
        fixes.append("extra emojis removed from title")
    caps = re.findall(r"\b[A-Z]{4,}\b", title) if fix else []
    for w in caps:
        title = title.replace(w, w.capitalize())
    if caps:
        fixes.append(f"ALL CAPS fixed in title: {caps}")
    bait = [b for b in CLICKBAIT if re.search(b, title, re.I)]
    res("title_style", not bait, f"clickbait words {bait}" if bait else "")
    lo = 40 if kind == "short" else 50
    if fix and len(title) > 70 and " | " in title:
        t2 = title
        while len(t2) > 70 and " | " in t2:
            t2 = t2.rsplit(" | ", 1)[0].strip()
        if len(t2) >= lo and (not primary or _has(t2[:40], primary) or _has(t2[:40], alt)):
            title = t2; fixes.append("title trimmed at ' | ' to <= 70 chars")
    if fix and len(title) > 100:
        title = title[:100].rstrip(); fixes.append("title cut to 100 chars")
    style = []
    if "#shorts" in title.lower():
        style.append("#Shorts in title")
    if len(EMOJI_RE.findall(title)) > 1:
        style.append("more than 1 emoji")
    if re.findall(r"\b[A-Z]{4,}\b", title):
        style.append("ALL CAPS word")
    if style or bait:
        items["title_style"] = {"ok": False, "note": "; ".join(style + ([f"clickbait words {bait}"] if bait else []))}
    res("title_len", lo <= len(title) <= 70, f"{len(title)} chars (want {lo}-70)")
    res("title_first", primary and (nfc(title).lower().startswith(primary.lower()) or (alt and nfc(title).lower().startswith(alt.lower()))))

    # 3 description
    lines = desc.split("\n")
    if fix and q and not (_has(lines[0], q) and _has(desc[:150], q)):
        lines = [l for l in lines if question(l) != q]
        l0 = re.sub(r"\s*👇?\s*(कमेंट में बताइए\s*:\s*)?" + re.escape(q), "", lines[0]).rstrip()
        add = f" 👇 {q}"
        if len(l0) + len(add) > 150:  # keep the first sentence on line 1, the rest of the lead goes to line 2
            mm = re.match(r"(.+?[।?!.])\s+(.+)", l0)
            if mm and len(mm.group(1)) + len(add) <= 150:
                l0, rest = mm.group(1), mm.group(2)
                lines[1:1] = [rest] if len(lines) > 1 and not lines[1].strip() else [rest, ""]
        lines[0] = l0 + add; fixes.append("comment question put at the end of description line 1")
        desc = "\n".join(lines)
    head = desc[:150]
    rest = nfc(head)
    for x in (primary, alt, q):
        rest = rest.replace(nfc(x), "") if x else rest
    learn = len(re.sub(r"[\s👇:।?!.,|]", "", rest)) >= 25  # some "what you learn" text besides phrase + question
    res("desc_150", bool(_has(head, primary) or _has(head, alt)) and bool(q) and _has(head, q) and learn,
        "no comment question" if not q else ("" if _has(head, q) else "question not within first 150 chars")
        + ("" if learn else " / no 'what you learn' text in first 150"))
    if kind == "long":
        desc, cp, cf = fix_chapters(desc, m.get("duration"), m.get("card_end"), fix)
        fixes += cf
        res("chapters", not cp, "; ".join(cp))
        _, ch = _chapters(desc)
        first = ch[0][2] if ch else ""
        if fix and ch and primary and not (_has(first, primary) or _has(first, alt)):
            ls = desc.split("\n"); ls[ch[0][0]] = f"00:00 {primary}: {first}"; desc = "\n".join(ls)
            fixes.append("primary phrase added to first chapter title")
        _, ch = _chapters(desc)
        res("kw_chapter", ch and (_has(ch[0][2], primary) or _has(ch[0][2], alt)))
    if "🎥" not in desc or "youtube.com/watch" not in desc and "youtu.be/" not in desc:
        if fix and m.get("credit") and "🎥" not in desc:
            ls = desc.split("\n"); at = next((i for i, l in enumerate(ls) if l.strip().startswith("⚠️")), len(ls))
            ls[at:at] = [m["credit"], ""]; desc = "\n".join(ls); fixes.append("source credit inserted")
    res("credit", "🎥" in desc and ("youtube.com/watch" in desc or "youtu.be/" in desc), "credit line or source link missing")
    res("disclaimer", any(l.strip().startswith("⚠️") for l in desc.split("\n")), "⚠️ disclaimer line missing")
    # hashtags: exactly 3 at the end (+ #Shorts), total <= 5
    ls = desc.rstrip().split("\n")
    last = ls[-1].strip() if ls else ""
    hs_last = re.findall(r"#\S+", last) if last.startswith("#") else []
    if fix and last.startswith("#"):
        base = [h for h in hs_last if h.lower() != "#shorts"]
        if not base:
            base = [h for h in re.findall(r"#\S+", desc) if h.lower() != "#shorts"]
        want = base[:3] + (["#Shorts"] if kind == "short" else [])
        if want != hs_last:
            ls[-1] = " ".join(want); fixes.append("hashtag line normalised")
        desc = "\n".join(ls)
    hs_all = re.findall(r"#\S+", desc)
    end = re.findall(r"#\S+", desc.rstrip().split("\n")[-1])
    n3 = [h for h in end if h.lower() != "#shorts"]
    res("hashtags", len(n3) == 3 and len(hs_all) <= 5 and (kind != "short" or "#shorts" in [h.lower() for h in end]),
        f"end {end}, total {len(hs_all)}")
    lo_d, hi_d = (300, 1500) if kind == "short" else (600, 3000)
    res("desc_len", lo_d <= len(desc) <= hi_d, f"{len(desc)} chars (want {lo_d}-{hi_d})")

    # 4 tags
    seen, out = set(), []
    for t in [primary, alt] + tags + BRAND:
        t = re.sub(r"[<>,]", "", t or "").strip()
        if t and t.lower() not in seen and not any(re.search(o, t, re.I) for o in OTHER_CREATORS):
            seen.add(t.lower()); out.append(t)
    req = {x.lower() for x in [primary, alt] + BRAND if x}
    while len(out) > 15 or sum(S._tag_len(t) for t in out) + len(out) - 1 > 450:
        drop = next((i for i in range(len(out) - 1, -1, -1) if out[i].lower() not in req), None)
        if drop is None:
            break
        out.pop(drop)
    if fix and set(map(str.lower, out)) != set(map(str.lower, tags)):
        fixes.append(f"tags fixed ({len(tags)} -> {len(out)})")
    if fix:
        tags = out
    sec = [t for t in tags if t.lower() not in req and t.lower() not in {"आयुर्वेद", "ayurveda", "shorts"}]
    ac = [t for t in sec if _suggested(t)]
    tl = sum(S._tag_len(t) for t in tags) + len(tags) - 1
    tp = []
    lt = {t.lower() for t in tags}
    miss = [b for b in BRAND if b.lower() not in lt]
    if miss:
        tp.append(f"missing {miss}")
    if len(lt) != len(tags):
        tp.append("duplicate tags")
    oc = [t for t in tags if any(re.search(o, t, re.I) for o in OTHER_CREATORS)]
    if oc:
        tp.append(f"other creators {oc}")
    if not 8 <= len(tags) <= 15:
        tp.append(f"{len(tags)} tags")
    if tl > 450:
        tp.append(f"{tl} chars")
    if not alt or alt.lower() not in lt:
        tp.append("Hinglish/Devanagari variant missing")
    if len(ac) < 2:
        tp.append(f"{len(ac)} secondary autocomplete phrases")
    res("tags", not tp, "; ".join(tp))
    res("kw_tags", primary and primary.lower() in {t.lower() for t in tags})

    # 5 fields
    fp = []
    if str(m.get("categoryId")) != "27":
        fp.append(f"categoryId {m.get('categoryId')}")
    if m.get("defaultLanguage") != "hi" or m.get("defaultAudioLanguage") != "hi":
        fp.append(f"languages {m.get('defaultLanguage')}/{m.get('defaultAudioLanguage')}")
    res("fields", not fp, "; ".join(fp))
    if m.get("privacyStatus", "public") != "public" or m.get("selfDeclaredMadeForKids", False) is not False:
        if fix:
            fixes.append("privacyStatus public / madeForKids false set")
            m["privacyStatus"], m["selfDeclaredMadeForKids"] = "public", False
        else:
            fp.append(f"privacy {m.get('privacyStatus')} / madeForKids {m.get('selfDeclaredMadeForKids')}")
            res("fields", False, "; ".join(fp))
    en = (m.get("localizations") or {}).get("en") or {}
    res("en_loc", en.get("title") and en.get("description"), "no 'en' localization (title + first line)")

    # 6 engagement
    cq = [] if q else ["no comment question"]
    if q:
        cq += P.cta_problems(q, max_len=80)
        if not _has(desc.split("\n")[0], q):
            cq.append("question not in description line 1")
        if m.get("live_comment") is not None and question(m["live_comment"]) != q:
            cq.append(f"channel comment differs: '{question(m['live_comment'])}'")
    res("comment_q", not cq, "; ".join(cq))
    if kind == "long":
        ut = user_thumb(m.get("thumb_keys"))
        if ut and ut != m.get("thumb"):
            m["thumb"] = ut; notes.append(f"user thumbnail used: {os.path.basename(ut)}")
        tp = thumb_problems(m.get("thumb"))
        res("thumbnail", not tp, "; ".join(tp))

    # 7 compliance (RULES_V2 hard lines)
    blob = "\n".join([title, desc, " ".join(tags), q, en.get("title", ""), en.get("description", "")])
    cp = P.caption_problems(blob) + [f"banned: {b}" for b in S.SEO_BANNED if re.search(b, blob, re.I)]
    cp += [f"patient identifier: {b}" for b in PATIENT if re.search(b, blob, re.I)]
    cp += [f"cta: {x}" for x in (P.cta_problems(q, max_len=80) if q else []) if x.startswith("medical")]
    res("compliance", not cp, "; ".join(cp))

    m.update(title=title, description=desc, tags=tags, primary=primary, primary_alt=alt)
    use = [k for k in W if kind == "long" or k not in LONG_ONLY]
    score = round(100 * sum(W[k] for k in use if items.get(k, {}).get("ok")) / sum(W[k] for k in use))
    hard = [f"{k}: {items[k]['note'] or 'fail'}" for k in use if k in HARD and not items[k]["ok"]]
    return m, {"kind": kind, "score": score, "hard": hard, "fixes": fixes, "notes": notes,
               "items": {k: items[k] for k in use if k in items}}


def log(ident, video, rep, mode="pre-upload"):
    rec = {"t": datetime.now(timezone.utc).isoformat(), "id": ident, "video": video, "mode": mode, **rep}
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    fails = [k for k, v in rep["items"].items() if not v["ok"]]
    print(f"YT SEO CHECK {ident} {video or ''} score {rep['score']}" + (f" HARD FAIL {rep['hard']}" if rep["hard"] else "")
          + (f" | fixed: {', '.join(rep['fixes'])}" if rep["fixes"] else "") + (f" | open: {', '.join(fails)}" if fails else ""))


# ---- helpers to build m from the existing pipelines ----
def short_meta(clip, seo, snippet, locs):
    return {**snippet, "localizations": locs or {}, "primary": seo.get("primary", "") if seo else "",
            "primary_alt": seo.get("primary_hinglish", "") if seo else "", "comment": (seo or {}).get("comment", ""),
            "credit": S.credit(clip, S.source_url(clip)), "privacyStatus": "public", "selfDeclaredMadeForKids": False}


def long_meta(d, desc, meta, plan, rep, snippet, locs=None, lid=None, vid=None):
    import long_build as L
    card_end = None
    ch = rep.get("chapters") or []
    if ch and ch[0]["t"] == 0:
        try:  # first content chapter starts after intro + hook; its title card is the next 3 s
            dur = lambda f: float(__import__("subprocess").run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                  "-of", "csv=p=0", str(f)], capture_output=True, text=True).stdout or 0)
            card_end = sum(dur(d / f) for f in ("c_intro.mp4", "c_hook.mp4", "c_chap00.mp4") if (d / f).exists())
        except Exception:
            card_end = None
    return {**snippet, "description": desc, "localizations": locs or {}, "primary": meta.get("primary", ""),
            "primary_alt": next((t for t in meta.get("tags", []) if t.lower() != meta.get("primary", "").lower()
                                 and not any("ऀ" <= c <= "ॿ" for c in t)), ""),
            "comment": L.cta_question(plan, meta), "duration": rep.get("duration"), "thumb": str(d / "thumb.jpg"),
            "thumb_keys": [k for k in (vid, lid or rep.get("id")) if k], "card_end": card_end}


def main():
    """Read-only check of live videos: --videos ID,ID (Shorts from queue.json) and --long VID (long_queue.json)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # tools/post_yt.py, not /opt/aks/app/post_yt.py
    import post_yt as Y
    from pathlib import Path
    args = sys.argv[1:]
    shorts = args[args.index("--videos") + 1].split(",") if "--videos" in args else []
    longs = args[args.index("--long") + 1].split(",") if "--long" in args else []
    tok = Y.access_token(P.env())
    ids = shorts + longs
    r = S._req(Y, tok, "GET", f"{S.API}/videos?part=snippet,status,localizations,contentDetails&id={','.join(ids)}")
    Y.charge("yt_seo_check", f"ok list {len(ids)}", "units", 1)
    live = {i["id"]: i for i in r.get("items", [])}
    q = json.load(open(P.QUEUE)); byv = {c.get("yt_video_id"): c for c in q}
    lq = {x["yt_video_id"]: x for x in json.load(open(f"{A}/assets/long_queue.json"))}
    out = {}
    for vid in ids:
        it = live.get(vid)
        if not it:
            print("not found", vid); continue
        sn, st = it["snippet"], it["status"]
        try:
            cm = S._req(Y, tok, "GET", f"{S.API}/commentThreads?part=snippet&videoId={vid}&maxResults=20&order=time")
            Y.charge("yt_seo_check", f"ok comments {vid}", "units", 1)
            own = [c["snippet"]["topLevelComment"]["snippet"] for c in cm.get("items", [])
                   if c["snippet"]["topLevelComment"]["snippet"].get("authorChannelId", {}).get("value") == sn["channelId"]]
            live_comment = own[-1]["textOriginal"] if own else ""
        except Exception as ex:
            live_comment = None; print("comments unavailable", vid, str(ex)[:120])
        base = {"title": sn["title"], "description": sn.get("description", ""), "tags": sn.get("tags", []),
                "categoryId": sn.get("categoryId"), "defaultLanguage": sn.get("defaultLanguage"),
                "defaultAudioLanguage": sn.get("defaultAudioLanguage"), "privacyStatus": st.get("privacyStatus"),
                "selfDeclaredMadeForKids": st.get("selfDeclaredMadeForKids", False),
                "localizations": it.get("localizations", {}), "live_comment": live_comment}
        if vid in lq:
            import long_build as L
            d = Path(lq[vid]["dir"]); meta = json.loads((d / "meta.json").read_text()); plan = json.loads((d / "plan.json").read_text())
            rep = json.loads((d / "report.json").read_text())
            m = long_meta(d, base["description"], meta, plan, rep, base, base["localizations"], lq[vid]["id"], vid)
            m["comment"] = question(base["description"].split("\n")[0].split("👇")[-1]) if "👇" in base["description"].split("\n")[0] else m["comment"]
            m["live_comment"] = live_comment
            iso = it["contentDetails"]["duration"]; mm = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso)
            m["duration"] = int(mm.group(1) or 0) * 3600 + int(mm.group(2) or 0) * 60 + int(mm.group(3) or 0)
            _, rp = check("long", m, fix=False); ident = lq[vid]["id"]
        else:
            c = byv.get(vid, {}); seo = c.get("yt_seo") or {}
            m = {**base, "primary": seo.get("primary", ""), "primary_alt": seo.get("primary_hinglish", ""),
                 "comment": seo.get("comment", ""), "credit": S.credit(c, S.source_url(c)) if c else ""}
            _, rp = check("short", m, fix=False); ident = c.get("id", vid)
        log(ident, vid, rp, "read-only live check")
        out[vid] = rp
    return out


if __name__ == "__main__":
    main()
