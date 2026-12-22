import json,sys
sys.stdout.reconfigure(encoding="utf-8")
d=json.load(open("tools/recon_result.json",encoding="utf-8"))
print("total hosts:",len(d))
for k,v in sorted(d.items()):
    print(f"{k:24s} tcp={str(v['tcp_ms']):5s} dead={v['dead']} soft={v['soft']} paths={' '.join(v['subjects'])}")
