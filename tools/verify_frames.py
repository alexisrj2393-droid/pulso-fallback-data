#!/usr/bin/env python3
"""Verificacion de CONTENIDO por frames (AR vs otro pais).

Ancla (ground truth AR) = fuentes del fallback_sports.json vigente, ya validadas
(las que transmitieron River-Belgrano con grafica LPF y vinieron de listas argentinas).

Para cada canal critico:
  1. captura ~40s de cada ancla y de los candidatos AR_CORE / AR_PACKAGE (top por score)
     EN LA MISMA VENTANA DE TIEMPO (concurrencia), 1 fps, 48x27 gris.
  2. compara todos los pares (cand, ancla) por correlacion de Pearson y MAD.
  3. mismo feed (aunque haya delay de decenas de segundos) -> corr alta.
     otro pais -> corr baja.

Salida: tools/verify.json
"""
from __future__ import annotations
import json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
try:
    import imageio_ffmpeg
    FF = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FF = "ffmpeg"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122 Safari/537.36"
W, H = 48, 27
FS = W * H
SECS = 40
CAP_CANDS = 6
CAP_ANCHORS = 3


def capture(url, headers, secs=SECS):
    cmd = [FF, "-hide_banner", "-loglevel", "error", "-user_agent", UA]
    if headers:
        hdr = "".join(f"{k}: {v}\r\n" for k, v in headers.items() if k.lower() != "user-agent")
        if hdr:
            cmd += ["-headers", hdr]
    cmd += ["-i", url, "-t", str(secs), "-vf", f"fps=1,scale={W}:{H},format=gray",
            "-f", "rawvideo", "pipe:1"]
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=secs + 25)
        data = p.stdout or b""
    except Exception:
        data = b""
    n = len(data) // FS
    frames = []
    for i in range(n):
        f = data[i * FS:(i + 1) * FS]
        if not f: continue
        if f == b"\x00" * FS: continue
        # descartar frames planos (negro / barra de color)
        mn, mx = min(f), max(f)
        if mx - mn < 12: continue
        frames.append(f)
    return frames


def stats(f):
    mean = sum(f) / FS
    var = sum((x - mean) ** 2 for x in f) / FS
    return mean, var ** 0.5


def corr_mad(a, b):
    n = FS
    sa = sum(a); sb = sum(b)
    ma = sa / n; mb = sb / n
    num = 0.0; da = 0.0; db = 0.0; mad = 0.0
    for x, y in zip(a, b):
        dx = x - ma; dy = y - mb
        num += dx * dy; da += dx * dx; db += dy * dy
        mad += abs(x - y)
    den = (da * db) ** 0.5
    return (num / den if den > 1e-9 else 0.0), mad / n


def best_match(cand_frames, ref_frames):
    """mejor corr (y su MAD) entre cualquier par de frames"""
    best_c, best_m = -1.0, 999.0
    for cf in cand_frames:
        for rf in ref_frames:
            c, m = corr_mad(cf, rf)
            if c > best_c:
                best_c, best_m = c, m
    # medir tambien cuantos frames del candidato tienen un gemelo cercano (sostenido)
    near = 0
    for cf in cand_frames:
        if any(corr_mad(cf, rf)[0] >= 0.93 for rf in ref_frames):
            near += 1
    return round(best_c, 4), round(best_m, 2), near


def main():
    print("ffmpeg:", FF)
    old = json.load(open(os.path.join(HERE, "fallback_sports.json"), encoding="utf-8"))
    harvest = json.load(open(os.path.join(HERE, "tools", "harvest.json"), encoding="utf-8"))
    pc = json.load(open(os.path.join(HERE, "tools", "panel_country.json"), encoding="utf-8"))
    scored_p = os.path.join(HERE, "tools", "scored.json")
    scored = json.load(open(scored_p, encoding="utf-8"))["by_sid"] if os.path.exists(scored_p) else {}

    out = {}
    t0 = time.time()
    sids = sorted(set(harvest["by_sid"]) | set(old["channels"]))
    for sid in sids:
        # ANCLA: si hay paneles AR_CORE para este canal, mandan ellos (verificados a ojo:
        # ESPN AR = programacion argentina). Si no, se usa el fallback vigente como respaldo.
        ar_core_urls = [c["url"] for c in harvest["by_sid"].get(sid, [])
                        if pc.get(c["host"], {}).get("tier") == "AR_CORE"][:CAP_ANCHORS]
        old_urls = [a["url"] for a in old["channels"].get(sid, {}).get("alt_sources", [])][:CAP_ANCHORS]
        anchors = ar_core_urls if ar_core_urls else old_urls
        anchor_src = "AR_CORE" if ar_core_urls else "fallback_vigente"
        # candidatos: AR_CORE + AR_PACKAGE, ordenados por score desc
        cands = []
        scmap = {m["url"]: m.get("score") or 0 for m in scored.get(sid, [])}
        for c in harvest["by_sid"].get(sid, []):
            tier = pc.get(c["host"], {}).get("tier", "?")
            if tier in ("AR_CORE", "AR_PACKAGE"):
                cands.append({"url": c["url"], "host": c["host"], "tier": tier,
                              "headers": c.get("headers"), "score": scmap.get(c["url"], 0)})
        cands.sort(key=lambda x: (-x["score"], x["tier"] != "AR_CORE"))
        cands = cands[:8]
        if not anchors or not cands:
            print(f"[{sid}] sin anclas ({len(anchors)}) o candidatos ({len(cands)}) -> salteo")
            out[sid] = {"anchors": [], "anchor_src": anchor_src, "cands": [], "note": "sin_anclas_o_cands"}
            continue

        print(f"\n=== {sid}  (anclas={len(anchors)} [{anchor_src}], cands={len(cands)}) ===")
        urls = [("A", a, None) for a in anchors] + [("C", c["url"], c.get("headers")) for c in cands]

        def run(item):
            kind, url, hd = item
            return item, capture(url, hd or {})

        frames = {}
        with ThreadPoolExecutor(max_workers=len(urls)) as ex:
            for (kind, url, _h), fr in ex.map(run, urls):
                frames[url] = fr
        ref = [f for u in anchors for f in frames.get(u, [])]
        print(f"  frames ancla: {len(ref)}")
        rec = {"anchors": [], "anchor_src": anchor_src, "cands": []}
        for a in anchors:
            rec["anchors"].append({"url": a, "frames": len(frames.get(a, []))})
        for c in cands:
            cf = frames.get(c["url"], [])
            if not cf:
                rec["cands"].append({**c, "frames": 0, "corr": None, "mad": None, "near": 0, "match": False})
                continue
            corr, mad, near = best_match(cf, ref) if ref else (-1, 999, 0)
            match = corr >= 0.93 and mad <= 18 and near >= 2
            rec["cands"].append({**c, "frames": len(cf), "corr": corr, "mad": mad, "near": near, "match": match})
            print(f"  {'OK ' if match else 'NO '} corr={corr:.3f} mad={mad:5.1f} near={near:2d}/{len(cf):2d} "
                  f"prio={c['tier']:10s} s={c['score']:4.1f} {c['url'][:58]}")
        out[sid] = rec

    json.dump({"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "by_sid": out},
              open(os.path.join(HERE, "tools", "verify.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\nlisto en {time.time()-t0:.0f}s -> tools/verify.json")


if __name__ == "__main__":
    main()
