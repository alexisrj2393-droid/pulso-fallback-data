#!/usr/bin/env python3
"""Clasificacion de paneles por pais (marcadores EXCLUSIVOS de Argentina, por CATEGORIA).

Tres niveles:
  AR_CORE    : host en Argentina y trae canales AR exclusivos.
  AR_PACKAGE : host en el exterior pero su grilla trae el paquete argentino
               (Telefe + El Trece + El Nueve / TyC / Deportv / provinciales...).
  OTHER      : no hay evidencia de paquete argentino (paneles de PE/CO/CL/MX/PY/GT...).

Los canales panregionales (Discovery, HBO, CNN, ESPN generico, Claro Sports, Antena 3,
América TV Peru, etc.) NO son marcador: estan en todos los paneles de LatAm.
Salida: tools/panel_country.json
"""
from __future__ import annotations
import json, os, re, sys, unicodedata, urllib.request

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_W = re.compile(r"[^a-z0-9+ ]+")

def norm_raw(s):
    s = unicodedata.normalize("NFD", s or "")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    return " " + re.sub(r"\s+", " ", _W.sub(" ", s)).strip() + " "

# --- marcadores argentinos EXCLUSIVOS, agrupados por categoria (se cuenta 1 por categoria) ---
AR_CATS = {
    "telefe":     [r"\btelefe\b"],
    "trece":      [r"\bel trece\b", r"\beltrece\b"],
    "nueve":      [r"\bel nueve\b", r"\belnueve\b", r"\bcanal 9\b.*\b(norte|litoral|rio cuarto|salta|mar del plata|neuquen|bahia|resistencia|misiones)\b"],
    "tvpublica":  [r"\btv publica\b", r"\bcanal 7\b.*\b(buenos aires|argentina)\b", r"\bcanal 7 hd\b"],
    "c5n":        [r"\bc5n\b"],
    "canal26":    [r"\bcanal 26\b(?!.*(chichicasteca|guatemala|honduras))"],
    "cronica":    [r"\bcronica\b"],
    "a24":        [r"\ba24\b"],
    "lnmas":      [r"\bln\+", r"\bla nacion\b"],
    "nettv":      [r"\bnet tv\b"],
    "america":    [r"\bamerica tv\b(?!.*\b(py|paraguay|peru|republica|usa)\b)"],
    "deportv":    [r"\bdeportv\b", r"\bdeporte tv\b"],
    "tyc":        [r"\btyc sports\b", r"\btyc sport\b", r"\btyc\b"],
    "argentinissima": [r"\bargentinissima\b"],
    "pakapaka":   [r"\bpakapaka\b", r"\bpaka paka\b"],
    "cinear":     [r"\bcine ar\b", r"\bcine ar\b"],
    "volver":     [r"\bvolver\b"],
    "caras":      [r"\bcaras tv\b", r"\bcaras hd\b"],
    "telemax":    [r"\btelemax\b"],
    "ciudad":     [r"\bcanal de la ciudad\b", r"\bciudad magazine\b"],
    "metro":      [r"\bmetro hd\b", r"\bmetropolitana\b"],
    "provincias": [r"\b10 cordoba\b", r"\b12 misiones\b", r"\b13 corrientes\b", r"\b11 salta\b", r"\bmar del plata\b",
                   r"\b10 tucuman\b", r"\btucuman\b", r"\b13 rio cuarto\b", r"\brio cuarto\b", r"\bsanta fe\b",
                   r"\bneuquen\b", r"\bbahia blanca\b", r"\brosario\b", r"\bsan juan\b", r"\bentre rios\b",
                   r"\bchaco\b", r"\bformosa\b", r"\bjujuy\b", r"\bsantiago del estero\b", r"\bcatamarca\b",
                   r"\bla rioja\b", r"\bsan luis\b", r"\bmisiones\b", r"\bcorrientes\b", r"\b9 litoral\b",
                   r"\b9 norte\b", r"\b6 neuquen\b", r"\b8 genesis\b", r"\bsalta\b.*\b(canal|tv|9|11)\b"],
    "periodicos": [r"\bip noticias\b", r"\bel destape\b", r"\binfobae\b", r"\bperfil\b", r"\bambito\b", r"\bminuto uno\b"],
    "futbol_arg": [r"\btyc sports internacional\b", r"\bfox sports premium\b", r"\blpf\b", r"\bliga profesional\b"],
    "radios_ar":  [r"\bla 100\b", r"\bradio mitre\b", r"\bradio 10\b", r"\bcontinental\b", r"\bdel plata\b", r"\blos 40\b"],
    "otros_ar":   [r"\bquiero musica\b", r"\bquiero\b", r"\btecnopolis\b", r"\bincaa\b", r"\bcine argentino\b", r"\btv publica\b"],
}
AR_CATS = {k: [re.compile(p) for p in v] for k, v in AR_CATS.items()}

