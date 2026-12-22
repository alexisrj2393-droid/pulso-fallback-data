import sys,subprocess,os
sys.path.insert(0, r"D:\pulso-fallback-data\tools")
import verify_frames as vf
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122 Safari/537.36"
for name,url in {"tnt_confirmed_179.60.224.196":"http://179.60.224.196:8000/play/a0fd/index.m3u8"}.items():
    out=f"tools/shots/{name}.png"
    subprocess.run([vf.FF,"-hide_banner","-loglevel","error","-user_agent",UA,"-i",url,"-t","12","-vf","fps=1/3,scale=480:270","-frames:v","1","-y",out],timeout=40,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    print(name, os.path.exists(out))
