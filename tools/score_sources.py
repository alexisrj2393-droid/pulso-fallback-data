#!/usr/bin/env python3
"""Veta 3 - Scoring real de fuentes de fallback.

Para cada URL mide y puntua:
  * red      : TCP connect + TTFB del manifest (menos = mejor)
  * calidad  : RESOLUTION y BANDWIDTH del master (ABR real), o bitrate medido del segmento
  * abr      : cuantas variantes ofrece (un ABR sano aguanta mejor la red de cada cliente)
  * vivo     : el media-playlist AVANZA entre dos muestras (detecta streams congelados)
  * drm      : #EXT-X-KEY con license-server -> NO sirve al modelo AltSource de la app (se descarta)
  * video    : el segmento es video real (tamano/bytes), no audio-only ni basura

Salida: tools/scored.json con score 0-100 y priority lista para el generador
(menor priority = se intenta antes).

Solo stdlib, solo lectura."""
from __future__ import annotations
import json, os, re, socket, ssl, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlparse

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "tools", "scored.json")
CTX = ssl._create_unverified_context()
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"

MAX_SEG_READ = 4 * 1024 * 1024

# Backstop anti-cuelgue: un restreamer que acepta la conexión pero no manda datos puede clavar un worker
# para siempre (el timeout de urllib a veces no alcanza). setdefaulttimeout cae sobre CUALQUIER operación
# de socket del proceso (connect/read), así una fuente patológica se descarta en vez de frenar todo el build.
# Es global: como build_fallback.py y harvest importan este módulo, los cubre a todos.
socket.setdefaulttimeout(20)


def tcp_ms(url, timeout=5):
    p = urlparse(url)
    host = p.hostname
    port = p.port or (443 if p.scheme == "https" else 80)
    try:
        t0 = time.time()
        with socket.create_connection((host, port), timeout=timeout):
            return int((time.time() - t0) * 1000)
    except Exception:
        return None


def http_get(url, headers=None, timeout=8, read=None, method="GET"):
    h = {"User-Agent": UA}
    h.update(headers or {})
    req = urllib.request.Request(url, headers=h, method=method)
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        ttfb = int((time.time() - t0) * 1000)
        ct = (r.headers.get("Content-Type") or "").lower()
        if read:
            body = r.read(read)
        else:
            body = r.read()
        return {"status": r.status, "ttfb": ttfb, "ct": ct, "len": len(body), "body": body}


def parse_master(txt):
    """Devuelve (variantes, drm_uri). variantes = [(bandwidth, resolution, codecs, uri)]"""
    variants = []
    drm = None
    lines = [l.strip() for l in txt.splitlines() if l.strip()]
    for i, l in enumerate(lines):
        if l.startswith("#EXT-X-KEY"):
            m = re.search(r'METHOD=([A-Z0-9-]+)', l, re.I)
            meth = (m.group(1).upper() if m else "")
            if meth and meth != "NONE":
                uri = re.search(r'URI="([^"]+)"', l)
                drm = {"method": meth, "uri": uri.group(1) if uri else None}
        if l.startswith("#EXT-X-STREAM-INF"):
            bw = re.search(r'BANDWIDTH=(\d+)', l)
            res = re.search(r'RESOLUTION=(\d+x\d+)', l)
            cod = re.search(r'CODECS="([^"]+)"', l)
            uri = lines[i + 1] if i + 1 < len(lines) and not lines[i + 1].startswith("#") else None
            if uri:
                variants.append({"bandwidth": int(bw.group(1)) if bw else 0,
                                 "resolution": res.group(1) if res else "",
                                 "codecs": cod.group(1) if cod else "",
                                 "uri": uri})
    return variants, drm


def parse_media(txt):
    seq = None
    target = None
    segs = []      # [(uri, dur_s)]
    dur = None
    for l in txt.splitlines():
        l = l.strip()
        if l.startswith("#EXT-X-MEDIA-SEQUENCE:"):
            try: seq = int(l.split(":", 1)[1])
            except Exception: pass
        elif l.startswith("#EXT-X-TARGETDURATION:"):
            try: target = float(l.split(":", 1)[1])
            except Exception: pass
        elif l.startswith("#EXTINF:"):
            try: dur = float(l.split(":", 1)[1].split(",")[0])
            except Exception: dur = None
        elif l and not l.startswith("#"):
            segs.append((l, dur))
            dur = None
    return {"seq": seq, "target": target, "segs": segs}


def _vcodec(c):
    """Clasifica el codec de video de un CODECS="..." de HLS. '' = no declarado (normalmente AVC)."""
    c = (c or "").lower()
    if "hvc1" in c or "hev1" in c or "hevc" in c or "h265" in c: return "hevc"
    if "av01" in c: return "av1"
    if "vp09" in c or "vp9" in c: return "vp9"
    if "avc1" in c or "avc3" in c or "h264" in c or "avc" in c: return "avc"
    return ""


