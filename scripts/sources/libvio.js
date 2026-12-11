// LIBVIO（饭太硬 #13 立播┃不卡 对应的真实站点）
// 站点：https://www.libvio.lat  苹果CMS v10 + stui 模板
// 搜索走 /index.php/ajax/suggest JSON 接口；播放页地址为 AES 加密，交给 WebView 嗅探
const META = {
  name: '立播 LIBVIO',
  host: 'https://www.libvio.lat',
};

const COMMON_HEADERS = {
  'User-Agent':
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
  'Referer': META.host + '/',
};

async function search(keyword) {
  const url =
    META.host + '/index.php/ajax/suggest?mid=1&limit=20&wd=' + encodeURIComponent(keyword);
  const body = await request(url, { headers: COMMON_HEADERS });

  let data;
  try {
    data = JSON.parse(body);
  } catch (e) {
    return [];
  }

  const list = (data && data.list) || [];
  const results = [];
  for (const item of list) {
    if (!item || !item.id || !item.name) continue;
    results.push({
      id: META.host + '/detail/' + item.id + '.html',
      title: item.name,
      poster: item.pic || '',
    });
  }
  return results;
}

async function detail(id) {
  const html = await request(id, { headers: COMMON_HEADERS });
  const routes = [];

  // 线路名在 .stui-vodlist__head 的 h3 里，紧跟一个 .stui-content__playlist 列表，
  // 两边的节点数量并不相等，所以直接按 HTML 顺序成对匹配
  const routeRe =
    /<div class="stui-vodlist__head">[\s\S]*?<h3[^>]*>([\s\S]*?)<\/h3>[\s\S]*?<ul class="stui-content__playlist[^"]*">([\s\S]*?)<\/ul>/g;
  const epRe = /<a href="([^"]+)"[^>]*>([\s\S]*?)<\/a>/g;

  let m;
  while ((m = routeRe.exec(html)) !== null) {
    const name = m[1].replace(/<[^>]+>/g, '').trim() || '线路' + (routes.length + 1);
    const episodes = [];

    let e;
    epRe.lastIndex = 0;
    while ((e = epRe.exec(m[2])) !== null) {
      const href = e[1];
      const title = e[2].replace(/<[^>]+>/g, '').trim();
      if (!href || href.indexOf('/play/') < 0) continue;
      episodes.push({
        title: title || '第' + (episodes.length + 1) + '集',
        url: href.indexOf('http') === 0 ? href : META.host + href,
      });
    }

    if (episodes.length > 0) routes.push({ name: name, episodes: episodes });
  }

  return { routes: routes };
}

async function play(flag, id) {
  // 播放页里 player_aaaa 的 url 字段是加密的，直接交给星幕内置 WebView 嗅探真实 m3u8
  return { url: id, headers: COMMON_HEADERS, parse: 1 };
}
