import subprocess,sys,os,json
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, r"D:\pulso-fallback-data\tools")
import verify_frames as vf
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122 Safari/537.36"
os.makedirs("tools/shots/tnt",exist_ok=True)
h=json.load(open("tools/harvest.json",encoding="utf-8"))
pc=json.load(open("tools/panel_country.json",encoding="utf-8"))
s=json.load(open("tools/scored.json",encoding="utf-8"))["by_sid"]
sc={m["url"]:m.get("score",0) for m in s.get("deporte de argentina/tnt sports premium",[])}
cands=[]
for c in h["by_sid"].get("deporte de argentina/tnt sports premium",[]):
    if pc.get(c["host"],{}).get("tier")=="AR_PACKAGE":
        cands.append((sc.get(c["url"],0),c["url"],c["host"]))
cands.sort(reverse=True)
def grab(i_item):
    i,(score,url,host)=i_item
    out=f"tools/shots/tnt/t{i:02d}.png"
    cmd=[vf.FF,"-hide_banner","-loglevel","error","-user_agent",UA,"-i",url,"-t","12","-vf","fps=1/3,scale=480:270","-frames:v","1","-y",out]
    try: subprocess.run(cmd,timeout=35,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    except Exception: pass
    ok=os.path.exists(out) and os.path.getsize(out)>2000
    return i,host,url,score,ok
with ThreadPoolExecutor(max_workers=6) as ex:
    res=list(ex.map(grab,list(enumerate(cands))))
good=[r for r in res if r[4]]
print("capturados:",len(good),"/",len(cands))
json.dump([{"i":r[0],"host":r[1],"url":r[2],"score":r[3]} for r in good],open("tools/shots/tnt/index.json","w"),indent=1)
# armar hojas 2x2
def sheet(ids,out):
    ins=[f"tools/shots/tnt/t{i:02d}.png" for i in ids]
    ins=[p for p in ins if os.path.exists(p)]
    if len(ins)<2: return
    cmd=[vf.FF,"-hide_banner","-loglevel","error"]
    for p in ins: cmd+=["-i",p]
    n=len(ins)
    if n==4:
        lay="0_0|w0_0|0_h0|w0_h0"
    elif n==3:
        lay="0_0|w0_0|0_h0"
    else:
        lay="0_0|w0_0"
    fc="".join(f"[{k}]" for k in range(n))+f"xstack=inputs={n}:layout={lay}:fill=black"
    cmd+=["-filter_complex",fc,"-y",out]
    subprocess.run(cmd,timeout=30,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    print("hoja",out,os.path.exists(out))
ids=[r[0] for r in good]
for k in range(0,len(ids),4):
    sheet(ids[k:k+4], f"tools/shots/tnt_sheet{k//4}.png")
