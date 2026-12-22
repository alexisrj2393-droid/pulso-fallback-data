#!/usr/bin/env python3
"""
Generador de fallback_sports.json para Pulso TV.

Baja listas M3U comunitarias auto-auditadas (se renuevan solas), extrae el Pack Fútbol
argentino, mapea cada entrada al stableId real del catálogo de Pulso (tabla de alias curada),
cata cada URL (descarta muertas), deduplica, ordena por prioridad y emite el JSON que la app
consume por failover.

Corre en GitHub Actions (cron) o local. Solo stdlib.
"""
from __future__ import annotations
import json, os, re, ssl, sys, time, unicodedata, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fallback_sports.json")

# Medidor de calidad (resolución/bitrate/vivo/latencia/DRM): se reusa el MISMO que el scoring manual,
# así el pool queda ordenado por lo que realmente se ve, no por la posición en la lista comunitaria.
sys.path.insert(0, os.path.join(HERE, "tools"))
from score_sources import score_one  # noqa: E402

# ctx_insecure: solo para catar streams (muchos restreamers tienen certs rotos).
ctx_insecure = ssl.create_default_context(); ctx_insecure.check_hostname = False; ctx_insecure.verify_mode = ssl.CERT_NONE
# ctx_verify: para bajar las listas-fuente (GitHub raw tiene cert válido). Evita MITM que inyecte URLs.
ctx_verify = ssl.create_default_context()
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"

# ---------------------------------------------------------------- fuentes (prioridad base menor = antes)
LISTS = [
    ("jorgebcn", "https://raw.githubusercontent.com/jorgebcn2023/Iptv-argentina-espana/main/playlist.m3u", 100),
    ("jorgebcn-full", "https://raw.githubusercontent.com/jorgebcn2023/Iptv-argentina-espana/main/playlist-full.m3u", 150),
    ("martinez-flow", "https://raw.githubusercontent.com/martinez-x25/Listas-Premium-XD/main/Flow.m3u", 200),
    ("okmaxx", "https://raw.githubusercontent.com/okmaxx/Argentina-IPTV/main/playlist/argentina_completa.m3u", 300),
    # iptv-org: repo gigante auto-actualizado, senal abierta / CDN oficial-ish (mas estable que restreamers).
    # Aporta fuentes duraderas para los NO-premium (ESPN/TyC/DSports/DeporTV). Los premium no estan aca (son pagos).
    ("iptv-org", "https://iptv-org.github.io/iptv/countries/ar.m3u", 250),
    # Listas AR de deportes sumadas tras evaluar cobertura del Pack (tools/eval_lists.py): muy densas en
    # canales AR. Pasan igual por el filtro de calidad+país en el scoring; sus hosts alimentan la cosecha.
    ("kewsito-deportes", "https://raw.githubusercontent.com/Kewsito/lista-deportes-argentina/main/lista.m3u8", 120),
    ("fabricio-iptv",    "https://raw.githubusercontent.com/FabricioFyA/IPTV-Playlist/main/playlist.m3u8", 180),
]

# ---------------------------------------------------------------- fuentes AR fijas (verificadas a mano)
# No siempre están en las listas comunitarias. Se inyectan SIEMPRE como candidatas y se miden igual que el
# resto: si están muertas o en baja calidad en el momento, el medidor las descarta/hunde solo. Son AR confirmadas.
PINNED = {
    "deporte de argentina/espn premium": [
        "http://200.219.40.1:8000/play/a078/index.m3u8",
        "http://190.7.19.206:8098/play/a0nx/index.m3u8",
    ],
}

# ---------------------------------------------------------------- normalización (idéntica a norm() de Pulso)
_NON_WORD = re.compile(r"[^a-z0-9+& ]"); _SPACES = re.compile(r"\s+")
_QUALITY = {"hd","fhd","uhd","sd","4k","1080p","720p","480p","1080","720","480","fps","h265","h264","hevc",
            "hq","backup","btv","op","op2","op3","opc","opcion","feed","alt","latin","america","latam",
            "ar","arg","argentina","tv","en","vivo","online","full","hls","canal","senal"}

def norm(s):
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    return _SPACES.sub(" ", _NON_WORD.sub(" ", s)).strip()

# Marcadores de "opción/backup" del MISMO canal: [Opc.2], (Opc.3), (Opción 1), (Feed ARG/PY).
# Se eliminan ANTES de normalizar para que "TNT Sports Premium[Opc.2]" -> "tnt sports premium"
# (un respaldo del mismo canal), y NO -> "tnt sports premium 2" (que no matchea nada y se perdía).
# Solo quita grupos entre [] o () que contengan opc/opción/feed: no toca "(Internacional)", "(Chile)", etc.
_MARKER = re.compile(r"[\[(]\s*(?:opc|opci[oó]n|feed)[^\])]*[\])]", re.I)

