// 카페 글 본문 사진 — nextdoorprice.com/ci/{해시}.png|jpg (12.23)
// 네이버 카페 글에 알림 서버 주소가 그대로 보이지 않게, 사이트 주소로 받아 알림 서버(/naver/img)에서 꺼내 보여줌. 가장자리 캐시 1년 (내용 해시 주소라 안 바뀜).
const SRC = 'https://nextdoorprice-push.newreds22.workers.dev/naver/img/';
export async function onRequestGet(ctx) {
  const m = /^([0-9a-f]{64})\.(png|jpg)$/.exec(ctx.params.name || '');
  if (!m) return new Response('없음', { status: 404 });
  const cache = caches.default, key = new Request(new URL(ctx.request.url).origin + '/ci/' + m[0]);
  const hit = await cache.match(key);
  if (hit) return hit;
  const r = await fetch(SRC + m[0]).catch(() => null);
  if (!r || !r.ok) return new Response('없음', { status: 404 });
  const res = new Response(await r.arrayBuffer(), { headers: {
    'content-type': m[2] === 'jpg' ? 'image/jpeg' : 'image/png', 'cache-control': 'public, max-age=31536000, immutable',
    'access-control-allow-origin': '*', 'x-content-type-options': 'nosniff' } });
  ctx.waitUntil(cache.put(key, res.clone()));
  return res;
}
