#!/usr/bin/env python3
"""Recon de paneles: agrupa host:port de las fuentes vivas y hace fingerprint del software.

Objetivo: saber QUE corre en cada host (Flussonic / Xtream UI / nginx-estatico / etc.)
para decidir si se puede enumerar canales del mismo panel (Veta 1).
Solo stdlib. Solo lectura (GET)."""
from __future__ import annotations
import json, os, re, ssl, sys, socket, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
from urllib.parse import urlparse

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CTX = ssl._create_unverified_context()
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"

# rutas tipicas de fingerprint por software
PATHS = ["/", "/play/", "/get.php", "/player_api.php", "/playlist.m3u", "/panel/", "/status",
         "/stream/", "/live/", "/api/v1/status", "/stat", "/version"]


def http(url, timeout=6, method="GET", read=2048):
    req = urllib.request.Request(url, headers={"User-Agent": UA}, method=method)
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
            body = r.read(read) if read else b""
            return {"status": r.status, "ms": int((time.time() - t0) * 1000),
                    "server": r.headers.get("Server", ""), "ct": r.headers.get("Content-Type", ""),
                    "len": r.headers.get("Content-Length", ""), "body": body,
                    "redirect": r.geturl()}
    except urllib.error.HTTPError as e:
        return {"status": e.code, "ms": int((time.time() - t0) * 1000),
                "server": e.headers.get("Server", "") if e.headers else "",
                "ct": e.headers.get("Content-Type", "") if e.headers else "",
                "len": "", "body": b"", "redirect": ""}
    except Exception as e:
        return {"err": type(e).__name__, "ms": int((time.time() - t0) * 1000)}


def ping_tcp(host, port, timeout=4):
    try:
        t0 = time.time()
        with socket.create_connection((host, port), timeout=timeout):
            return int((time.time() - t0) * 1000)
    except Exception:
        return None


def fingerprint(hostport):
    host, _, port = hostport.partition(":")
    port = port or "80"
    out = {"hostport": hostport, "tcp_ms": ping_tcp(host, int(port)), "paths": {}}
    if out["tcp_ms"] is None:
        out["dead"] = True
        return out
    scheme = "https" if port in ("443", "8443") else "http"
    for p in PATHS:
        r = http(f"{scheme}://{hostport}{p}", timeout=5, read=1024)
        out["paths"][p] = r
    return out


def classify(f):
    """Heuristica por cabeceras/cuerpo."""
    names = set()
    subjects = []
    for p, r in f.get("paths", {}).items():
        s = (r.get("server") or "").lower()
        if "flussonic" in s: names.add("flussonic")
        if "xtream" in s: names.add("xtream")
        if "nginx" in s: names.add("nginx")
        if "apache" in s: names.add("apache")
        if "openresty" in s: names.add("openresty")
        if "softvelum" in s: names.add("flussonic")
        if "wowza" in s: names.add("wowza")
        if "ant-media" in s or "antmedia" in s: names.add("antmedia")
        try:
            b = (r.get("body") or b"").decode("utf-8", "replace").lower()
        except Exception:
            b = ""
        if "flussonic" in b: names.add("flussonic")
        if "xtream" in b or "xui" in b: names.add("xtream")
        if "nginx" in b: names.add("nginx")
        if "traccar" in b: names.add("traccar")
        if "/play/" in b and "m3u8" in b: names.add("hls-index")
        if r.get("status") == 200 and not b.strip(): names.add("empty-200")
        subjects.append(f"{p}:{r.get('status') or r.get('err')}")
    return sorted(names), subjects


def main():
    d = json.load(open(os.path.join(HERE, "fallback_sports.json"), encoding="utf-8"))
    urls = []
    for sid, v in d["channels"].items():
        for a in v["alt_sources"]:
            urls.append(a["url"])
    hosts = defaultdict(list)
    for u in urls:
        p = urlparse(u)
        if p.hostname:
            hosts[f"{p.hostname}:{p.port or (443 if p.scheme=='https' else 80)}"].append(u)
    print(f"hosts unicos: {len(hosts)}\n")

    with ThreadPoolExecutor(max_workers=12) as ex:
        results = list(ex.map(fingerprint, list(hosts)))
    for f in sorted(results, key=lambda x: x["hostport"]):
        hp = f["hostport"]
        print(f"=== {hp}  tcp={f.get('tcp_ms')}ms  urls={len(hosts[hp])}")
        if f.get("dead"):
            print("    MUERTO (tcp)"); continue
        names, subj = classify(f)
        print(f"    soft={names or '?'}")
        print(f"    {' '.join(subj)}")
        for p, r in f["paths"].items():
            if r.get("status") == 200 and (r.get("body") or b""):
                txt = (r["body"] or b"").decode("utf-8", "replace")[:180].replace("\n", " ")
                print(f"      [{p}] {r.get('ct','')[:30]} :: {txt}")
    json.dump({f["hostport"]: {"soft": classify(f)[0], "subjects": classify(f)[1],
                               "tcp_ms": f.get("tcp_ms"), "dead": f.get("dead", False)}
               for f in results},
              open(os.path.join(HERE, "tools", "recon_result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
