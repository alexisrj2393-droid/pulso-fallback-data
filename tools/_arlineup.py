import json,sys,re
sys.stdout.reconfigure(encoding="utf-8")
st=json.load(open(r"C:\Users\Alexis\AppData\Local\Temp\claude\49768cb3e277b40a\56234037-0a86-44df-aa69-fa510f8521a7\scratchpad\catalog_stick.json",encoding="utf-8"))
lists=json.load(open("tools/panel_lists.json",encoding="utf-8"))
sys.path.insert(0, r"D:\pulso-fallback-data"); import build_fallback as bf
ar_core=set(lists["200.219.40.1:8000"])|set(lists["190.7.19.206:8098"])
print("=== canales de DEPORTE DE ARGENTINA en prueba9 ===")
for c in st["channels"]:
    if "deporte de argentina" in c.get("source_category","").lower():
        print(f"   {c['name']}")
print("\n=== TNT*/FOX*/ESPN*/DSports* en AR_CORE ===")
for n in sorted(ar_core):
    if re.search(r"tnt sports|tnt hd|fox|espn|dsport|dport|tyc|deportv|premium", n, re.I):
        print("   ", n)
print("\n=== como mapea match_stableid lo que hay en AR_CORE ===")
for n in sorted(ar_core):
    sid=bf.match_stableid(n)
    if sid: print(f"   {n:28s} -> {sid}")
