import json,sys,re,ssl,urllib.request
sys.stdout.reconfigure(encoding="utf-8")
CTX=ssl._create_unverified_context()
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122 Safari/537.36"
old=json.load(open("fallback_sports.json",encoding="utf-8"))
print("=== ANCHORS viejos (fallback actual) ===")
for sid in ("deporte de argentina/espn","deporte de argentina/espn 4","deporte de argentina/espn premium","deporte de argentina/tyc sports"):
    print(f"\n{sid}")
    for a in old["channels"].get(sid,{}).get("alt_sources",[]):
        print("   ", a["url"], "| prio", a.get("priority"))

print("\n=== lineas ESPN / TyC en los paneles AR_CORE y en 192.141.98.91 ===")
for hp in ("200.219.40.1:8000","190.7.19.206:8098","192.141.98.91:8000"):
    try:
        req=urllib.request.Request(f"http://{hp}/playlist.m3u",headers={"User-Agent":UA})
        txt=urllib.request.urlopen(req,timeout=9,context=CTX).read().decode("utf-8","replace")
        lines=txt.splitlines()
        print(f"\n--- {hp}")
        for i,l in enumerate(lines):
            if l.startswith("#EXTINF") and re.search(r"espn|tyc", l, re.I):
                url=lines[i+1] if i+1<len(lines) else ""
                print("  ", re.sub(r"#EXTINF[^,]*,\s*","",l)[:45].ljust(45), url)
    except Exception as e:
        print(hp,"ERR",e)