def strip_markers(name):
    return _MARKER.sub(" ", name or "")

def clean(name):
    return " ".join(t for t in norm(strip_markers(name)).split() if t and t not in _QUALITY)

# ---------------------------------------------------------------- tabla de alias → stableId real de prueba9
# include = formas limpias exactas. exclude_raw = substrings en el nombre CRUDO que descartan (otros países).
OTHER = ["🇺🇸","🇬🇧","🇲🇽","🇧🇷","🇨🇱","🇨🇴","🇵🇪","🇺🇾","🇵🇾","🇧🇴","uk","reino unido","usa","mexico","méxico",
         "brasil","brazil","chile","colombia","peru","perú","uruguay","paraguay","bolivia","españa","espana",
         "deportes","sur","cl |","us |","mx |","(cl)","(us)","(mx)","(uy)","(py)","(co)","(pe)"]

ALIASES = {
    "deporte de argentina/espn premium":      ({"espn premium"}, OTHER),
    # B2: sacado "tnt premium" (robaba el canal de películas "TNT Premium"). Solo variantes "sports".
    "deporte de argentina/tnt sports premium":({"tnt sports premium","tnt sports premiun"}, [x for x in OTHER if x not in ("sur",)]),
    # S4: sin dígitos sueltos en exclude (causaban falsos negativos por años/resolución). El match exacto de
    # clean ya separa "espn" de "espn 2" sin necesidad de excluir "2".."8".
    "deporte de argentina/espn":              ({"espn"}, OTHER + ["premium","news","extra"]),
    "deporte de argentina/espn 2":            ({"espn 2"}, OTHER),
    "deporte de argentina/espn 3":            ({"espn 3"}, OTHER),
    "deporte de argentina/espn 4":            ({"espn 4"}, OTHER),
    "deporte de argentina/fox sports":        ({"fox sports","fox sport"}, OTHER + ["premium"]),
    "deporte de argentina/fox sports 2":      ({"fox sports 2","fox sport 2"}, OTHER + ["premium"]),
    "deporte de argentina/fox sports 3":      ({"fox sports 3","fox sport 3"}, OTHER + ["premium"]),
    "deporte de argentina/tyc sports":        ({"tyc sports","tyc sport","tyc"}, ["internacional","fan","int"]),
    # S3: "deporte" (clean quita "tv", así "Deporte TV" -> "deporte"). "deporte tv" era código muerto.
    "deporte de argentina/deportv":           ({"deportv","deporte"}, []),
    "dsports/dsports":                        ({"dsports","dsport","directv sports","directv sport","dsports 1"}, ["2","+","plus","chile","colombia","peru"]),
    "dsports/dsports 2":                      ({"dsports 2","directv sports 2"}, ["chile","colombia"]),
    "dsports/dsports +":                      ({"dsports +","dsports plus","directv sports plus","dsports mas"}, []),
}

def match_stableid(name_raw):
    low = name_raw.lower()
    c = clean(name_raw)
    for sid, (inc, exc) in ALIASES.items():
        if any(e.lower() in low for e in exc):
            continue
        if c in inc:
            return sid
    return None

# ---------------------------------------------------------------- parser M3U
def fetch(url, timeout=30):
    # TLS verificado + 2 reintentos con backoff: un timeout puntual no debe perder la lista entera.
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    last = None
    for attempt in range(3):
        try:
            return urllib.request.urlopen(req, timeout=timeout, context=ctx_verify).read().decode("utf-8", "replace")
        except Exception as e:
            last = e
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
    raise last

def extinf_title(l):
    """Título de un #EXTINF = lo que sigue a la PRIMERA coma fuera de comillas (los atributos/UA pueden traer comas)."""
    inq = False
    for i, ch in enumerate(l):
        if ch == '"':
            inq = not inq
        elif ch == "," and not inq:
            return l[i + 1:].strip()
    return ""

