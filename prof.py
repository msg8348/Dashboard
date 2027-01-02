"""가벼운 표본 시간 재기 (1.2): 0.05초마다 지금 돌고 있는 함수들을 적어 두고, 끝나면 오래 걸린 곳 순으로 보여 줌.
결과를 바꾸지 않음 · 켜는 곳: national.py 지역별 페이지 만들기 (끄기: PROF=0)."""
import os
import signal
import sys
from collections import Counter

_HIT, _N, _ON = Counter(), [0], [False]
_ROOT = os.path.dirname(os.path.abspath(__file__))


def _tick(sig, fr):
    _N[0] += 1
    seen = set()
    while fr is not None:
        co = fr.f_code
        if co.co_filename.startswith(_ROOT):
            k = f"{os.path.basename(co.co_filename)}:{co.co_name}"
            if k not in seen:
                seen.add(k)
                _HIT[k] += 1
        fr = fr.f_back


def start(iv=0.05):
    if os.environ.get("PROF") == "0" or not hasattr(signal, "setitimer"):
        return
    try:
        signal.signal(signal.SIGALRM, _tick)
        signal.setitimer(signal.ITIMER_REAL, iv, iv)
        _ON[0] = True
    except Exception:
        pass


def stop(title="⏱ 오래 걸린 곳", top=25, iv=0.05):
    if not _ON[0]:
        return
    signal.setitimer(signal.ITIMER_REAL, 0, 0)
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    _ON[0] = False
    if not _N[0]:
        return
    print(f"{title} (표본 {_N[0]:,}개 · 합계 {_N[0] * iv / 60:.1f}분 · 함수 안에서 부른 것 포함)")
    for k, c in _HIT.most_common(top):
        print(f"   {c * iv / 60:5.1f}분 {c * 100 / _N[0]:4.0f}%  {k}")
    sys.stdout.flush()
