import sys,subprocess,os
sys.path.insert(0, r"D:\pulso-fallback-data\tools")
import verify_frames as vf
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122 Safari/537.36"
shots={
 "now_espnpremium_arcore":"http://200.219.40.1:8000/play/a078/index.m3u8",
 "now_espnpremium_old_181.232.188.21":"http://181.232.188.21:8282/play/a05e/index.m3u8",
 "now_espnpremium_old_181.224.255.210":"http://181.224.255.210:8001/play/a0pt/index.m3u8",
 "now_espnpremium_old_205.235.6.29":"http://205.235.6.29:8000/play/a0wl/index.m3u8?hls",
 "now_espn_old_181.224.255.210":"http://181.224.255.210:8001/play/a0sd/index.m3u8",
 "now_espn3_arcore":"http://200.219.40.1:8000/play/a05b/index.m3u8",
 "now_espn3_167.249.29.104":"http://167.249.29.104:8000/play/a09a/index.m3u8",
 "now_dsports_old_45.186.254.75":"http://45.186.254.75:8000/play/a0en/index.m3u8",
}
from concurrent.futures import ThreadPoolExecutor
def grab(it):
    n,u=it; out=f"tools/shots/{n}.png"
    subprocess.run([vf.FF,"-hide_banner","-loglevel","error","-user_agent",UA,"-i",u,"-t","12","-vf","fps=1/3,scale=480:270","-frames:v","1","-y",out],timeout=40,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    return n, os.path.exists(out) and os.path.getsize(out)>2000
with ThreadPoolExecutor(max_workers=8) as ex:
    for n,ok in ex.map(grab,shots.items()): print(n,ok)
