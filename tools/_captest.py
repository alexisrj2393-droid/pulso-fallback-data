import sys
sys.path.insert(0, r"D:\pulso-fallback-data\tools")
import verify_frames as vf
for u in ["http://200.219.40.1:8000/play/a078/index.m3u8", "http://181.232.188.21:8282/play/a05e/index.m3u8"]:
    fr = vf.capture(u, {}, secs=8)
    print(u[:55], "frames:", len(fr), "primer byte:", fr[0][:8] if fr else None)