def score_one(item):
    """item = {"sid","url","headers"?}. Devuelve dict con metricas + score."""
    sid = item["sid"]; url = item["url"]; hdr = item.get("headers") or {}
    m = {"sid": sid, "url": url, "ok": False, "reasons": []}
    def bad(r):
        m["reasons"].append(r); return m

    m["tcp_ms"] = tcp_ms(url)
    if m["tcp_ms"] is None:
        return bad("tcp_fail")
    if m["tcp_ms"] > 1500:
        m["penalty_slow_tcp"] = 10

    try:
        r = http_get(url, hdr, timeout=9)
    except Exception as e:
        return bad(f"manifest_{type(e).__name__}")
    if r["status"] != 200:
        return bad(f"manifest_http_{r['status']}")
    txt = r["body"].decode("utf-8", "replace")
    if not txt.lstrip().startswith("#EXTM3U"):
        return bad("not_m3u8")
    m["ttfb_ms"] = r["ttfb"]

    is_master = "#EXT-X-STREAM-INF" in txt
    variants, drm = parse_master(txt)
    if drm:
        m["drm"] = drm
        return bad("drm")           # la app no puede abrir premium DRM por AltSource
    if is_master and variants:
        variants.sort(key=lambda v: v["bandwidth"], reverse=True)
        m["variants"] = len(variants)
        best = variants[0]
        m["bandwidth_kbps"] = best["bandwidth"] // 1000
        m["resolution"] = best["resolution"]
        m["codecs"] = best["codecs"]
        # Codec-awareness (contrato con la app): el TV Box modesto decodifica AVC/H.264 por HARDWARE;
        # HEVC/AV1/VP9 cae a software y se traba. Interesa que exista un escalón <=720p en AVC.
        def _vh(v):
            try: return int((v.get("resolution") or "").split("x")[1])
            except Exception: return 0
        known = [x for x in (_vcodec(v.get("codecs")) for v in variants) if x]
        m["best_vcodec"] = _vcodec(best["codecs"])
        m["has_hw_720"] = any(_vh(v) <= 720 and _vcodec(v.get("codecs")) in ("avc", "") for v in variants)
        m["all_hevc"] = bool(known) and all(x in ("hevc", "av1", "vp9") for x in known)
        media_url = urljoin(url, best["uri"])
    else:
        m["variants"] = 1
        m["best_vcodec"] = ""     # media playlist directa: codec no declarado (normalmente AVC) -> no penalizar
        m["has_hw_720"] = True
        m["all_hevc"] = False
        media_url = url

    # media playlist: ventana + avance (vivo real)
    try:
        r2 = http_get(media_url, hdr, timeout=9)
        txt2 = r2["body"].decode("utf-8", "replace")
    except Exception as e:
        return bad(f"media_{type(e).__name__}")
    p1 = parse_media(txt2)
    if not p1["segs"]:
        return bad("no_segments")
    m["segs_window"] = len(p1["segs"])
    m["target_dur"] = p1["target"]

    # velocidad real: bajar el ultimo segmento (el mas fresco)
    seg_uri, seg_dur = p1["segs"][-1]
    seg_url = urljoin(media_url, seg_uri)
    if seg_url.startswith("https") and re.search(r"keys\.php|license", seg_url, re.I):
        return bad("drm_segment")
    try:
        t0 = time.time()
        r3 = http_get(seg_url, hdr, timeout=10, read=MAX_SEG_READ)
        dt = max(0.001, time.time() - t0)
        dl_kbps = int((r3["len"] * 8) / dt / 1000)          # velocidad de la red
        true_kbps = int((r3["len"] * 8) / (seg_dur or 4.0) / 1000)  # bitrate del stream
        m["dl_kbps"] = dl_kbps
        m["seg_bytes"] = r3["len"]
        m["seg_dur"] = seg_dur
        m["bitrate_kbps"] = max(m.get("bandwidth_kbps", 0), true_kbps)
        if r3["len"] < 20_000:
            m["reasons"].append("segment_tiny")
    except Exception as e:
        m["reasons"].append(f"segment_{type(e).__name__}")
        m["dl_kbps"] = 0

    # avance del vivo (espera target_dur, refetch)
    wait = min(8.0, max(3.0, (p1["target"] or 4.0) * 1.2))
    time.sleep(wait)
    try:
        r4 = http_get(media_url, hdr, timeout=9)
        p2 = parse_media(r4["body"].decode("utf-8", "replace"))
        advanced = (p2["seq"] is not None and p1["seq"] is not None and p2["seq"] > p1["seq"]) \
                   or (p1["segs"] and p2["segs"] and p1["segs"][-1] != p2["segs"][-1])
        m["live_advanced"] = bool(advanced)
    except Exception:
        m["live_advanced"] = False

    # ---------------- score 0-100 ----------------
    s = 0.0
    res = m.get("resolution", "")
    br = m.get("bitrate_kbps") or 0
    # calidad de imagen: el box modesto tope 720p, así que 720 es el sweet spot y 1080 NO se sobre-premia
    # (la tele lo escala igual y 1080 pesa más al decodificar).
    if "1280x720" in res or "720" in res: s += 26
    elif "1920x1080" in res or "1080" in res: s += 24
    elif "854x480" in res or "640x360" in res or "480" in res: s += 14
    else: s += 8 if res else 5   # sin RESOLUTION declarada: no penalizar de muerte
    # bitrate real del stream (max 25): 3000 kbps = 25
    s += min(25, br / 120)
    # velocidad de descarga del segmento (max 10): 1500 kbps de bajada = 10
    s += min(10, (m.get("dl_kbps") or 0) / 1500)
    # latencia (max 20)  tcp+ttfb
    lat = (m.get("tcp_ms") or 2000) + (m.get("ttfb_ms") or 2000)
    s += max(0, 20 - lat / 60)    # 1200ms combinados = 0
    # vivo (15) - critico
    if m.get("live_advanced"): s += 15
    else: s -= 25                 # congelado: peor que lento
    # ABR (10)
    s += min(10, (m.get("variants") or 1) * 4)
    # codec vs hardware del box (contrato con la app): premiar escalón AVC<=720p; penalizar HEVC/AV1-only,
    # que en el TV Box modesto cae a decodificación por software y produce el "buffering eterno".
    if m.get("has_hw_720"): s += 8
    if m.get("all_hevc"): s -= 20
    elif m.get("best_vcodec") in ("hevc", "av1", "vp9") and not m.get("has_hw_720"): s -= 12
    if m.get("penalty_slow_tcp"): s -= m["penalty_slow_tcp"]
    if "segment_tiny" in m["reasons"]: s -= 10
    if not m.get("bitrate_kbps"): s -= 15

    m["score"] = round(max(0.0, min(100.0, s)), 1)
    m["ok"] = True
    return m


