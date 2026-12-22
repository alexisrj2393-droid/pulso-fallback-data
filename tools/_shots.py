import subprocess,sys,os,json
sys.path.insert(0, r"D:\pulso-fallback-data\tools")
import verify_frames as vf
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122 Safari/537.36"
os.makedirs("tools/shots",exist_ok=True)
shots = {
 "espn_anchor_181.224.255.210": "http://181.224.255.210:8001/play/a0sd/index.m3u8",
 "espn_arcore_200.219.40.1":    "http://200.219.40.1:8000/play/a05a/index.m3u8",
 "espn_arcore_190.7.19.206":    "http://190.7.19.206:8098/play/a0oz/index.m3u8",
 "espn_192.141.98.91_matched":  "http://192.141.98.91:8000/play/a1z3/index.m3u8",
 "espn2_anchor_181.119.185.32": "http://181.119.185.32:8000/play/a004/index.m3u8",
 "espn2_arcore_200.219.40.1":   "http://200.219.40.1:8000/play/a059/index.m3u8",
 "espn4_anchor_45.5.118.152":   "http://45.5.118.152:8000/play/a004/index.m3u8",
 "espn4_arcore_200.219.40.1":   "http://200.219.40.1:8000/play/a076/index.m3u8",
 "tyc_anchor_38.49.138.194":    "http://38.49.138.194:8000/play/a032/index.m3u8",
 "tyc_arcore_200.219.40.1":     "http://200.219.40.1:8000/play/a02s/index.m3u8",
 "tyc_192.141.98.91":           "http://192.141.98.91:8000/play/a1y9/index.m3u8",
 "tnt_iptvorg_ar":              "http://181.78.79.131:8000/play/a0q9/index.m3u8",
 "dsports_anchor_check":        "http://45.186.254.75:8000/play/a0en/index.m3u8",
 "dsports_arcore_190.7.19.206": "http://190.19.206:8098/play/a0qn/index.m3u8",
}
for name,url in shots.items():
    out=f"tools/shots/{name}.png"
    cmd=[vf.FF,"-hide_banner","-loglevel","error","-user_agent",UA,"-i",url,"-t","12","-vf","fps=1/3,scale=480:270","-frames:v","1","-y",out]
    try:
        subprocess.run(cmd,timeout=40,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    except Exception as e: pass
    print(name, "OK" if os.path.exists(out) and os.path.getsize(out)>2000 else "FAIL")
