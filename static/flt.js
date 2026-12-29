// 필터 공용 모양 (최고가·인기단지·학군·입주·미분양·실거래)
// 1줄: 밑줄 탭(.fxu) + 오른쪽 지역 버튼(.fxr, 테두리·핀 없이 회색 글자 + ⌄ — 눈에 덜 띄게) · 2줄: 알약 버튼(.fxp)
// 지역 버튼을 누르면 버튼 바로 아래에 작은 팝업이 뜨고, 원래 쓰던 선택 상자(시도·구·연도…)를 회색 버튼 모양으로 옮겨 담음
//   지역 [시도 ⌄][구·군 ⌄] / 기간 [연도 ⌄][월 ⌄] — 두 줄 (가로줄 없음). 버튼을 누르면 휴대폰 기본 선택창
// NDPFx.sheet(버튼, 제목, [[이름, select], ...], 글자 함수) → { upd(), close() }  (선택이 바뀌면 upd() 로 버튼 글자 갱신)
(function () {
  const css = `
.fxu{display:flex;align-items:flex-end;gap:20px;border-bottom:1px solid #dde2ea;margin:0 0 10px;padding:0 2px}
.fxu>button:not(.fxr){font:inherit;font-size:16px;font-weight:700;color:#8a94a3;background:none;border:0;border-bottom:3px solid transparent;border-radius:0;margin:0 0 -1px;padding:4px 0 9px;cursor:pointer;white-space:nowrap;flex:none}
.fxu>button.on:not(.fxr){color:#17202c;font-weight:800;border-bottom-color:#2c3563}
.fxr{display:inline-flex;align-items:center;gap:4px;flex:0 1 auto;min-width:0;margin:0 0 6px auto;font:inherit;font-size:14px;font-weight:700;color:#5d6676;background:none;border:0;border-radius:8px;padding:5px 2px;cursor:pointer;white-space:nowrap}.fxr>svg:first-child{display:none}
.fxr span{overflow:hidden;text-overflow:ellipsis;min-width:0}.fxr svg{width:15px;height:15px;flex:none}.fxr svg.dn{width:12px;height:12px}
.fxp{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none;margin:0 0 10px}.fxp::-webkit-scrollbar{display:none}
.fxp>button,.fxp>select{flex:none;font:inherit;font-size:14px;font-weight:700;color:#5d6676;background:#f1f3f6;border:0;border-radius:999px;height:34px;padding:0 14px;cursor:pointer;white-space:nowrap}
.fxp>button.on{background:#2c3563;color:#fff}.fxp>select.on{background-color:#2c3563;color:#fff}   /* select 는 background 단축 속성 금지 — 화살표 그림 크기·반복이 풀려 큰 ✓✓ 로 깔림 (12.29) */
.fxp>select{-webkit-appearance:none;appearance:none;padding:0 26px 0 14px;background:#f1f3f6 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 10 6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%235d6676' stroke-width='1.6' stroke-linecap='round'/%3E%3C/svg%3E") no-repeat right 11px center/9px 6px}
.fxp>select.on{background-color:#2c3563;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 10 6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%23ffffff' stroke-width='1.6' stroke-linecap='round'/%3E%3C/svg%3E")}
.fxo{position:absolute;z-index:71;background:#fff;border:1px solid #dfe5ea;border-radius:16px;box-shadow:0 10px 28px rgba(20,30,60,.18);padding:9px 12px;width:max-content;max-width:calc(100vw - 16px);box-sizing:border-box}
.fxo[hidden],.fxo .fxw[hidden]{display:none}
.fxrw{position:relative;display:inline-flex;flex:0 1 auto;min-width:0;margin:0 0 6px auto}.fxrw>.fxr{margin:0;min-width:0}.fxrw[hidden]{display:none}
.fxrw>select{position:absolute;inset:0;width:100%!important;height:100%;margin:0;padding:0;border:0;opacity:0;font-size:16px;cursor:pointer;-webkit-appearance:none;appearance:none}   /* 고를 게 하나뿐이면: 버튼 위에 투명한 선택 상자 → 누르면 바로 기본 선택창 (팝업 없이) */
.fxo .tail{position:absolute;top:-6px;width:11px;height:11px;background:#fff;border-left:1px solid #dfe5ea;border-top:1px solid #dfe5ea;transform:rotate(45deg)}
.fxo .fxw{display:flex;align-items:center;gap:7px;padding:5px 0}
.fxo .fxw b{flex:none;width:34px;font-size:14px;font-weight:800;color:#8a94a3}
.fxo .fxw select{flex:none;width:auto!important;min-width:88px;max-width:170px;font:inherit;font-size:15px;font-weight:800;color:#17202c;height:40px;border:0;border-radius:11px;padding:0 30px 0 13px;margin:0;cursor:pointer;-webkit-appearance:none;appearance:none;background:#f1f3f6 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 10 6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%238a94a3' stroke-width='1.6' stroke-linecap='round'/%3E%3C/svg%3E") no-repeat right 12px center/10px 6px;text-align:left;text-align-last:left}   /* 글자: 목록의 단지명과 같은 15px */
.fxo .fxw select[hidden]{display:none}
html.dk .fxo,html.dk .fxo .tail{background:#1c2230 !important;border-color:#2c3547 !important}html.dk .fxo{box-shadow:0 10px 28px rgba(0,0,0,.45) !important}
html.dk .fxo .fxw b{color:#8591a3 !important}html.dk .fxo .fxw select{background-color:#283246 !important;color:#e9edf3 !important}
html.dk .fxu{border-bottom-color:#2c3547 !important}html.dk .fxu>button.on:not(.fxr){color:#f2f5fa !important;border-bottom-color:#8fa9f5 !important}
html.dk .fxr{background:transparent !important;color:#a2acbb !important;border:0 !important}
html.dk .fxp>button.on,html.dk .fxp>select.on{background-color:#4a5aa8 !important;color:#fff !important}`;
  const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  const PIN = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/></svg>';
  const DN = '<svg class="dn" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg>';
  window.NDPFx = {
    sheet(btn, title, items, label) {
      btn.classList.add('fxr'); btn.type = 'button'; btn.setAttribute('aria-haspopup', 'dialog'); btn.setAttribute('aria-expanded', 'false');
      const pp = document.createElement('div'); pp.className = 'fxo'; pp.hidden = true;
      pp.setAttribute('role', 'dialog'); pp.setAttribute('aria-label', title);
      const tail = document.createElement('i'); tail.className = 'tail'; pp.appendChild(tail);
      // 시도·구·군 → '지역' 줄, 연도·월 → '기간' 줄 (그 밖의 이름은 그 이름으로 한 줄)
      const G = { '시도': '지역', '구·군': '지역', '연도': '기간', '월': '기간' }, rows = [];
      items.filter(x => x[1]).forEach(([n, s]) => {
        const g = G[n] || n; let r = rows.find(x => x.g === g);
        if (!r) {
          const w = document.createElement('div'); w.className = 'fxw';
          const b = document.createElement('b'); b.textContent = g; w.appendChild(b); pp.appendChild(w);
          r = { g, w, ss: [] }; rows.push(r);
        }
        s.setAttribute('aria-label', n); s.dataset.fxn = n; s.style.width = ''; r.w.appendChild(s); r.ss.push(s);
      });
      document.body.appendChild(pp);
      const rw = document.createElement('span'); rw.className = 'fxrw'; btn.parentNode.insertBefore(rw, btn); rw.appendChild(btn);
      let one = null;   // 고를 게 하나뿐일 때 버튼 위에 얹은 선택 상자
      const mode = () => {
        const vs = rows.flatMap(r => r.ss).filter(s => !s.hidden), o = vs.length === 1 ? vs[0] : null;
        if (o === one) return;
        if (one) { const r = rows.find(r => r.ss.includes(one)); const i = r.ss.indexOf(one), nx = r.ss.slice(i + 1).find(x => x.parentNode === r.w); one.setAttribute('aria-label', one.dataset.fxn); r.w.insertBefore(one, nx || null); }
        one = o; if (one) { close(); one.setAttribute('aria-label', title); rw.appendChild(one); }
      };
      const place = () => {
        const r = btn.getBoundingClientRect(), vw = document.documentElement.clientWidth;
        pp.style.left = '0px'; pp.style.top = (r.bottom + window.scrollY + 9) + 'px';
        const w = pp.offsetWidth, x = Math.max(8, Math.min(r.right - w, vw - 8 - w));
        pp.style.left = (x + window.scrollX) + 'px';
        tail.style.left = Math.max(10, Math.min(w - 22, r.left + r.width / 2 - x - 6)) + 'px';
      };
      const upd = () => {
        mode(); rows.forEach(r => { r.w.hidden = r.ss.every(s => s.hidden || s === one); });
        btn.innerHTML = PIN + '<span></span>' + DN; btn.querySelector('span').textContent = label();
        if (!pp.hidden) place();
      };
      const close = () => { pp.hidden = true; btn.setAttribute('aria-expanded', 'false'); };
      btn.addEventListener('click', e => {
        e.stopPropagation();
        if (one) return;   // 하나뿐이면 위에 얹은 선택 상자가 받음
        if (!pp.hidden) return close();
        upd(); pp.hidden = false; btn.setAttribute('aria-expanded', 'true'); place();
      });
      document.addEventListener('pointerdown', e => { if (!pp.hidden && !pp.contains(e.target) && !rw.contains(e.target)) close(); }, true);
      document.addEventListener('keydown', e => { if (e.key === 'Escape') close(); });
      window.addEventListener('resize', close);
      rows.forEach(r => r.ss.forEach(s => s.addEventListener('change', () => setTimeout(upd, 0))));
      upd();
      return { upd, close, el: rw };
    },
    txt: s => (s && !s.hidden && s.selectedOptions[0]) ? s.selectedOptions[0].textContent : ''
  };
})();
