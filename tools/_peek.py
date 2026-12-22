import json,sys,urllib.request,ssl,re
sys.stdout.reconfigure(encoding="utf-8")
CTX=ssl._create_unverified_context()
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122 Safari/537.36"
d=json.load(open("tools/harvest.json",encoding="utf-8"))
hosts=sorted({c["host"] for v in d["by_sid"].values() for c in v})
print("hosts con alts Pack:",len(hosts))
# muestra 3 paneles: lista completa de nombres (para ver marcadores de pais)
for hp in hosts[:3]:
    try:
        req=urllib.request.Request(f"http://{hp}/playlist.m3u",headers={"User-Agent":UA})
        txt=urllib.request.urlopen(req,timeout=8,context=CTX).read().decode("utf-8","replace")
        names=re.findall(r"#EXTINF:[^,]*,(.*)",txt)
        print(f"\n--- {hp}: {len(names)} canales")
        print(" | ".join(n.strip()[:28] for n in names[:40]))
    except Exception as e:
        print(hp,"ERR",type(e).__name__)
