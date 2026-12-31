"""화면 빠른 배포: 템플릿·JS·CSS 만 고쳤을 때 전체 빌드(약 70분) 없이 몇 분 만에 nextdoorprice.com 에 반영.

    python tools/ui_fast.py save site cfsite     # 전체 배포(Dashboard.yml) 끝에: 정적 사이트 + 페이지별 템플릿·넘긴 값 → R2(비공개)
    python tools/ui_fast.py render cfsite        # UI.yml: 저장본을 받아 지금 템플릿으로 다시 그림 → cfsite/ (그다음 wrangler 배포)
    python tools/ui_fast.py render cfsite --local   # 전체 배포 끝 따라잡기: 받지 않고 방금 save 한 ui_snap/ 사용
    python tools/ui_fast.py fetch                # 받기만 → ui_snap/ (청약 전용 배포 Sub.yml)

- 기록은 national.py 가 UI_SNAP=1 일 때 남김 (theme.install → ui_rec.pkl: 템플릿 이름 · 출력 md5 · 넘긴 값).
  save 가 site/ 의 html 과 md5 로 짝지어 '어느 파일이 어느 템플릿으로 그려졌는지' 를 앎. 짝이 안 맞는 파일은 그대로 둠.
- 다시 그리는 것: 템플릿으로 만든 정적 페이지 전부 (홈·시도·지역 목록·청약·예산·설정 …) + static/ 전부 + dark.css + av.txt.
- 다시 그리지 않는 것: 단지·분양권 페이지(apt.html · pre.html, R2 수만 개) — 다만 js·css 는 av.txt 로 새 버전을 받음.
  데이터(거래·시세)와 파이썬 코드가 바뀐 것은 전체 배포에서만 반영.
환경변수: R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY
"""
import hashlib
import os
import pickle
import shutil
import sys
import tarfile
import time

sys.path.insert(0, os.getcwd())
SNAP = "ui_snap"
KEY = "ui/snap.tar"


def bucket():
    import boto3
    from botocore.config import Config
    s3 = boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                      aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                      region_name="auto", config=Config(retries={"max_attempts": 5, "mode": "standard"}))
    try:   # 비공개 백업 버킷 (r2_backup.py 와 같은 곳) — 못 쓰면 데이터 버킷 안 추측할 수 없는 경로
        s3.head_bucket(Bucket="nextdoorprice-backup")
        return s3, "nextdoorprice-backup", KEY
    except Exception:
        sec = os.environ["R2_SECRET_ACCESS_KEY"]
        return s3, os.environ.get("R2_BUCKET", "nextdoorprice-data"), "bk-" + hashlib.sha256(("ui-v1|" + sec).encode()).hexdigest()[:32] + "/snap.tar"


def save(site, cf):
    if not os.path.exists("ui_rec.pkl"):
        sys.exit("ui_rec.pkl 없음 (national.py 를 UI_SNAP=1 로 돌려야 함) — 건너뜀")
    with open("ui_rec.pkl", "rb") as f:
        rec = pickle.load(f)
    by = {}
    for name, h, blob in rec:
        by.setdefault(h, (name, blob))
    pages, miss = [], 0
    for root, _, files in os.walk(cf):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            rel = os.path.relpath(os.path.join(root, fn), cf)
            with open(os.path.join(site, rel), "rb") as f:
                h = hashlib.md5(f.read()).hexdigest()
            if h in by:
                pages.append((rel, *by[h]))
            else:
                miss += 1
    shutil.rmtree(SNAP, ignore_errors=True)
    shutil.copytree(cf, os.path.join(SNAP, "cfsite"))
    with open(os.path.join(SNAP, "pages.pkl"), "wb") as f:
        pickle.dump(pages, f, protocol=pickle.HIGHEST_PROTOCOL)
    if os.path.exists("sub_rec.pkl"):   # 청약 전용 배포(tools/sub_fast.py) 입력값
        shutil.copy2("sub_rec.pkl", os.path.join(SNAP, "sub_rec.pkl"))
    tp = SNAP + ".tar"
    with tarfile.open(tp, "w") as t:
        t.add(SNAP, arcname=SNAP)
    print(f"🧩 화면 빠른 배포 저장본: 다시 그릴 수 있는 페이지 {len(pages):,}개 · 그대로 두는 html {miss:,}개 · {os.path.getsize(tp) / 1e6:.0f}MB")
    if os.environ.get("R2_ACCESS_KEY_ID"):
        s3, b, k = bucket()
        s3.upload_file(tp, b, k)
        print("☁️ 저장본 올림 (비공개 경로)")


