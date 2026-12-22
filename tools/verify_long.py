#!/usr/bin/env python3
"""Verificacion de contenido con ventana LARGA (para restreamers con delay de minutos).

Uso: python verify_long.py <sid> [secs]
Ancla = alts AR_CORE del sid (verificados a ojo). Candidatos = top AR_PACKAGE + anchors viejos.
Captura 1 frame cada 2s durante <secs> y busca la mejor correlacion + offset (segundos).
Mismo feed con delay D -> corr alta en algun par (t_cand, t_ref).
Salida: tools/verify_long.json (merge por sid)
"""
from __future__ import annotations
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verify_frames as vf

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    sid = sys.argv[1]
    secs = int(sys.argv[2]) if len(sys.argv) > 2 else 150
    harvest = json.load(open(os.path.join(HERE, "tools", "harvest.json"), encoding="utf-8"))
    pc = json.load(open(os.path.join(HERE, "tools", "panel_country.json"), encoding="utf-8"))
    scored = json.load(open(os.path.join(HERE, "tools", "scored.json"), encoding="utf-8"))["by_sid"]
    scmap = {m["url"]: m.get("score") or 0 for m in scored.get(sid, [])}

    alts = harvest["by_sid"].get(sid, [])
    anchors = [c["url"] for c in alts if pc.get(c.get("host", ""), {}).get("tier") == "AR_CORE"][:2]
    cands = []
    for c in alts:
        t = pc.get(c.get("host", ""), {}).get("tier", "?")
        if t in ("AR_CORE", "AR_PACKAGE") and c["url"] not in anchors:
            cands.append((scmap.get(c["url"], 0), c["url"], c["host"], t))
    cands.sort(reverse=True)
    cands = cands[:10]
    # sumar anclas viejas del fallback vigente (para saber si son AR con delay)
    old = json.load(open(os.path.join(HERE, "fallback_sports.json"), encoding="utf-8"))
    for a in old["channels"].get(sid, {}).get("alt_sources", [])[:4]:
        if a["url"] not in anchors and all(a["url"] != c[1] for c in cands):
            cands.append((0, a["url"], "fallback_viejo", "OLD"))

    urls = [("A", a) for a in anchors] + [("C", c[1]) for c in cands]
    print(f"{sid}: {len(anchors)} anclas AR_CORE, {len(cands)} candidatos, ventana {secs}s ...")

    def run(it):
        kind, u = it
        fr = vf.capture(u, {}, secs=secs)
        # frames a 1fps; submuestrear a 0.5fps (1 de cada 2) para acelerar
        return u, fr[::2]

    frames = {}
    with ThreadPoolExecutor(max_workers=min(12, len(urls))) as ex:
        for u, fr in ex.map(run, urls):
            frames[u] = fr
    refs = [frames.get(a, []) for a in anchors]
    ref_flat = [(ai, fi, f) for ai, fr in enumerate(refs) for fi, f in enumerate(fr)]

    def cmp_frames(cf, rf):
        n = vf.FS
        a = cf; b = rf
        sa = sum(a); sb = sum(b)
        ma = sa / n; mb = sb / n
        num = 0.0; da = 0.0; db = 0.0
        for x, y in zip(a, b):
            dx = x - ma; dy = y - mb
            num += dx * dy; da += dx * dx; db += dy * dy
        den = (da * db) ** 0.5
        return num / den if den > 1e-9 else 0.0

    res = []
    for score, url, host, tier in cands:
        cf = frames.get(url, [])
        if not cf or not ref_flat:
            res.append({"url": url, "host": host, "tier": tier, "frames": len(cf), "corr": None, "offset_s": None, "match": False})
            print(f"  NO (sin frames) {host:22s} {url[-22:]}")
            continue
        best = (-1.0, 0, 0, 999.0)
        for ci, c in enumerate(cf):
            for ai, fi, r in ref_flat:
                co = cmp_frames(c, r)
                if co > best[0]:
                    # offset = (tiempo cand) - (tiempo ref) en segundos (2s por frame)
                    mad = sum(abs(x - y) for x, y in zip(c, r)) / vf.FS
                    best = (co, (ci - fi) * 2, ai, mad)
        corr, off, ai, mad = best
        # cuantos frames del cand tienen corr>=.93 con algun ref (mismo instante relativo)
        sustained = 0
        for ci, c in enumerate(cf):
            ok = False
            for ai, fi, r in ref_flat:
                if abs((ci - fi) * 2 - off) <= 4 and cmp_frames(c, r) >= 0.93:
                    ok = True; break
            if ok: sustained += 1
        match = corr >= 0.93 and sustained >= 2
        res.append({"url": url, "host": host, "tier": tier, "frames": len(cf), "corr": round(corr, 4),
                    "mad": round(mad, 2), "offset_s": off, "sustained": sustained, "match": match})
        print(f"  {'OK ' if match else 'NO '} corr={corr:.3f} mad={mad:5.1f} offset={off:+4d}s sust={sustained:3d}/{len(cf):3d} {tier:10s} {host:22s} {url[-22:]}")

    outp = os.path.join(HERE, "tools", "verify_long.json")
    all_ = json.load(open(outp, encoding="utf-8")) if os.path.exists(outp) else {}
    all_[sid] = {"secs": secs, "anchors": anchors, "cands": res}
    json.dump(all_, open(outp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("->", outp)


if __name__ == "__main__":
    main()
