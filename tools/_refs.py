import json,sys
sys.stdout.reconfigure(encoding="utf-8")
st=json.load(open(r"C:\Users\Alexis\AppData\Local\Temp\claude\49768cb3e277b40a\56234037-0a86-44df-aa69-fa510f8521a7\scratchpad\catalog_stick.json",encoding="utf-8"))
print("keys:",list(st.keys()))
for c in st["channels"]:
    sc=c.get("source_category","")
    if "deporte de argentina" in sc.lower() and c.get("name","").lower() in ("espn premium","tnt sports premium","espn","espn 2","espn 3","espn 4","fox sports","fox sports 2","fox sports 3","tyc sports","deportv"):
        print(f'{c["name"]:22s} | {c.get("source_category")}')
        print("   url:", str(c.get("url"))[:110])
        print("   keys:", [k for k in c if k not in ("name","source_category","url")])
        if c.get("headers"): print("   headers:", c["headers"])
