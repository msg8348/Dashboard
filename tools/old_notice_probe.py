"""청약홈 옛 공고 상세 화면에서 단지명·주소·주택형 꺼내기 시험.   python tools/old_notice_probe.py 2019000300 2019000100"""
import re
import sys

import requests

s = requests.Session()
s.headers.update({"User-Agent": "Mozilla/5.0 (compatible; nextdoorprice-bot)"})
for hid in sys.argv[1:]:
    r = s.get("https://www.applyhome.co.kr/ai/aia/selectAPTLttotPblancDetail.do", params={"houseManageNo": hid, "pblancNo": hid}, timeout=60)
    print(f"\n### {hid} HTTP {r.status_code} 길이 {len(r.text)}")
    print("제목 태그:", re.findall(r"<(h[1-6]|caption|strong)[^>]*>\s*([^<]{2,60})<", r.text)[:8])
    pairs = re.findall(r"<th[^>]*>\s*([^<]{1,30}?)\s*</th>\s*<td[^>]*>([\s\S]{0,300}?)</td>", r.text)
    for k, v in pairs[:14]:
        print("  ", k, "=", " ".join(re.sub(r"<[^>]+>", " ", v).split())[:120])
    t = " ".join(re.sub(r"<[^>]+>", " ", re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", r.text)).split())
    print("본문 앞:", t[:700])
