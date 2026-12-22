import sys,re,ssl,urllib.request
sys.stdout.reconfigure(encoding="utf-8")
CTX=ssl._create_unverified_context()
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122 Safari/537.36"
for cc in ("ar","cl","pe","co","mx"):
    url=f"https://iptv-org.github.io/iptv/countries/{cc}.m3u"
    try:
        txt=urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":UA}),timeout=25,context=CTX).read().decode("utf-8","replace")
    except Exception as e:
        print(cc,"ERR",e); continue
    lines=txt.splitlines()
    print(f"\n=== iptv-org {cc.upper()}: {len(lines)} lineas")
    for i,l in enumerate(lines):
        if l.startswith("#EXTINF") and re.search(r"\b(espn|tyc|fox sports|tnt sports|dsports|deportv)\b", l, re.I):
            url=lines[i+1] if i+1<len(lines) else ""
            tid=re.search(r'tvg-id="([^"]*)"',l)
            name=l.split(",")[-1]
            print(f"  {name[:34]:34s} id={tid.group(1) if tid else '-':16s} {url[:70]}")
