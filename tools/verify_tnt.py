#!/usr/bin/env python3
"""Verifica los 'TNT Sports' cosechados contra el ancla ARGENTINA (AR_CORE).

Argentina: 'TNT Sports' (= TNT Sports Premium en el catalogo de Pulso) -> Trofeo de Campeones, LPF.
Chile: 'TNT Sports Premium' / 'TNT Sports' -> Campeonato Nacional / Copa Chile.
Salida: tools/tnt_verify.json
"""
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import verify_frames as vf

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANCHORS = ["http://200.219.40.1:8000/play/a0bc/index.m3u8",
           "http://190.7.19.206:8098/play/a0pu/index.m3u8"]


def main():
    cands = json.load(open(os.path.join(HERE, "tools", "tntsports_scrape.json"), encoding="utf-8"))
    cands = [c for c in cands if c["url"] not in ANCHORS]
    print(f"candidatos TNT Sports: {len(cands)}")
    out = {"anchors": [], "cands": []}
    t0 = time.time()

    # anclas: capturar una vez por lote junto a los candidatos (misma ventana temporal)
    res = []
    batch = 8
    for k in range(0, len(cands), batch):
        chunk = cands[k:k + batch]
        items = [("A", a) for a in ANCHORS] + [("C", c["url"]) for c in chunk]
        frames = {}
        with ThreadPoolExecutor(max_workers=len(items)) as ex:
            def run(it):
                kind, u = it
                return u, vf.capture(u, {}, 40)
            for u, fr in ex.map(run, items):
                frames[u] = fr
        ref = [f for a in ANCHORS for f in frames.get(a, [])]
        print(f"  lote {k//batch+1}: frames ancla={len(ref)}")
        for c in chunk:
            cf = frames.get(c["url"], [])
            if not cf or not ref:
                res.append({**c, "frames": len(cf), "corr": None, "mad": None, "near": 0, "match": False})
                continue
            corr, mad, near = vf.best_match(cf, ref)
            match = corr >= 0.93 and mad <= 18 and near >= 2
            res.append({**c, "frames": len(cf), "corr": corr, "mad": mad, "near": near, "match": match})
            print(f"  {'OK ' if match else 'NO '} corr={corr:.3f} mad={mad:5.1f} near={near:2d}/{len(cf):2d} {c['tier']:10s} {c['host']:22s} {c['url'][-24:]}")

    out["cands"] = res
    json.dump(out, open(os.path.join(HERE, "tools", "tnt_verify.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    ok = [r for r in res if r["match"]]
    print(f"\nTNT AR confirmados: {len(ok)}/{len(res)}  ({time.time()-t0:.0f}s)")
    for r in ok:
        print("   ", r["host"], r["url"])


if __name__ == "__main__":
    main()
