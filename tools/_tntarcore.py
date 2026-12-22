import sys,subprocess,os,json,re,ssl,urllib.request
sys.path.insert(0, r"D:\pulso-fallback-data\tools")
import verify_frames as vf
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122 Safari/537.36"
CTX=ssl._create_unverified_context()
txt=urllib.request.urlopen(urllib.request.Request("http://200.219.40.1:8000/playlist.m3u",headers={"User-Agent":UA}),timeout=10,context=CTX).read().decode("utf-8","replace")
lines=txt.splitlines()
for i,l in enumerate(lines):
    if l.startswith("#EXTINF") and re.search(r"tnt sports", l, re.I):
        print("EXTINF:", l[:80]); print("URL:", lines[i+1])
        url=lines[i+1]
        out="tools/shots/tnt_arcore.png"
        subprocess.run([vf.FF,"-hide_banner","-loglevel","error","-user_agent",UA,"-i",url,"-t","12","-vf","fps=1/3,scale=480:270","-frames:v","1","-y",out],timeout=40,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        print("shot:", os.path.exists(out))
