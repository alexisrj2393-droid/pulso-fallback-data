import json,sys,re
sys.stdout.reconfigure(encoding="utf-8")
lists=json.load(open("tools/panel_lists.json",encoding="utf-8"))
pc=json.load(open("tools/panel_country.json",encoding="utf-8"))
rows=[]
for hp,names in lists.items():
    t=pc.get(hp,{}).get("tier","?")
    if t=="OTHER": continue
    low=[n.lower().strip() for n in names]
    has567=any(re.fullmatch(r"espn [567].*", n) for n in low)
    # linea AR: ESPN Premium y ESPN 4 presentes
    has_prem=any(re.search(r"espn premium", n) for n in low)
    has_e4=any(re.search(r"espn 4", n) for n in low)
    rows.append((t,hp,has567,has_prem,has_e4))
# tambien marcar los que matchearon AR_CORE en verify.json
v=json.load(open("tools/verify.json",encoding="utf-8"))["by_sid"]
ar_ok=set()
for sid,rec in v.items():
    for c in rec.get("cands",[]):
        if c.get("match") and c.get("tier")!="AR_CORE":
            ar_ok.add(c["host"])
print(f"{'tier':10s} {'host':24s} {'E567':5s} {'Prem':5s} {'E4':4s} {'matchAR':7s}")
for t,hp,h567,hp_,he4 in sorted(rows,key=lambda r:(r[0],r[1])):
    print(f"{t:10s} {hp:24s} {str(h567):5s} {str(hp_):5s} {str(he4):4s} {'SI' if hp in ar_ok else '-':7s}")
