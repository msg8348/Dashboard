"""배포 전 스크립트 문법 검사 — 문법 오류가 하나라도 있으면 실패(exit 1) 해서 Pages 배포를 막음.
python tools/js_check.py [site]
- site/*.js (search.js 등 모든 페이지가 같이 쓰는 파일)
- site/*.html 안의 <script> (각 하위 폴더는 첫 페이지 하나만 — 같은 틀이라)
node --check 로 문법만 봄 (실행하지 않음)."""
import glob
import os
import re
import subprocess
import sys
import tempfile

SITE = sys.argv[1] if len(sys.argv) > 1 else "site"
SCRIPT = re.compile(r"<script\b([^>]*)>([\s\S]*?)</script>", re.I)


def check(path):
    r = subprocess.run(["node", "--check", path], capture_output=True, text=True)
    return r.returncode == 0, (r.stderr or r.stdout).strip()


def main():
    files = sorted(glob.glob(os.path.join(SITE, "*.js")))
    pages = sorted(glob.glob(os.path.join(SITE, "*.html")))
    for d in sorted(glob.glob(os.path.join(SITE, "*/"))):
        first = sorted(glob.glob(os.path.join(d, "*.html")))[:1]
        pages += first
    bad, n = [], 0
    with tempfile.TemporaryDirectory() as tmp:
        for f in files:
            n += 1
            ok, err = check(f)
            if not ok:
                bad.append((f, err))
        for p in pages:
            with open(p, encoding="utf-8", errors="replace") as fh:
                html = fh.read()
            for i, m in enumerate(SCRIPT.finditer(html)):
                attrs, body = m.group(1), m.group(2)
                if re.search(r"\bsrc\s*=", attrs, re.I) or not body.strip():
                    continue
                t = re.search(r"type\s*=\s*[\"']?([^\"'\s>]+)", attrs, re.I)
                t = t.group(1).lower() if t else "text/javascript"
                if t not in ("text/javascript", "module", "application/javascript"):
                    continue
                tf = os.path.join(tmp, f"s{n}.{'mjs' if t == 'module' else 'js'}")
                with open(tf, "w", encoding="utf-8") as fh:
                    fh.write(body)
                n += 1
                ok, err = check(tf)
                if not ok:
                    line = err.splitlines()
                    bad.append((f"{p} (script #{i + 1})", "\n".join(line[1:5]) if len(line) > 1 else err))
    print(f"스크립트 {n}개 검사 ({len(files)}개 파일 + 페이지 {len(pages)}개)")
    for where, err in bad:
        print(f"::error::문법 오류 {where}\n{err}\n")
    if bad:
        sys.exit(1)
    print("문법 오류 없음")


if __name__ == "__main__":
    main()
