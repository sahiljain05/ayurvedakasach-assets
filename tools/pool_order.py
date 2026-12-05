#!/usr/bin/env python3
"""Pool order (user decision 6 Dec 2026 IST): alternate by IST day-of-year.
Even day-of-year -> "newest" (upload date, newest first); odd -> "views" (most-viewed first).
Ties: views desc, then file order. in_progress lines always come first.
Usage: pool_order.py mode            -> prints newest|views for the current IST date
       pool_order.py list [N]         -> prints the mode, then the ordered todo/in_progress IDs per pool file
       (optional env POOL_ORDER_DATE=YYYY-MM-DD to test another IST date)"""
import os, sys, datetime
from zoneinfo import ZoneInfo
S = '/opt/aks/assets/sources/'
FILES = ['pool_v2.txt', 'pool_videos.txt']

def mode(d=None):
    if d is None:
        e = os.environ.get('POOL_ORDER_DATE')
        d = datetime.date.fromisoformat(e) if e else datetime.datetime.now(ZoneInfo('Asia/Kolkata')).date()
    return 'newest' if d.timetuple().tm_yday % 2 == 0 else 'views'

def ordered(path, m):
    rows = []
    for i, l in enumerate(open(path, encoding='utf-8')):
        if l.startswith('#') or not l.strip():
            continue
        p = [x.strip() for x in l.rstrip('\n').split(' | ')]
        if len(p) < 6:
            continue
        st = p[-1]
        if not (st == 'todo' or st.startswith('in_progress')):
            continue
        try:
            views = int(p[-3])
        except ValueError:
            views = 0
        date = p[-2]
        prog = 0 if st.startswith('in_progress') else 1
        key = (prog, ''.join(chr(0x10FFFF - ord(c)) for c in date), -views, i) if m == 'newest' else (prog, -views, i)
        rows.append((key, p[0], date, views))
    rows.sort()
    return rows

if __name__ == '__main__':
    m = mode()
    if len(sys.argv) < 2 or sys.argv[1] == 'mode':
        print(m); sys.exit()
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 40
    print(f'POOL ORDER: {m}')
    for f in FILES:
        r = ordered(S + f, m)
        print(f'{f} ({len(r)} todo/in_progress, first {min(n, len(r))}): ' + (', '.join(x[1] for x in r[:n]) or 'none'))
