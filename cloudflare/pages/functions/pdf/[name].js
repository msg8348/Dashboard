// 청약 모집공고문 PDF 를 사이트 주소로 바로 보여줌 — /pdf/{주택관리번호}_{공고번호}_{첨부번호}_{순번}.pdf
// 청약홈(static.applyhome.co.kr)은 '다운로드' 로 보내서 아이폰에서 바로 안 열림 → 받아서 PDF(inline)로 다시 보냄. 저장은 안 함 (가장자리 캐시 하루).
// 실패하면 청약홈 원래 주소로 넘김.
export async function onRequestGet(ctx) {
  const m = /^(\d{6,14})_(\d{6,14})_(\d{1,12})_(\d{1,4})\.pdf$/.exec(ctx.params.name || '');
  if (!m) return new Response('잘못된 주소예요', { status: 404, headers: { 'content-type': 'text/plain; charset=utf-8' } });
  const src = `https://static.applyhome.co.kr/ai/aia/getAtchmnfl.do?houseManageNo=${m[1]}&pblancNo=${m[2]}&atchmnflSeqNo=${m[3]}&atchmnflSn=${m[4]}`;
  const cache = caches.default, key = new Request(new URL(ctx.request.url).origin + '/pdf/' + m[0]);
  const hit = await cache.match(key);
  if (hit) return hit;
  try {
    const r = await fetch(src, { headers: { 'user-agent': 'Mozilla/5.0 (compatible; nextdoorprice)' }, cf: { cacheTtl: 86400 } });
    if (!r.ok) throw new Error(String(r.status));
    const buf = await r.arrayBuffer();
    if (buf.byteLength < 5 || new TextDecoder().decode(buf.slice(0, 4)) !== '%PDF') throw new Error('not pdf');
    const res = new Response(buf, { headers: {
      'content-type': 'application/pdf', 'content-disposition': `inline; filename="notice-${m[1]}.pdf"`,
      'cache-control': 'public, max-age=86400', 'x-content-type-options': 'nosniff' } });
    ctx.waitUntil(cache.put(key, res.clone()));
    return res;
  } catch (e) {
    return Response.redirect(src, 302);
  }
}