def fetch():
    s3, b, k = bucket()
    try:
        s3.download_file(b, k, SNAP + ".tar")
    except Exception as e:
        sys.exit(f"저장본을 받을 수 없음 ({type(e).__name__}) — 전체 배포가 한 번 끝나야 생김")
    shutil.rmtree(SNAP, ignore_errors=True)
    with tarfile.open(SNAP + ".tar") as t:
        t.extractall(".", filter="data") if hasattr(tarfile, "data_filter") else t.extractall(".")


def render(cf, local):
    if not local:
        s3, b, k = bucket()
        try:
            s3.download_file(b, k, SNAP + ".tar")
        except Exception as e:
            sys.exit(f"저장본을 받을 수 없음 ({type(e).__name__}) — 전체 배포가 한 번 끝나야 생김")
        shutil.rmtree(SNAP, ignore_errors=True)
        with tarfile.open(SNAP + ".tar") as t:
            t.extractall(".", filter="data") if hasattr(tarfile, "data_filter") else t.extractall(".")
    with open(os.path.join(SNAP, "pages.pkl"), "rb") as f:
        pages = pickle.load(f)
    if os.path.abspath(cf) != os.path.abspath(os.path.join(SNAP, "cfsite")):
        shutil.rmtree(cf, ignore_errors=True)
        shutil.copytree(os.path.join(SNAP, "cfsite"), cf)

    import theme
    from jinja2 import Environment, FileSystemLoader
    t0 = time.time()
    theme.build()   # dark.css — 버전(AV) 계산보다 먼저 (national.py 와 같은 순서)
    import Dashboard as D
    av = D.asset_ver()
    env = Environment(loader=FileSystemLoader("templates"), autoescape=True)
    env.globals["AV"] = av
    theme.install(env, av)
    for fn in os.listdir("static"):   # national.py 가 static/ 을 사이트 맨 위에 그대로 복사하는 것과 같게
        p = os.path.join("static", fn)
        if os.path.isfile(p):
            shutil.copy2(p, os.path.join(cf, fn))
    with open(os.path.join(cf, "av.txt")) as f:
        old = f.read().strip()
    with open(os.path.join(cf, "av.txt"), "w") as f:
        f.write(av)
    done, ch, bad = 0, 0, []
    for rel, name, blob in pages:
        try:
            html = env.get_template(name).render(pickle.loads(blob))
        except Exception as e:
            bad.append(f"{name}: {type(e).__name__}")   # 파일 경로는 기록에 남기지 않음 (운영 센터 숨은 주소가 섞일 수 있음 · 실행 기록은 공개)
            continue
        p = os.path.join(cf, rel)
        with open(p, encoding="utf-8") as f:
            if f.read() != html:
                ch += 1
        with open(p, "w", encoding="utf-8") as f:
            f.write(html)
        done += 1
    print(f"🎨 다시 그림 {done:,}개 (바뀜 {ch:,}개) · js·css 버전 {old} → {av} · {time.time() - t0:.0f}초")
    for b in bad[:20]:
        print("⚠️ 못 그림:", b)
    if bad and len(bad) > max(5, len(pages) // 20):
        sys.exit(f"못 그린 페이지가 많음 ({len(bad)}개) — 배포 안 함 (전체 배포로)")


if __name__ == "__main__":
    if sys.argv[1] == "save":
        save(sys.argv[2], sys.argv[3])
    elif sys.argv[1] == "fetch":   # 받기만 (청약 전용 배포 tools/sub_fast.py 가 고친 뒤 render --local)
        fetch()
    else:
        render(sys.argv[2], "--local" in sys.argv)
