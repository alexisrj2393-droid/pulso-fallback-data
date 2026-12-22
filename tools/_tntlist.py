import json,sys
sys.stdout.reconfigure(encoding="utf-8")
h=json.load(open("tools/harvest.json",encoding="utf-8"))
pc=json.load(open("tools/panel_country.json",encoding="utf-8"))
s=json.load(open("tools/scored.json",encoding="utf-8"))["by_sid"]
sc={m["url"]:m.get("score",0) for m in s.get("deporte de argentina/tnt sports premium",[])}
print("TNT Sports Premium alts cosechados por tier:")
rows=[]
for c in h["by_sid"].get("deporte de argentina/tnt sports premium",[]):
    t=pc.get(c["host"],{}).get("tier","?")
    rows.append((t,sc.get(c["url"],0),c["host"],c["url"]))
from collections import Counter
print(Counter(r[0] for r in rows))
for r in sorted(rows,key=lambda x:(-x[1])):
    if r[0] in ("AR_CORE","AR_PACKAGE"):
        print(f"  {r[0]:10s} score={r[1]:5.1f} {r[3]}")
