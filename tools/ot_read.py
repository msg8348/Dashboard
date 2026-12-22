"""새벽 공개 시각 측정 결과 보기 (Probe.yml 용) — 알림 서버 /opentime 을 읽어 날짜별로 출력."""
import json
import urllib.request

d = json.load(urllib.request.urlopen("https://nextdoorprice-push.newreds22.workers.dev/opentime", timeout=20))
print("측정 켜짐" if d.get("on") else "⚠️ 국토부 키 없음")
for day, r in (d.get("days") or {}).items():
    print(f"\n{day}  →  {'🔔 공개 ' + r['hit'] + ' (UTC+9)' if r.get('hit') else '💤 04:45 까지 공개 없음'}")
    for c in r.get("chk", []):
        print(f"  {c['at']}  " + " · ".join(f"{k} {v}" for k, v in sorted(c['n'].items())) + (f"  변화 {c['diff']}" if c.get('diff') else "") + (f"  오류 {c['err']}" if c.get('err') else ""))
