#!/usr/bin/env python3
"""Referencias AR de iptv-org (curadas por pais) para arbitrar feeds.

Parsea countries/ar.m3u respetando #EXTVLCOPT (UA), y ademas trae el listado de
canales con metadata (id, nombre) para mapear a los stableId relevantes.
Salida: tools/ar_refs.json
"""
from __future__ import annotations
import json, os, re, ssl, sys, urllib.request

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CTX = ssl._create_unverified_context()
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122 Safari/537.36"
URL = "https://iptv-org.github.io/iptv/countries/ar.m3u"

# nombres iptv-org -> stableId de Pulso
MAP = {
    "espn latin america argentina": "deporte de argentina/espn",
    "espn 2 latin america argentina": "deporte de argentina/espn 2",
    "espn 3 latin america argentina": "deporte de argentina/espn 3",
    "espn premium hd": "deporte de argentina/espn premium",
    "espn premium": "deporte de argentina/espn premium",
    "fox sports": "deporte de argentina/fox sports",
    "fox sports hd": "deporte de argentina/fox sports",
    "tnt sports premium argentina hd": "deporte de argentina/tnt sports premium",
    "tnt sports premium": "deporte de argentina/tnt sports premium",
    "tyc sports": "deporte de argentina/tyc sports",
    "dsports": "dsports/dsports",
    "deportv": "deporte de argentina/deportv",
}


def parse(txt):
    out = []
    name = None; tvg = ""; hdr = {}; url = None
    for raw in txt.splitlines():
        l = raw.strip()
        if l.startswith("#EXTINF"):
            name = l.split(",")[-1].strip()
            m = re.search(r'tvg-id="([^"]*)"', l)
            tvg = m.group(1) if m else ""
            hdr = {}
        elif l.startswith("#EXTVLCOPT:"):
            kv = l.split(":", 1)[1]
            if "=" in kv:
                k, v = kv.split("=", 1)
                if k.lower() == "http-user-agent": hdr["User-Agent"] = v.strip()
                if k.lower() == "http-referrer": hdr["Referer"] = v.strip()
        elif l.startswith("http"):
            if name:
                out.append({"name": name, "id": tvg, "url": l.split("|")[0].strip(), "headers": hdr})
            name = None; hdr = {}
    return out


def main():
    txt = urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": UA}), timeout=30,
                                 context=CTX).read().decode("utf-8", "replace")
    entries = parse(txt)
    refs = {}
    for e in entries:
        key = re.sub(r"\s*\(\d+p\)\s*", "", e["name"]).lower().strip()
        sid = MAP.get(key)
        if not sid:
            # match parcial para variantes de nombre
            low = e["name"].lower()
            if "espn premium" in low: sid = "deporte de argentina/espn premium"
            elif "espn 2 latin america argentina" in low: sid = "deporte de argentina/espn 2"
            elif "espn 3 latin america argentina" in low: sid = "deporte de argentina/espn 3"
            elif low.startswith("espn latin america argentina"): sid = "deporte de argentina/espn"
            elif low.startswith("fox sports"): sid = "deporte de argentina/fox sports"
            elif "tnt sports premium" in low: sid = "deporte de argentina/tnt sports premium"
            elif "tyc sports" in low: sid = "deporte de argentina/tyc sports"
            elif "dsports" in low: sid = "dsports/dsports"
            elif "deportv" in low: sid = "deporte de argentina/deportv"
        if sid:
            refs.setdefault(sid, []).append(e)
    json.dump(refs, open(os.path.join(HERE, "tools", "ar_refs.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    for sid, lst in sorted(refs.items()):
        print(f"\n{sid}")
        for e in lst:
            print(f"   [{e['id']:28s}] {e['name'][:34]:34s} {e['url'][:66]} hdr={'UA' if e['headers'] else '-'}")


if __name__ == "__main__":
    main()
