"""supply.kosis_load 실제 응답 요약 (키 출력 없음)"""
import json, os, sys, tempfile
from datetime import datetime
sys.path.insert(0, ".")
import supply
d = tempfile.mkdtemp()
ks = supply.kosis_load(d, os.environ.get("KOSIS_API_KEY", ""), datetime.now())
for s, v in (ks.get("u") or {}).items():
    print("U-names", s, sorted(v)[:40])
    t = v.get("계", {})
    print("U", s, len(v), "gu", list(v)[:8], "months", len(t), min(t, default=""), max(t, default=""), t.get(max(t, default=""), ""))
print("POP", ks.get("pym"), ks.get("pop"))
for s, v in (ks.get("gpop") or {}).items():
    print("GPOP", s, list(v.items())[:12])
print("size", os.path.getsize(os.path.join(d, "kosis.json")))
