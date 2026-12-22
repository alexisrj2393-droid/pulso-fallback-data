#!/usr/bin/env python3
"""Baja y cachea la lista completa (/playlist.m3u) de cada panel que aporto alts."""
from __future__ import annotations
import json, os, re, ssl, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CTX = ssl._create_unverified_context()
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122 Safari/537.36"


def get_names(hp):
    try:
        req = urllib.request.Request(f"http://{hp}/playlist.m3u", headers={"User-Agent": UA})
        txt = urllib.request.urlopen(req, timeout=9, context=CTX).read().decode("utf-8", "replace")
        names = re.findall(r"#EXTINF[^,]*,(.*)", txt)
        return hp, [n.strip() for n in names if n.strip()]
    except Exception:
        return hp, None


def main():
    d = json.load(open(os.path.join(HERE, "tools", "harvest.json"), encoding="utf-8"))
    hosts = sorted({c["host"] for v in d["by_sid"].values() for c in v})
    out = {}
    with ThreadPoolExecutor(max_workers=14) as ex:
        for hp, names in ex.map(get_names, hosts):
            if names is not None:
                out[hp] = names
    json.dump(out, open(os.path.join(HERE, "tools", "panel_lists.json"), "w", encoding="utf-8"),
              ensure_ascii=False)
    print(f"listas cacheadas: {len(out)}/{len(hosts)} paneles")


if __name__ == "__main__":
    main()