def parse_m3u(text):
    out = []
    name = ""; headers = {}
    for raw in text.split("\n"):
        l = raw.strip()
        if not l: continue
        if l.startswith("#EXTINF"):
            name = extinf_title(l)
            headers = {}
        elif "user-agent" in l.lower() and "=" in l:
            headers["User-Agent"] = l.split("=", 1)[-1].strip()
        elif ("referer" in l.lower() or "referrer" in l.lower()) and "http" in l.lower():
            m = re.search(r"(https?://[^\s\"'|&]+)", l)
            if m: headers["Referer"] = m.group(1)
        elif l.startswith("#"):
            continue
        elif l.startswith("http"):
            url = l.split("|")[0].strip()
            h = dict(headers)
            # Headers pegados estilo ffmpeg/Kodi: url|User-Agent=..&Referer=..
            if "|" in l:
                extra = l.split("|", 1)[1]
                mua = re.search(r"user-agent=([^&|]+)", extra, re.I)
                if mua: h["User-Agent"] = mua.group(1).strip()
            mref = re.search(r"refer+er?=(https?://[^\s\"'|]+)", l, re.I)  # no cortar en & (referer con query)
            if mref: h["Referer"] = mref.group(1)
            out.append((name, url, h))
            name = ""; headers = {}
    return out

# ---------------------------------------------------------------- catador
def probe(url, headers, timeout=7):
    h = {"User-Agent": headers.get("User-Agent") or UA}
    if headers.get("Referer"): h["Referer"] = headers["Referer"]
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout, context=ctx_insecure) as r:
            if r.status != 200:
                return False
            ct = (r.headers.get("content-type") or "").lower()
            body = r.read(4096).decode("utf-8", "replace")
            b = body.lstrip(); bl = body.lower()
            # Rechazar landings de error / HTML (redirect a página de "offline")
            if any(x in bl for x in ("<html", "not found", "forbidden", "stream offline", "error 4", "error 5")):
                return False
            # HLS real: empieza con #EXTM3U y tiene variantes o segmentos
            if b.startswith("#EXTM3U") and ("#EXT-X-STREAM-INF" in body or "#EXTINF" in body or "#EXT-X-" in body):
                return True
            # DASH real
            if "<MPD" in body or "urn:mpeg:dash" in body or "dash+xml" in ct:
                return True
            return False
    except Exception:
        return False

