# POOL_V2 builder (14 Dec 2026 refill). Usage: /opt/aks/app/ytdlp.sh --flat-playlist --extractor-args "youtubetab:approximate_date" --print "%(id)s\t%(duration)s\t%(view_count)s\t%(upload_date)s\t%(title)s" https://www.youtube.com/@acharyamanishji/videos > uploads.tsv; python pool_v2_build.py uploads.tsv  (then drop "success/healing story" lines)
import re,json,sys
A='/opt/aks/assets/'
txt=''.join(open(A+f,encoding='utf-8').read() for f in ['sources/pool_videos.txt','sources/new_videos.txt','sources/live_videos.txt','sources/webinar_log.md','sources/long_log.md','queue.json','sources/pool_v2.txt'])
seen=set(re.findall(r'[A-Za-z0-9_-]{11}',txt))
DROP=re.compile(r'testimonial|patient|मरीज|अनुभव|experience|story|स्टोरी|कहानी|ठीक हुए|ठीक हुई|recovered|review|hospital|हॉस्पिटल|अस्पताल|hiims therapy|\btherapy\b|treatment results|camp\b|कैंप|sadhguru|centre|center|सेंटर|package|पैकेज|price|प्राइस|कीमत|fees|फीस|admission|offer|ऑफर|discount|launch|लॉन्च|divya kit|kit\b|किट|\bcd\b|सीडी|divya sadhna|product|प्रोडक्ट|mantra|मंत्र|havan|हवन|यज्ञ|biswaroop|बिस्वरूप|brc\b|neha|नेहा|community|कम्युनिटी|\bjoin\b|जुड़िए|admit|booking|बुकिंग|contact|संपर्क|call\b',re.I)
rows=[]
for l in open(sys.argv[1],encoding='utf-8'):
    p=l.rstrip('\n').split('\t',4)
    if len(p)<5: continue
    i,d,v,dt,t=p
    try: d=float(d)
    except: continue
    if not 240<=d<=3600 or i in seen or DROP.search(t): continue
    v=int(v) if v not in ('NA','None','') else 0
    dt=f'{dt[:4]}-{dt[4:6]}-{dt[6:]}' if dt[:1].isdigit() else 'NA'
    rows.append((v,i,t.replace('|','/'),f'{int(d)//60}:{int(d)%60:02d}',dt))
rows.sort(key=lambda r:-r[0])
print(len(rows),file=sys.stderr)
for v,i,t,ln,dt in rows: print(f'{i} | {t} | {ln} | {v} | {dt} | todo')