# marcadores de otros paises (por categoria) -> solo informativo / desempate
FO_CATS = {
    "co": [r"\bcaracol\b", r"\bran\b", r"\brcn\b", r"\bcanal institucional\b", r"\bcanal uno\b", r"\bsenal colombia\b"],
    "cl": [r"\bchv\b", r"\btvn\b", r"\bmega\b", r"\bchilevision\b", r"\bbio bio\b", r"\bcanal 13 chile\b", r"\bucv\b"],
    "pe": [r"\btv peru\b", r"\blatina\b", r"\bpanamericana\b", r"\batv\b", r"\batv sur\b", r"\bgol peru\b", r"\bmovistar deportes\b", r"\bamerica television\b"],
    "mx": [r"\bazteca\b", r"\blas estrellas\b", r"\btelevisa\b", r"\btelemundo\b", r"\bunivision\b", r"\bimagen television\b"],
    "py": [r"\btelefuturo\b", r"\bsnt\b", r"\bparavision\b", r"\bred uno\b", r"\bamerica tv py\b", r"\bc9n\b", r"\btelefuturo\b"],
    "bo": [r"\bbolivision\b", r"\bunitel\b", r"\batb\b", r"\bred uno\b"],
    "ec": [r"\becuavisa\b", r"\btc television\b", r"\brts\b", r"\bteleamazonas\b", r"\becuador tv\b"],
    "ve": [r"\bvenevision\b", r"\bteleven\b", r"\btves\b", r"\bvtv\b"],
    "uy": [r"\bsaeta\b", r"\bteledoce\b", r"\bcarve\b", r"\bcanal 10 uruguay\b"],
    "cr_gt_hn_sv": [r"\brepretel\b", r"\bsinart\b", r"\bcanal 11 gua\b", r"\bcanal 7 gt\b", r"\bcanal 3 gt\b", r"\bcanal 11 hon\b", r"\bcanal 10 esa\b", r"\btelecadena\b", r"\btdt\b"],
    "us": [r"\btelemundo\b", r"\bunivision\b", r"\bgalavision\b"],
}
FO_CATS = {k: [re.compile(p) for p in v] for k, v in FO_CATS.items()}


def geoip(ips):
    geo = {}
    for i in range(0, len(ips), 100):
        try:
            req = urllib.request.Request("http://ip-api.com/batch?fields=query,country,countryCode,isp",
                                         data=json.dumps(ips[i:i+100]).encode(),
                                         headers={"Content-Type": "application/json"})
            for r in json.loads(urllib.request.urlopen(req, timeout=15).read()):
                geo[r.get("query")] = {"cc": r.get("countryCode"), "country": r.get("country"), "isp": r.get("isp")}
        except Exception as e:
            print("geo err", e)
    return geo


def main():
    lists = json.load(open(os.path.join(HERE, "tools", "panel_lists.json"), encoding="utf-8"))
    d = json.load(open(os.path.join(HERE, "tools", "harvest.json"), encoding="utf-8"))
    hosts = sorted({c["host"] for v in d["by_sid"].values() for c in v if c["host"] in lists})
    geo = geoip(sorted({hp.split(":")[0] for hp in hosts}))

    out = {}
    rows = []
    for hp in hosts:
        raw = [norm_raw(n) for n in lists[hp]]
        ar_cats = sorted({k for k, pats in AR_CATS.items() for r in raw if any(p.search(r) for p in pats)})
        fo_cats = sorted({k for k, pats in FO_CATS.items() for r in raw if any(p.search(r) for p in pats)})
        cc = (geo.get(hp.split(":")[0]) or {}).get("cc") or "?"
        ar_n, fo_n = len(ar_cats), len(fo_cats)
        if cc == "AR" and ar_n >= 2:
            tier = "AR_CORE"
        elif ar_n >= 3:
            tier = "AR_PACKAGE"
        elif cc == "AR" or ar_n == 2:
            tier = "AR_WEAK"
        else:
            tier = "OTHER"
        rec = {"tier": tier, "ar_cats": ar_cats, "fo_cats": fo_cats, "ar_n": ar_n, "fo_n": fo_n,
               "cc": cc, "geo": geo.get(hp.split(":")[0])}
        out[hp] = rec
        rows.append((tier, hp, ar_n, fo_n, cc, ar_cats, fo_cats))

    json.dump(out, open(os.path.join(HERE, "tools", "panel_country.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    order = {"AR_CORE": 0, "AR_PACKAGE": 1, "AR_WEAK": 2, "OTHER": 3}
    rows.sort(key=lambda r: (order[r[0]], -r[2]))
    from collections import Counter
    print("tiers:", dict(Counter(r[0] for r in rows)), "\n")
    for tier, hp, ar_n, fo_n, cc, ar_cats, fo_cats in rows:
        if tier == "OTHER":
            continue
        print(f"{tier:10s} {hp:24s} geo={cc:2s} AR[{ar_n:2d}]={','.join(ar_cats)[:58]:58s} FO[{fo_n:2d}]={','.join(fo_cats)[:20]}")

    # --- cuanto aporta cada tier a los canales criticos ---
    print("\n=== alts por canal y tier ===")
    crit = sorted(d["by_sid"])
    for sid in crit:
        cnt = Counter()
        for c in d["by_sid"][sid]:
            cnt[out.get(c["host"], {}).get("tier", "?")] += 1
        print(f"  {sid:44s} " + " ".join(f"{k}={cnt.get(k,0)}" for k in ("AR_CORE", "AR_PACKAGE", "AR_WEAK", "OTHER")))


if __name__ == "__main__":
    main()