# ---------------------------------------------------------------- build
def main():
    try: sys.stdout.reconfigure(encoding="utf-8")
    except Exception: pass

    candidates = []  # (sid, prio, url, headers)
    fetched_ok = 0
    for lname, lurl, base in LISTS:
        try:
            entries = parse_m3u(fetch(lurl))
            fetched_ok += 1
        except Exception as e:
            print(f"[WARN] {lname}: {e}", file=sys.stderr); continue
        n = 0
        for i, (name, url, h) in enumerate(entries):
            if not name: continue
            sid = match_stableid(name)
            if not sid or not url.startswith("http"): continue
            prio = base + i
            if url.startswith("https"): prio -= 5
            candidates.append((sid, prio, url, h)); n += 1
        print(f"{lname}: {n} del Pack")

    # fuentes COSECHADAS de paneles (harvest.json) filtradas por PAÍS (panel_country.json): solo paneles con
    # paquete argentino. Esto es lo que evita el "ESPN Colombia": un panel OTHER (colombiano/peruano/etc.) se
    # descarta ENTERO, así su "ESPN Premium" (que es el feed de otro país) nunca entra como alt de la AR.
    hp_path = os.path.join(HERE, "tools", "harvest.json")
    pc_path = os.path.join(HERE, "tools", "panel_country.json")
    AR_TIERS = {"AR_CORE", "AR_PACKAGE", "AR_WEAK"}
    if os.path.exists(hp_path):
        pc = json.load(open(pc_path, encoding="utf-8")) if os.path.exists(pc_path) else {}
        hv = json.load(open(hp_path, encoding="utf-8"))
        n_hv = 0; n_other = 0
        for sid, lst in hv.get("by_sid", {}).items():
            for c in lst:
                tier = pc.get(c.get("host", ""), {}).get("tier")
                # Con clasificación de país: solo paneles AR. Sin clasificación (pc vacío): pasa y se filtra luego.
                if pc and tier not in AR_TIERS:
                    n_other += 1; continue
                candidates.append((sid, 500, c["url"], c.get("headers") or {}))
                n_hv += 1
        print(f"harvest (paneles AR): +{n_hv} del Pack (descartados por país no-AR: {n_other})")

    # fuentes AR fijas: candidatas siempre (se miden igual que el resto)
    for sid, urls in PINNED.items():
        for j, u in enumerate(urls):
            candidates.append((sid, 1 + j, u, {}))
    if PINNED:
        print(f"pinned AR: {sum(len(v) for v in PINNED.values())} fuentes fijas")

    # dedup por url
    seen = set(); uniq = []
    for c in candidates:
        if c[2] in seen: continue
        seen.add(c[2]); uniq.append(c)
    print(f"\nMidiendo calidad de {len(uniq)} fuentes (resolución/bitrate/vivo)...")

    def _height(res):
        try: return int(str(res).split("x")[1])
        except Exception: return 0

    def _prio(m):
        # priority ESTABLE por tier de resolución (no fluctúa run-a-run como el score crudo).
        # Menor = se prueba antes. Resolución real primero; si no la declara, por bitrate medido.
        h = _height(m.get("resolution")); br = m.get("bitrate_kbps") or 0
        if h >= 1080 or (not h and br >= 4000): return 10
        if h >= 720  or (not h and br >= 2200): return 20
        if h >= 480  or (not h and br >= 1200): return 30
        if h >= 360: return 40
        return 50

    MIN_HEIGHT = 360  # por debajo no se ve en una TV
    def run(c):
        sid, _prio_old, url, h = c
        m = score_one({"sid": sid, "url": url, "headers": h or None})
        m["_headers"] = h
        return m
    scored = []
    # 12 workers: el medidor abre varias conexiones y espera el avance del vivo; no saturar la IP.
    with ThreadPoolExecutor(max_workers=12) as ex:
        for m in ex.map(run, uniq):
            if not m.get("ok"): continue
            if not m.get("live_advanced"): continue              # congelado: inútil para TV
            hgt = _height(m.get("resolution")); br = m.get("bitrate_kbps") or 0
            if hgt and hgt < MIN_HEIGHT and br < 1500: continue   # piso: ni se ve
            scored.append(m)
    print(f"Usables: {len(scored)}/{len(uniq)} (vivas, con imagen y calidad mínima)\n")

    # agrupar por stableId, ordenar por calidad (score desc), priority ESTABLE por tier de resolución, cap 8
    channels = {}
    for m in sorted(scored, key=lambda x: (-(x.get("score") or 0), x.get("tcp_ms") or 9999)):
        sid = m["sid"]
        d = channels.setdefault(sid, {"alt_sources": []})
        if len(d["alt_sources"]) >= 8: continue
        src = {"url": m["url"], "priority": _prio(m)}
        if m.get("_headers"): src["headers"] = m["_headers"]
        # metadatos de calidad para auditar el pool (la app ignora las keys que no conoce)
        if m.get("resolution"): src["resolution"] = m["resolution"]
        if m.get("bitrate_kbps"): src["bitrate_kbps"] = m["bitrate_kbps"]
        if m.get("best_vcodec"): src["vcodec"] = m["best_vcodec"]
        d["alt_sources"].append(src)
    # dentro de cada canal: por priority (tier); el sort es estable → a igual tier queda el orden score-desc
    for v in channels.values():
        v["alt_sources"].sort(key=lambda a: a["priority"])
    alive = scored  # compat con stats/resumen de abajo

    # --- Guards anti-desastre: NUNCA sobrescribir el JSON bueno con vacío/degradado ---
    if fetched_ok == 0 or not channels:
        print("[FATAL] 0 listas bajadas o 0 canales -> no escribo, conservo el anterior", file=sys.stderr)
        sys.exit(1)
    prev = None
    if os.path.exists(OUT):
        prev = json.load(open(OUT, encoding="utf-8"))
        prev_n = len(prev.get("channels", {}))
        if prev_n and len(channels) < prev_n * 0.5:
            print(f"[FATAL] caída brusca {prev_n}->{len(channels)} canales (>50%) -> no escribo", file=sys.stderr)
            sys.exit(1)
        # No reescribir si las FUENTES son idénticas (ignora metadatos volátiles: bitrate/resolución medidos
        # varían run-a-run). Evita un commit cada 3h cuando el pool real no cambió.
        def _sig(chs): return {s: [(a.get("url"), a.get("priority")) for a in v.get("alt_sources", [])]
                               for s, v in chs.items()}
        if _sig(prev.get("channels", {})) == _sig(channels):
            print("Sin cambios reales en las fuentes -> no reescribo")
            return

    out = {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generator_version": "1.0.0",
        "ttl_seconds": 10800,  # 3h, alineado al cron (antes 1800 incoherente)
        "sources_checked": len(uniq),
        "sources_valid": len(alive),
        "channels": channels,
    }
    # Escritura atómica: tmp + os.replace (si muere a mitad, el archivo viejo queda intacto).
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    os.replace(tmp, OUT)

    print("=== RESUMEN ===")
    for sid, d in sorted(channels.items()):
        print(f"  {sid}: {len(d['alt_sources'])} fuentes")
    print(f"\nCanales: {len(channels)}  Fuentes vivas: {len(alive)}  ->  {OUT}")

if __name__ == "__main__":
    main()
