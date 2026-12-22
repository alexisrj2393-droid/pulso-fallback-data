import json,sys
sys.path.insert(0, r"D:\pulso-fallback-data\tools")
import verify_frames as vf
refs=json.load(open("tools/ar_refs.json",encoding="utf-8"))
for sid,lst in refs.items():
    for e in lst:
        fr=vf.capture(e["url"], e.get("headers") or {}, secs=8)
        print(f"{sid:38s} {e['name'][:26]:26s} frames={len(fr):2d}  {e['url'][:60]}")
