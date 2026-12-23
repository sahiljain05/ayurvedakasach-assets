#!/usr/bin/env python3
"""REMINE (user decision 23 Dec 2026, 'A+B'): build sources/remine.txt.
Every source that already gave clips (queue.json, any status except deleted; done markers / list lines "done (n clips")
and is >= 15 min long, ranked by how many clips it could still give.
Per source: used windows = absolute source seconds of every earlier clip (live/window offsets added); the remine run
must pick NEW windows that do not overlap any of them by even 1 s and cover a different topic/hook.
capacity = min(CAP, length_min // 5) ; left = capacity - taken ; rank by left, then free minutes.
Usage: remine_build.py [--write]   (prints the table; --write rewrites sources/remine.txt keeping existing statuses)"""
import json, re, os, sys, glob, subprocess
A = '/opt/aks'; S = A + '/assets/sources/'
CAP = 6; MIN_LEN = 15 * 60
# window files queued without an offset field (offset from sources/webinar_log.md: window 2796-2842 cut with 10 s padding)
KNOWN_OFFSET = {'DmWr7zGSa84_w1.mp4': 2786.0}
EXCL = re.compile(r'neha|biswaroop|\bbrc\b', re.I)

def hms(t):
    p = [float(x) for x in t.strip().split(':')]
    s = 0
    for x in p: s = s * 60 + x
    return s

lengths, titles = {}, {}
for f in ['pool_v2.txt', 'pool_videos.txt', 'live_videos.txt']:
    for l in open(S + f, encoding='utf-8'):
        if l.startswith('#') or ' | ' not in l: continue
        p = [x.strip() for x in l.split(' | ')]
        for x in p[2:4]:
            if re.fullmatch(r'\d+(:\d\d){1,2}', x):
                lengths.setdefault(p[0], hms(x)); titles.setdefault(p[0], p[1]); break
for l in open(S + 'new_videos.txt', encoding='utf-8'):
    m = re.match(r'(\S{11})\s+#\s*(.*?)\((\d+(?::\d\d){1,2})\)', l)
    if m: lengths.setdefault(m[1], hms(m[3])); titles.setdefault(m[1], m[2].strip())
# webinar priority list lengths (e.g. "(1h58)" / "(56 min)") from daily_prompt.md
for l in open(A + '/app/daily_prompt.md', encoding='utf-8'):
    m = re.match(r'(\S{11})\s+#\s*(.*)', l)
    if not m: continue
    h = re.search(r'\((\d+)h(\d\d)\)', m[2]); mi = re.search(r'\((\d+) min\)', m[2]); mm = re.search(r'(\d+)-min', m[2])
    sec = int(h[1]) * 3600 + int(h[2]) * 60 if h else int(mi[1]) * 60 if mi else int(mm[1]) * 60 if mm else None
    if sec: lengths.setdefault(m[1], sec); titles.setdefault(m[1], m[2].strip())

def probe_len(vid):
    for f in [f'{A}/source/{vid}.mp4']:
        if os.path.exists(f):
            try: return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], text=True))
            except Exception: pass
    j = f'{A}/work/{vid}.json'
    if os.path.exists(j):
        try:
            d = json.load(open(j)); w = d.get('words') or d.get('segments') or []
            if w: return float(w[-1].get('e', w[-1].get('end', 0)))
        except Exception: pass
    return None

q = json.load(open(A + '/assets/queue.json'))
src = {}
for c in q:
    if c.get('status') == 'deleted': continue
    vid = c.get('pool_id') or c.get('live_id')
    s = c.get('source', '')
    if not vid:
        m = re.match(r'(.{11})(_w\d+)?\.mp4$', s)
        if not m: continue
        vid = m[1]
    off = c.get('live_offset') or c.get('window_offset') or KNOWN_OFFSET.get(s, 0)
    t = c.get('tightened')
    st, en = (t['orig_start'], t['orig_end']) if isinstance(t, dict) else (c['start'], c['end'])
    if not re.search(r'_w\d+\.mp4$', s): off = 0
    d = src.setdefault(vid, {'clips': [], 'excl': False})
    d['clips'].append((round(off + st, 2), round(off + en, 2), c['id'], (c.get('title') or c.get('hook') or c.get('topic') or '')[:70]))
    if EXCL.search(c.get('speaker', '')): d['excl'] = True

old = {}
if os.path.exists(S + 'remine.txt'):
    for l in open(S + 'remine.txt', encoding='utf-8'):
        if not l.startswith('#') and ' | ' in l:
            p = [x.strip() for x in l.rstrip('\n').split(' | ')]; old[p[0]] = p[-1]

rows = []
for vid, d in src.items():
    if d['excl']: continue
    L = lengths.get(vid) or probe_len(vid)
    if not L or L < MIN_LEN: continue
    taken = len(d['clips']); used = sum(e - s for s, e, *_ in d['clips'])
    left = max(0, min(CAP, int(L // 300)) - taken)
    if left == 0: continue
    big = L > 60 * 60  # lives/webinars: over vidIQ's 299 MB import limit -> yt-dlp sections (needs cookies)
    rows.append((left, (L - used) / 60, vid, L, taken, d['clips'], big))
rows.sort(key=lambda r: (-r[0], -r[1]))

def fmt(s):
    s = int(s); return f'{s//3600}:{s%3600//60:02d}:{s%60:02d}' if s >= 3600 else f'{s//60}:{s%60:02d}'

out = ['# REMINE (user decision 23 Dec 2026 "A+B", tools/remine_build.py): sources that already gave clips, >= 15 min, ranked by clips still possible.',
       '# Rules: per-source cap 6 (taken counts); NEW windows only: no overlap (not even 1 s) with any "used" window below (absolute source seconds);',
       '# different topic/hook than the earlier clips (titles listed). RULES_V2 hard lines, Dr. Neha / Dr. BRC excluded, same QC/crop/caption/CTA/SEO check.',
       '# Status: todo | in_progress | done (<n> clips, <date>) | skipped (<reason>) | todo (cookies) = >60 min live/webinar, yt-dlp sections only, waits for B (cookies).',
       '# Format: id | title | length | taken | left | used windows [start-end id "title"; ...] | status']
for left, free, vid, L, taken, clips, big in rows:
    used = '; '.join(f'{fmt(s)}-{fmt(e)} {i} "{t}"' for s, e, i, t in sorted(clips))
    st = old.get(vid) or ('todo (cookies)' if big else 'todo')
    out.append(f'{vid} | {titles.get(vid, "?")[:90]} | {fmt(L)} | {taken} | {left} | {used} | {st}')
print('\n'.join(out))
print(f'# {len(rows)} sources, {sum(r[0] for r in rows)} clip slots left ({sum(r[0] for r in rows if not r[6])} vidIQ-importable now, {sum(r[0] for r in rows if r[6])} need cookies)', file=sys.stderr)
if '--write' in sys.argv:
    open(S + 'remine.txt', 'w', encoding='utf-8').write('\n'.join(out) + '\n')
