import json,sys,subprocess,os
sys.path.insert(0, r"D:\pulso-fallback-data\tools")
import verify_frames as vf
old=json.load(open("fallback_sports.json",encoding="utf-8"))
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122 Safari/537.36"
os.makedirs("tools/shots",exist_ok=True)
print("=== anchors actuales de TNT Sports Premium (fallback vigente) ===")
for a in old["channels"].get("deporte de argentina/tnt sports premium",{}).get("alt_sources",[]):
    print("  ",a["url"])
extra={
 "tnt_cand_167.249.29.104_a09h":"http://167.249.29.104:8000/play/a09h/index.m3u8",
 "tnt_cand_167.249.29.104_a09o":"http://167.249.29.104:8000/play/a09o/index.m3u8",
 "tnt_cand_192.141.98.91_a0of":"http://192.141.98.91:8000/play/a0of/index.m3u8",
 "tnt_cand_38.224.231.176_a02u":"http://38.224.231.176:8000/play/a02u/index.m3u8",
}
for name,url in extra.items():
    out=f"tools/shots/{name}.png"
    cmd=[vf.FF,"-hide_banner","-loglevel","error","-user_agent",UA,"-i",url,"-t","12","-vf","fps=1/3,scale=480:270","-frames:v","1","-y",out]
    try: subprocess.run(cmd,timeout=40,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    except Exception: pass
    print(name,"OK" if os.path.exists(out) and os.path.getsize(out)>2000 else "FAIL")
