#!/usr/bin/env python3
"""Evalúa listas M3U PÚBLICAS por COBERTURA del Pack (primer filtro, barato: solo baja y parsea).
Para cada lista: baja, parsea, mapea al stableId del Pack y cuenta cuántos canales aporta y en cuántos
hosts distintos. NO mide calidad ni escribe el fallback: eso lo hace build_fallback.py después.
Sirve para decidir qué listas vale la pena sumar a LISTS (las que aportan canales AR del Pack).
Solo stdlib, solo lectura."""
from __future__ import annotations
import os, sys
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import build_fallback as bf  # parse_m3u, fetch, match_stableid, LISTS

sys.stdout.reconfigure(encoding="utf-8")

# Candidatas PÚBLICAS a evaluar. Prefijo * = ya están en producción (referencia para comparar).
CANDIDATES = {
    "Kewsito/lista-deportes-ar":   "https://raw.githubusercontent.com/Kewsito/lista-deportes-argentina/main/lista.m3u8",
    "FabricioFyA/IPTV-Playlist":   "https://raw.githubusercontent.com/FabricioFyA/IPTV-Playlist/main/playlist.m3u8",
    "Free-TV/IPTV ar":             "https://raw.githubusercontent.com/Free-TV/IPTV/master/playlists/playlist_argentina.m3u8",
    "iptv-org sports":             "https://iptv-org.github.io/iptv/categories/sports.m3u",
    "Thecorrentino canales-ar":    "https://raw.githubusercontent.com/Thecorrentino/canales-argentina-10-03-2026/main/canales.m3u",
    "*jorgebcn (prod)":            "https://raw.githubusercontent.com/jorgebcn2023/Iptv-argentina-espana/main/playlist.m3u",
    "*jorgebcn-full (prod)":       "https://raw.githubusercontent.com/jorgebcn2023/Iptv-argentina-espana/main/playlist-full.m3u",
    "*martinez-flow (prod)":       "https://raw.githubusercontent.com/martinez-x25/Listas-Premium-XD/main/Flow.m3u",
    "*okmaxx (prod)":              "https://raw.githubusercontent.com/okmaxx/Argentina-IPTV/main/playlist/argentina_completa.m3u",
    "*iptv-org ar (prod)":         "https://iptv-org.github.io/iptv/countries/ar.m3u",
}


def host_of(u):
    try:
        return urlparse(u).hostname
    except Exception:
        return None


def evaluate(name, url):
    try:
        entries = bf.parse_m3u(bf.fetch(url))
    except Exception as e:
        return {"name": name, "error": f"{type(e).__name__}: {str(e)[:50]}"}
    pack = {}
    hosts = set()
    for nm, u, _h in entries:
        if not u.startswith("http"):
            continue
        sid = bf.match_stableid(nm)
        if sid:
            pack[sid] = pack.get(sid, 0) + 1
            hh = host_of(u)
            if hh:
                hosts.add(hh)
    return {"name": name, "total": len(entries), "pack_entries": sum(pack.values()),
            "pack_channels": len(pack), "hosts": len(hosts), "sids": sorted(pack)}


def main():
    rows = [evaluate(n, u) for n, u in CANDIDATES.items()]
    rows.sort(key=lambda r: (-(r.get("pack_channels") or 0), -(r.get("pack_entries") or 0)))
    print(f"\n{'lista':30s} {'total':>6s} {'Pack':>5s} {'canales':>8s} {'hosts':>6s}  canales del Pack")
    print("-" * 110)
    for r in rows:
        if r.get("error"):
            print(f"{r['name']:30s}  ERROR  {r['error']}")
            continue
        short = ",".join(s.split('/')[-1] for s in r['sids'])
        print(f"{r['name']:30s} {r['total']:6d} {r['pack_entries']:5d} {r['pack_channels']:8d} {r['hosts']:6d}  {short[:60]}")
    print("\n(* = ya en producción. Pack = entradas que mapean a un canal del Pack; canales = únicos.)")


if __name__ == "__main__":
    main()
