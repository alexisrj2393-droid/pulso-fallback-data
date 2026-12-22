#!/usr/bin/env python3
"""Veta 1 - Cosecha de paneles Astra (Cesbo).

Los restreamers comunitarios corren Astra y todos exponen /playlist.m3u con el
catalogo COMPLETO del panel (nombre + url). Un solo GET por host = todos sus canales.
Aqui se juntan hosts (de las listas fuente + del fallback actual), se cosechan sus
playlists, se mapean al stableId real con match_stableid() y se cata liveness.

Salida: tools/harvest.json  {hosts:[...], by_sid:{sid:[{url,host,tcp_ms,headers}]}}
Solo stdlib, solo lectura."""
from __future__ import annotations
import json, os, re, socket, ssl, sys, time, urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import build_fallback as bf  # match_stableid, probe, parse_m3u, fetch, UA

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "tools", "harvest.json")
SEEDS = os.path.join(HERE, "tools", "panels_seed.txt")
CTX = bf.ctx_insecure
UA = bf.UA

PANEL_PATHS = ["/playlist.m3u", "/m3u", "/playlist", "/list.m3u", "/tv.m3u", "/canales.m3u"]


def norm_host(u):
    p = urlparse(u if "://" in u else "http://" + u)
    if not p.hostname:
        return None
    port = p.port or (443 if p.scheme == "https" else 80)
    return f"{p.hostname}:{port}"


def tcp_ping(hp, timeout=4):
    host, _, port = hp.partition(":")
    try:
        t0 = time.time()
        with socket.create_connection((host, int(port or 80)), timeout=timeout):
            return int((time.time() - t0) * 1000)
    except Exception:
        return None


def get(url, timeout=8, read=4 * 1024 * 1024):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return r.status, r.read(read)


def harvest_host(hp):
    """Devuelve (hp, [(sid,url,headers)], meta) o (hp, [], meta) si no es panel/cosechable."""
    tcp = tcp_ping(hp)
    meta = {"hostport": hp, "tcp_ms": tcp, "panel": False, "n_m3u": 0, "n_pack": 0}
    if tcp is None:
        meta["dead"] = True
        return hp, [], meta
    scheme = "https" if hp.endswith(":443") else "http"
    for path in PANEL_PATHS:
        try:
            st, body = get(f"{scheme}://{hp}{path}", timeout=8)
        except Exception:
            continue
        if st != 200:
            continue
        txt = body.decode("utf-8", "replace")
        if not txt.lstrip().startswith("#EXTM3U"):
            continue
        entries = bf.parse_m3u(txt)
        if not entries:
            continue
        meta["panel"] = True
        meta["n_m3u"] = len(entries)
        out = []
        seen = set()
        for name, url, h in entries:
            if not name or not url.startswith("http"):
                continue
            if url in seen:
                continue
            sid = bf.match_stableid(name)
            if not sid:
                continue
            seen.add(url)
            out.append((sid, url, h or {}))
        meta["n_pack"] = len(out)
        return hp, out, meta
    return hp, [], meta


def universe():
    hosts = set()
    # 1) hosts del fallback actual (los que sabemos vivos)
    try:
        d = json.load(open(os.path.join(HERE, "fallback_sports.json"), encoding="utf-8"))
        for v in d["channels"].values():
            for a in v["alt_sources"]:
                h = norm_host(a["url"])
                if h:
                    hosts.add(h)
    except Exception as e:
        print(f"[WARN] fallback json: {e}")
    # 2) TODAS las entradas de las listas fuente (no solo el Pack): inventario de paneles gratis
    for lname, lurl, _base in bf.LISTS:
        try:
            entries = bf.parse_m3u(bf.fetch(lurl))
        except Exception as e:
            print(f"[WARN] {lname}: {e}")
            continue
        before = len(hosts)
        for _n, url, _h in entries:
            h = norm_host(url)
            if h:
                hosts.add(h)
        print(f"  {lname}: {len(entries)} entradas -> +{len(hosts)-before} hosts nuevos")
    # 3) seeds manuales
    if os.path.exists(SEEDS):
        for line in open(SEEDS, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#"):
                h = norm_host(line)
                if h:
                    hosts.add(h)
    # descartar hosts de CDN gigantes/irrelevantes conocidos
    drop = re.compile(r"(googlevideo|akamai|cloudfront|fastly|amagi|\.github\.io|iptv-org)", re.I)
    hosts = {h for h in hosts if not drop.search(h)}
    return sorted(hosts)


def main():
    print("=== universo de hosts ===")
    hosts = universe()
    print(f"total: {len(hosts)}\n=== cosechando /playlist.m3u ===\n")
    t0 = time.time()
    results = []
    with ThreadPoolExecutor(max_workers=14) as ex:
        for i, r in enumerate(ex.map(harvest_host, hosts), 1):
            hp, cands, meta = r
            results.append(r)
            if meta.get("panel") and meta["n_pack"]:
                print(f"[{i}/{len(hosts)}] {hp:26s} tcp={meta['tcp_ms']} ms  m3u={meta['n_m3u']:5d}  pack={meta['n_pack']:3d}")
    print(f"\ncosecha en {time.time()-t0:.0f}s")

    by_sid = defaultdict(list)
    panels = [m for _h, _c, m in results if m.get("panel")]
    for hp, cands, meta in results:
        for sid, url, h in cands:
            by_sid[sid].append({"url": url, "host": hp, "tcp_ms": meta.get("tcp_ms"),
                                "headers": h or None})

    print("\n=== catando liveness de los alts cosechados ===")
    flat = [(sid, c) for sid, lst in by_sid.items() for c in lst]
    print(f"candidatos: {len(flat)}")

    def chk(item):
        sid, c = item
        return item, bf.probe(c["url"], c.get("headers") or {}, timeout=8)

    alive = defaultdict(list)
    with ThreadPoolExecutor(max_workers=15) as ex:
        for (sid, c), ok in ex.map(chk, flat):
            if ok:
                alive[sid].append(c)

    print("\n=== alts vivos por canal ===")
    for sid in sorted(alive):
        hosts_n = len({c["host"] for c in alive[sid]})
        print(f"  {sid:42s} {len(alive[sid]):3d} alts en {hosts_n} hosts")

    out = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "hosts_total": len(hosts),
        "hosts_panel": len(panels),
        "by_sid": {sid: alive[sid] for sid in sorted(alive)},
        "panels": sorted(panels, key=lambda m: -m["n_pack"]),
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    tot = sum(len(v) for v in alive.values())
    print(f"\nvivos: {tot} alts en {len(alive)} canales -> {OUT}")


if __name__ == "__main__":
    main()
