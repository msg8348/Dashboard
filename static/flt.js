// 필터 공용 모양 (최고가·인기단지·학군·입주·미분양·실거래)
// 1줄: 밑줄 탭(.fxu) + 오른쪽 지역 버튼(.fxr, 흰 바탕 + 남색 테두리 + 위치 핀) · 2줄: 알약 버튼(.fxp)
// 지역 버튼을 누르면 아래에서 시트가 올라오고, 그 안에 원래 쓰던 선택 상자(시도·구·연도…)를 그대로 옮겨 담음
// NDPFx.sheet(버튼, 제목, [[이름, select], ...], 글자 함수) → { upd() }  (선택이 바뀌면 upd() 로 버튼 글자 갱신)
(function () {
  const css = `
.fxu{display:flex;align-items:flex-end;gap:20px;border-bottom:1px solid #dde2ea;margin:0 0 10px;padding:0 2px}
.fxu>button:not(.fxr){font:inherit;font-size:16px;font-weight:700;color:#8a94a3;background:none;border:0;border-bottom:3px solid transparent;border-radius:0;margin:0 0 -1px;padding:4px 0 9px;cursor:pointer;white-space:nowrap;flex:none}
.fxu>button.on:not(.fxr){color:#17202c;font-weight:800;border-bottom-color:#2c3563}
.fxr{display:inline-flex;align-items:center;gap:4px;flex:0 1 auto;min-width:0;margin:0 0 6px auto;font:inherit;font-size:14px;font-weight:800;color:#2c3563;background:#fff;border:1.8px solid #2c3563;border-radius:999px;padding:5px 10px 5px 9px;cursor:pointer;white-space:nowrap}
.fxr span{overflow:hidden;text-overflow:ellipsis;min-width:0}.fxr svg{width:15px;height:15px;flex:none}.fxr svg.dn{width:12px;height:12px}
.fxp{display:flex;gap:6px;overflow-x:auto;scrollbar-width:none;margin:0 0 10px}.fxp::-webkit-scrollbar{display:none}
.fxp>button,.fxp>select{flex:none;font:inherit;font-size:14px;font-weight:700;color:#5d6676;background:#f1f3f6;border:0;border-radius:999px;height:34px;padding:0 14px;cursor:pointer;white-space:nowrap}
.fxp>button.on,.fxp>select.on{background:#2c3563;color:#fff}
.fxp>select{-webkit-appearance:none;appearance:none;padding:0 26px 0 14px;background:#f1f3f6 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 10 6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%235d6676' stroke-width='1.6' stroke-linecap='round'/%3E%3C/svg%3E") no-repeat right 11px center/9px 6px}
.fxp>select.on{background-color:#2c3563;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 10 6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%23ffffff' stroke-width='1.6' stroke-linecap='round'/%3E%3C/svg%3E")}
.fxd{position:fixed;inset:0;background:rgba(15,20,28,.45);z-index:70}
.fxs{position:fixed;left:0;right:0;bottom:0;z-index:71;background:#fff;border-radius:20px 20px 0 0;padding:10px 18px calc(18px + env(safe-area-inset-bottom));max-width:560px;margin:0 auto;box-shadow:0 -6px 24px rgba(20,30,60,.16)}
.fxd[hidden],.fxs[hidden],.fxs .fxw[hidden],.fxp[hidden],.fxu>[hidden]{display:none}
.fxs .grab{width:40px;height:4px;border-radius:4px;background:#d6dbe2;margin:0 auto 12px}
.fxs h2{display:flex;justify-content:space-between;align-items:center;font-size:18px;font-weight:900;color:#17202c;margin:0 2px 12px}
.fxs h2 button{font:inherit;font-size:15px;font-weight:800;color:#fff;background:#2c3563;border:0;border-radius:10px;padding:7px 14px;cursor:pointer}
.fxs .fxw{display:flex;align-items:center;gap:10px;margin:0 0 10px}
.fxs .fxw b{flex:none;width:52px;font-size:14px;font-weight:800;color:#4a5566}
.fxs .fxw select{flex:1;min-width:0;width:auto!important;font:inherit;font-size:16px;font-weight:800;color:#17202c;height:46px;border:1px solid #d6dbe2;border-radius:12px;padding:0 34px 0 14px;-webkit-appearance:none;appearance:none;background:#fff url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 10 6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%234a5566' stroke-width='1.6' stroke-linecap='round'/%3E%3C/svg%3E") no-repeat right 14px center/10px 6px;text-align:left;text-align-last:left}
html.dk .fxu{border-bottom-color:#2c3547 !important}html.dk .fxu>button.on:not(.fxr){color:#f2f5fa !important;border-bottom-color:#8fa9f5 !important}
html.dk .fxr{background:transparent !important;color:#c7d3ff !important;border-color:#8fa9f5 !important}
html.dk .fxp>button.on,html.dk .fxp>select.on{background-color:#4a5aa8 !important;color:#fff !important}`;
  const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  const PIN = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/></svg>';
  const DN = '<svg class="dn" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9l6 6 6-6"/></svg>';
  window.NDPFx = {
    sheet(btn, title, items, label) {
      btn.classList.add('fxr'); btn.type = 'button'; btn.setAttribute('aria-haspopup', 'dialog');
      const dim = document.createElement('div'), sh = document.createElement('div');
      dim.className = 'fxd'; sh.className = 'fxs'; dim.hidden = sh.hidden = true;
      sh.setAttribute('role', 'dialog'); sh.setAttribute('aria-label', title);
      sh.innerHTML = `<div class="grab"></div><h2></h2>`;
      sh.querySelector('h2').textContent = title;
      const ok = document.createElement('button'); ok.type = 'button'; ok.textContent = '완료'; sh.querySelector('h2').appendChild(ok);
      const rows = items.filter(x => x[1]).map(([n, s]) => {
        const w = document.createElement('label'); w.className = 'fxw';
        const b = document.createElement('b'); b.textContent = n; w.appendChild(b); w.appendChild(s); s.style.width = '';
        sh.appendChild(w); return [w, s];
      });
      document.body.appendChild(dim); document.body.appendChild(sh);
      const upd = () => {
        rows.forEach(([w, s]) => { w.hidden = !!s.hidden; });
        btn.innerHTML = PIN + '<span></span>' + DN; btn.querySelector('span').textContent = label();
      };
      const close = () => { dim.hidden = sh.hidden = true; };
      btn.addEventListener('click', e => { e.stopPropagation(); upd(); dim.hidden = sh.hidden = false; });
      dim.onclick = ok.onclick = close;
      rows.forEach(([, s]) => s.addEventListener('change', () => setTimeout(upd, 0)));
      upd();
      return { upd, close };
    },
    txt: s => (s && !s.hidden && s.selectedOptions[0]) ? s.selectedOptions[0].textContent : ''
  };
})();
