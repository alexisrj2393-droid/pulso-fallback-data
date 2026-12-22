import json,sys,re,ssl,urllib.request
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, r"D:\pulso-fallback-data")
import build_fallback as bf
sys.path.insert(0, r"D:\pulso-fallback-data\tools")
sys.stdout.reconfigure(encoding="utf-8")
CTX=ssl._create_unverified_context()
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122 Safari/537.36"
pc=json.load(open("tools/panel_country.json",encoding="utf-8"))
hosts=list(json.load(open("tools/panel_lists.json",encoding="utf-8")).keys())
# tambien AR_CORE 190.7.19.206 (ya esta en hosts? si)
def get(hp):
    try:
        txt=urllib.request.urlopen(urllib.request.Request(f"http://{hp}/playlist.m3u",headers={"User-Agent":UA}),timeout=10,context=CTX).read().decode("utf-8","replace")
    except Exception: return hp,[]
    lines=txt.splitlines(); out=[]; name=""
    for i,l in enumerate(lines):
        l=l.strip()
        if l.startswith("#EXTINF"): name=l.split(",",1)[-1].strip()
        elif l.startswith("http") and name:
            c=bf.clean(name)
            if c in ("tnt sports","tntsports","tnt sport"): out.append((name,l.split("|")[0].strip()))
            name=""
    return hp,out
res={}
with ThreadPoolExecutor(max_workers=14) as ex:
    for hp,lst in ex.map(get,hosts):
        if lst: res[hp]=lst
tot=[(hp,n,u) for hp,lst in res.items() for n,u in lst]
from collections import Counter
print("paneles con 'TNT Sports':",len(res),"entradas:",len(tot))
print("por tier:",Counter(pc.get(hp,{}).get("tier","?") for hp,_,_ in tot))
for hp,n,u in tot[:40]: print(f"  {pc.get(hp,{}).get('tier','?'):10s} {hp:22s} {n:20s} {u}")
json.dump([{"host":hp,"name":n,"url":u,"tier":pc.get(hp,{}).get("tier","?")} for hp,n,u in tot],open("tools/tntsports_scrape.json","w"),indent=1)
