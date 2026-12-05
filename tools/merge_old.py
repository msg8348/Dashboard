"""PROBE 실행(옛 공고 수집)의 probe-out 결과를 tools/old_houses.json 으로 합쳐 지금 브랜치에 커밋.   python tools/merge_old.py <실행번호>"""
import glob
import json
import subprocess
import sys

run = sys.argv[1]
subprocess.run(["gh", "run", "download", run, "-n", "probe-out", "-D", "prev"], check=True)
rows = []
for f in sorted(glob.glob("prev/old_houses_*.json")):
    rows += json.load(open(f, encoding="utf-8"))
keep = [h for h in rows if any(t[2][-1:].isalpha() for t in h.get("types", []))]
json.dump(keep, open("tools/old_houses.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("전체", len(rows), "· 타입 글자 있는 공고", len(keep))
for k in ("해운대센트럴", "해운대 센트럴", "센텀비스타", "센텀 비스타", "레이카운티"):
    print(k, [(h["id"], h["name"], h["addr"][:20], [t[2] for t in h["types"]]) for h in keep if k in h["name"]][:3])
for c in (["git", "config", "user.name", "github-actions[bot]"], ["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"],
          ["git", "add", "tools/old_houses.json"], ["git", "commit", "-m", "옛 청약 공고 주택형 (2015~2019)"], ["git", "push"]):
    subprocess.run(c, check=True)
