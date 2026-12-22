import json,sys
from collections import Counter
sys.stdout.reconfigure(encoding="utf-8")
s=json.load(open("tools/scored.json",encoding="utf-8"))["by_sid"]
pc=json.load(open("tools/panel_country.json",encoding="utf-8"))
h=json.load(open("tools/harvest.json",encoding="utf-8"))
print(f"{'canal':42s} {'total':>5s} {'ARcore':>6s} {'ARpkg':>5s} {'ARweak':>6s}")
for sid,lst in sorted(s.items()):
    host_of={c["url"]:c["host"] for c in h["by_sid"].get(sid,[])}
    t=Counter(pc.get(host_of.get(m["url"],""),{}).get("tier","?") for m in lst)
    print(f"{sid:42s} {len(lst):5d} {t.get('AR_CORE',0):6d} {t.get('AR_PACKAGE',0):5d} {t.get('AR_WEAK',0):6d}")
