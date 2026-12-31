"""청약 전용 배포 (Sub.yml · 평일 11:00): 전체 배포(약 40분) 없이 청약 메뉴와 주간변동률 자료만 새로 만들어 몇 분 만에 올림.

    python tools/ui_fast.py fetch            # (Sub.yml) 저장본 받기 → ui_snap/
    python tools/sub_fast.py                 # 청약홈 새로 받기 → 청약 목록·상세·지도 · push.json 관심 청약 · 주간변동률 → 저장본에 덮음 · 저장본 다시 올림
    python tools/ui_fast.py render cfsite --local   # 저장본으로 사이트 그리기 → wrangler 배포

- 입력값(시도별 실거래 요약·단지 연결·주변 시세 격자)은 마지막 전체 배포가 남긴 ui_snap/sub_rec.pkl (national.py · UI_SNAP=1)
  → 주변 시세·단지 연결은 마지막 전체 배포 기준, 청약 일정·경쟁률·새 공고는 지금 기준
- 바뀌는 파일: sub/*.json · sub.html(시도별 단지 수) · push.json(관심 청약 알림) · weekly.json
- 그대로인 것: 홈 화면 청약 숫자 · 검색 목록 · 다른 메뉴의 분양 정보 → 다음 전체 배포 때
환경변수: MOLIT_API_KEY(청약홈) · KAKAO_API_KEY(새 단지 주변정보) · REB_API_KEY(주간변동률) · STORE_DIR · R2_*
"""
import json
import os
import pickle
import shutil
import sys
import tarfile
import time
from datetime import datetime

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "tools"))
SNAP = "ui_snap"
STORE = os.environ.get("STORE_DIR", "store")
OUT = "subsite"


def sub_part(now):
    p = os.path.join(SNAP, "sub_rec.pkl")
    if not os.path.exists(p):
        print("⏭ 청약: 저장본에 입력값(sub_rec.pkl)이 없음 — 다음 전체 배포가 끝나면 생김")
        return False
    import Dashboard as D
    import applyhome
    import complex as CX
    import notice as NT
    import subscr
    with open(p, "rb") as f:
        R = pickle.load(f)
    for k, v in R["cx"].items():
        setattr(CX, k, v)
    CX.NEAR_R = R["near_r"]
    ap = os.path.join(STORE, "applyhome.json")
    if os.path.exists(ap):   # 오늘 이미 받았어도 지금 다시 받기 (오전에 새로 올라온 공고·경쟁률)
        with open(ap, encoding="utf-8") as f:
            st = json.load(f)
        st["date"] = "19700101"
        with open(ap, "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False, separators=(",", ":"))
    houses = applyhome.load(ap, D.MOLIT_API_KEY, now)
    if not houses:
        print("⚠️ 청약홈 분양정보를 못 받음 — 청약은 그대로 둠")
        return False
    try:
        applyhome.past_cmp(os.path.join(STORE, "cmp_past.json"), D.MOLIT_API_KEY, houses, now)
    except Exception as e:
        print(f"⚠️ 지난 청약 경쟁률 건너뜀: {str(e)[:150]}")
    notices = NT.load(os.path.join(STORE, "notice.json"))
    pre = R["pre_pages"] | set(R["pre_moved"])
    sidos = []
    for r in R["recs"]:
        sd, sdir, memo = r["sd"], r["sdir"], r["ci"]
        nsub = subscr.build(OUT, STORE, sd, sdir, r["sale"], houses, now, R["alias"], R["apt_pages"], notices,
                            lambda t, m=memo: m.get(subscr.ci_key(t), (0, "")), skip=pre, moved=R["pre_moved"],
                            pre_by=r["pre_by"], pre_pages=R["pre_pages"], skip_names=r["skip_names"])
        if nsub[1]:
            sidos.append(["전남광주" if sd["short"] == "광주전남" else sd["short"], sdir, nsub[0]])
    subscr.write_map(OUT, pre)
    cf = os.path.join(SNAP, "cfsite")
    n = 0
    for fn in os.listdir(os.path.join(OUT, "sub")):
        shutil.copy2(os.path.join(OUT, "sub", fn), os.path.join(cf, "sub", fn))
        n += 1
    pj = os.path.join(cf, "push.json")   # 관심 청약 일정 알림 (알림 서버가 08시 이후 읽음 — 다음 날 것부터 반영)
    if os.path.exists(pj):
        with open(pj, encoding="utf-8") as f:
            push = json.load(f)
        push["subs"] = subscr.EV
        with open(pj, "w", encoding="utf-8") as f:
            json.dump(push, f, ensure_ascii=False, separators=(",", ":"))
    pp = os.path.join(SNAP, "pages.pkl")   # sub.html: 시도별 청약 단지 수
    with open(pp, "rb") as f:
        pages = pickle.load(f)
    hit = 0
    for i, (rel, name, blob) in enumerate(pages):
        if name == "sub.html":
            ctx = pickle.loads(blob)
            ctx.update(sidos=sidos, today=now.strftime("%Y%m%d"))
            pages[i] = (rel, name, pickle.dumps(ctx, protocol=pickle.HIGHEST_PROTOCOL))
            hit += 1
    with open(pp, "wb") as f:
        pickle.dump(pages, f, protocol=pickle.HIGHEST_PROTOCOL)
    print(f"🏗️ 청약: 시도 {len(sidos)}곳 · 단지 {sum(x[2] for x in sidos):,}곳 · 파일 {n}개 · 청약 화면 {hit}개")
    return True


def weekly_part(now):
    import weekly
    if not weekly.KEY:
        print("⏭ 주간변동률: REB_API_KEY 없음")
        return False
    os.makedirs(OUT, exist_ok=True)
    if not weekly.build(OUT, STORE, now):
        return False
    shutil.copy2(os.path.join(OUT, "weekly.json"), os.path.join(SNAP, "cfsite", "weekly.json"))
    return True


def main():
    import Dashboard as D
    now = datetime.now(D.KST)
    if not os.path.isdir(os.path.join(SNAP, "cfsite")):
        sys.exit("저장본(ui_snap)이 없음 — 먼저 받기")
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(os.path.join(OUT, "sub"), exist_ok=True)
    t0 = time.time()
    a = sub_part(now) if os.environ.get("SUB_SKIP") != "1" else False
    t1 = time.time()
    b = weekly_part(now)
    print(f"⏱ 청약 {t1 - t0:.0f}초 · 주간변동률 {time.time() - t1:.0f}초")
    if not (a or b):
        open("SKIP_DEPLOY", "w").close()
        print("바뀐 것 없음 — 배포 안 함")
        return
    tp = SNAP + ".tar"   # 저장본 다시 올림: 화면 빠른 배포(UI.yml)가 이 내용을 옛것으로 되돌리지 않게
    with tarfile.open(tp, "w") as t:
        t.add(SNAP, arcname=SNAP)
    if os.environ.get("R2_ACCESS_KEY_ID"):
        from ui_fast import bucket
        s3, bk, k = bucket()
        s3.upload_file(tp, bk, k)
        print(f"☁️ 저장본 다시 올림 ({os.path.getsize(tp) / 1e6:.0f}MB)")


if __name__ == "__main__":
    main()
