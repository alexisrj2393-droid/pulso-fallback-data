import json,sys,os,time
sys.stdout.reconfigure(encoding="utf-8")
d=json.load(open("tools/verify.json",encoding="utf-8"))["by_sid"]
print("sids:",len(d))
k=list(d)[0]; print("keys ejemplo:",list(d[k].keys()))
srcs=set(v.get("anchor_src") for v in d.values())
print("anchor_src:",srcs)
# cuantos matches por canal
for sid,v in d.items():
    cs=v.get("cands",[])
    m=[c for c in cs if c.get("match")]
    print(f"{sid:42s} cands={len(cs):2d} match={len(m):2d} src={v.get('anchor_src')}")
print("\nmtime:",time.ctime(os.path.getmtime("tools/verify.json")))
