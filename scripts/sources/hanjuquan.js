// 韩迷影视（饭太硬 #10 韩迷┃外剧 对应的真实站点）
// 站点：https://www.hanjuquan.com  自研前端，服务端渲染，播放地址在 data-sources 属性里
const META = {
  name: '韩迷影视',
  host: 'https://www.hanjuquan.com',
};

const COMMON_HEADERS = {
  'User-Agent':
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
  'Referer': META.host + '/',
};

async function search(keyword) {
  const url = META.host + '/search?wd=' + encodeURIComponent(keyword);
  const html = await request(url, { headers: COMMON_HEADERS });
  const results = [];

  for (const card of pdfa(html, '.video-card')) {
    const title = pdfh(card, '.video-title&&Text');
    const link = pd(card, '.video-thumb&&href', META.host);
    if (!title || !link) continue;

    const meta = pdfh(card, '.video-meta&&Text');
    const yearMatch = meta.match(/\d{4}/);

    results.push({
      id: link,
      title: title,
      poster: pd(card, '.video-thumb&&img&&src', META.host),
      remarks: pdfh(card, '.video-episode&&Text'),
      year: yearMatch ? yearMatch[0] : '',
    });
  }
  return results;
}

async function detail(id) {
  const html = await request(id, { headers: COMMON_HEADERS });
  const routes = [];

  for (const box of pdfa(html, '.play-source')) {
    const name = pdfh(box, '.play-source-name&&Text') || '线路' + (routes.length + 1);
    const episodes = [];

    for (const item of pdfa(box, 'a.play-item')) {
      const link = pd(item, 'a&&href', META.host);
      if (!link) continue;
      episodes.push({
        title: pdfh(item, 'a&&Text') || '第' + (episodes.length + 1) + '集',
        url: link,
      });
    }

    if (episodes.length > 0) routes.push({ name: name, episodes: episodes });
  }
  return { routes: routes };
}

async function play(flag, id) {
  const html = await request(id, { headers: COMMON_HEADERS });

  // 播放页把播放地址放在 data-sources 属性里，引号被转义成 &#34;
  const holder = html.match(/data-sources="([^"]+)"/);
  if (holder) {
    const raw = holder[1].replace(/&#34;|&quot;/g, '"').replace(/&amp;/g, '&');
    try {
      const list = JSON.parse(raw);
      if (list && list.length > 0 && list[0].url) {
        return { url: list[0].url, headers: COMMON_HEADERS, parse: 0 };
      }
    } catch (e) {
      // 落到下面的正则兜底
    }
  }

  const direct = html.match(/https?:\/\/[^"'\s<>]+\.(?:m3u8|mp4)[^"'\s<>]*/i);
  if (direct) return { url: direct[0], headers: COMMON_HEADERS, parse: 0 };

  return { url: id, headers: COMMON_HEADERS, parse: 1 };
}