def main():
    # junta candidatos: harvest.json (paneles) + fallback_sports.json (listas)
    items = []
    seen = set()
    hp = os.path.join(HERE, "tools", "harvest.json")
    if os.path.exists(hp):
        d = json.load(open(hp, encoding="utf-8"))
        pc_p = os.path.join(HERE, "tools", "panel_country.json")
        pc = json.load(open(pc_p, encoding="utf-8")) if os.path.exists(pc_p) else {}
        skipped = 0
        for sid, lst in d.get("by_sid", {}).items():
            for c in lst:
                if c["url"] in seen: continue
                # si hay clasificacion de paneles: no perder tiempo midiendo paneles sin paquete AR
                if pc and pc.get(c.get("host", ""), {}).get("tier") == "OTHER":
                    skipped += 1; continue
                seen.add(c["url"])
                items.append({"sid": sid, "url": c["url"], "headers": c.get("headers")})
        print(f"harvest.json: {len(items)} alts de paneles (descartados OTHER: {skipped})")
    fp = os.path.join(HERE, "fallback_sports.json")
    if os.path.exists(fp):
        d = json.load(open(fp, encoding="utf-8"))
        n0 = len(items)
        for sid, v in d["channels"].items():
            for a in v["alt_sources"]:
                if a["url"] in seen: continue
                seen.add(a["url"])
                items.append({"sid": sid, "url": a["url"], "headers": a.get("headers")})
        print(f"fallback_sports.json: +{len(items)-n0} alts")
    if not items:
        print("[FATAL] no hay candidatos", file=sys.stderr); sys.exit(1)

    print(f"\nmidiendo {len(items)} fuentes (puede tardar: cada una ~10s por la prueba de vivo)...\n")
    scored = []
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=16) as ex:
        for i, m in enumerate(ex.map(score_one, items), 1):
            scored.append(m)
            tag = "OK " if m["ok"] else "BAD"
            sc = m.get("score")
            print(f"[{i}/{len(items)}] {tag} {str(sc):>5} {m['sid'][:34]:34s} "
                  f"{m.get('resolution') or '-':>9s} {str(m.get('bitrate_kbps') or '-'):>5s}k "
                  f"live={m.get('live_advanced')} {','.join(m['reasons'])}")
    print(f"\nmedido en {time.time()-t0:.0f}s")

    by = {}
    for m in scored:
        by.setdefault(m["sid"], []).append(m)
    for sid, lst in by.items():
        lst.sort(key=lambda x: (-(x.get("score") or 0), x.get("tcp_ms") or 9999))

    alive = {sid: [m for m in lst if m["ok"]] for sid, lst in by.items()}
    json.dump({"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "by_sid": {sid: [{"url": m["url"], "score": m["score"],
                                 "resolution": m.get("resolution"),
                                 "bitrate_kbps": m.get("bitrate_kbps"),
                                 "tcp_ms": m.get("tcp_ms"), "ttfb_ms": m.get("ttfb_ms"),
                                 "variants": m.get("variants"),
                                 "live_advanced": m.get("live_advanced"),
                                 "headers": m.get("headers")} for m in lst if m["ok"]]
                          for sid, lst in alive.items()}},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("\n=== TOP fuentes por canal (Pack) ===")
    for sid in sorted(alive):
        lst = alive[sid][:6]
        if not lst: continue
        print(f"  {sid}")
        for m in lst:
            print(f"     {m['score']:5.1f}  {m.get('resolution') or '-':>9s} {str(m.get('bitrate_kbps') or '-'):>5s}k "
                  f"live={str(m.get('live_advanced')):5s} {m['url'][:62]}")
    print(f"\n-> {OUT}")


if __name__ == "__main__":
    main()
