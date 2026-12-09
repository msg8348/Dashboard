"""KOSIS 미분양 통계표 찾기·응답 형식 확인 (수동 실행 PROBE). 키는 출력하지 않음.
인자 없음: '미분양' 통계표 검색 / 인자 'orgId tblId': 그 표 항목·분류 + 최근 3개월 일부"""
import json, os, sys, urllib.parse, urllib.request

KEY = os.environ.get("KOSIS_API_KEY", "")
B = "https://kosis.kr/openapi/"


def get(path, **q):
    q.update(apiKey=KEY, format="json", jsonVD="Y")
    u = B + path + "?" + urllib.parse.urlencode(q)
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
            t = r.read().decode("utf-8", "replace")
    except Exception as e:
        return f"ERR {type(e).__name__}: {str(e).replace(KEY, '***')[:200]}"
    try:
        return json.loads(t)
    except Exception:
        return t.replace(KEY, "***")[:500]


if not KEY:
    sys.exit("KOSIS_API_KEY 없음")
if len(sys.argv) < 3:
    for nm in ("미분양", "미분양주택"):
        r = get("statisticsSearch.do", method="getList", searchNm=nm, resultCount=40, sort="RANK")
        print("==", nm)
        if isinstance(r, list):
            for x in r:
                print(x.get("ORG_ID"), x.get("TBL_ID"), x.get("TBL_NM"), x.get("STRT_PRD_DE"), x.get("END_PRD_DE"), x.get("PRD_SE") or "")
        else:
            print(str(r)[:500])
else:
    org, tbl = sys.argv[1], sys.argv[2]
    for ty in ("ITM",):
        r = get("statisticsData.do", method="getMeta", type=ty, orgId=org, tblId=tbl)
        print("== META", ty); print(json.dumps(r, ensure_ascii=False)[:3000])
    r = get("Param/statisticsParameterData.do", method="getList", orgId=org, tblId=tbl, itmId="ALL", objL1="ALL", objL2="ALL", objL3="", prdSe="M", newEstPrdCnt=2)
    print("== DATA")
    if isinstance(r, list):
        print(len(r), "rows")
        for x in r[:60]:
            print({k: x.get(k) for k in ("PRD_DE", "C1", "C1_NM", "C2", "C2_NM", "C3_NM", "ITM_ID", "ITM_NM", "DT", "UNIT_NM")})
    else:
        print(str(r)[:1500])
