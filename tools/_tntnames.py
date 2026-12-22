import json,sys,re
from collections import Counter
sys.stdout.reconfigure(encoding="utf-8")
lists=json.load(open("tools/panel_lists.json",encoding="utf-8"))
pc=json.load(open("tools/panel_country.json",encoding="utf-8"))
print("=== nombres con TNT en TODAS las grillas ===")
c=Counter()
for hp,names in lists.items():
    for n in names:
        if re.search(r"tnt", n, re.I):
            c[n.strip()]+=1
for n,k in c.most_common(40):
    print(f"  {k:4d}  {n}")

print("\n=== 'tnt' en un panel AR_CORE (200.219.40.1) ===")
for hp in ("200.219.40.1:8000","190.7.19.206:8098"):
    print(hp, [n for n in lists.get(hp,[]) if re.search(r"tnt|premium|fox|espn|tyc|dsport|deportv", n, re.I)])

print("\n=== 'deporte' en AR_CORE (para ver que canales trae) ===")
for n in lists.get("200.219.40.1:8000",[]):
    print("  ", n)
