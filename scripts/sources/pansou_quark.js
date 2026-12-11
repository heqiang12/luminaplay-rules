// 易搜夸克 4K 网盘聚合搜索源（基于开源 PanSou 公开接口，与饭太硬易搜同源）
// 自动过滤电子书/文档/音频等非视频噪声，优先排序 4K/2160P/HDR/杜比/高码全集资源，
// 返回的夸克分享链接由星幕 v1.1.0+ 内置夸克直连引擎自动展开全部分集并 VIP 原画播放。
const META = {
  name: '易搜夸克 4K网盘',
  host: 'https://so.252035.xyz',
};

const COMMON_HEADERS = {
  'User-Agent':
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
  'Content-Type': 'application/json',
  'Accept': 'application/json, text/plain, */*',
  'Referer': META.host + '/',
};

const NOISE_RE =
  /(?:epub|mobi|azw3|pdf|docx?|xlsx?|pptx?|txt|mp3|flac|wav|apk|exe|dmg|zip|rar|7z|小说|电子书|精校|全本|读客|书单|原著|漫画|绘本|有声书|广播剧|音频|教程|课程|课件|壁纸|软件|游戏|插件|源码|B0[0-9A-Z]{8})/i;

const VIDEO_BOOST_RE =
  /(?:4k|2160p|hdr|杜比|dolby|原盘|remux|高码|蓝光|1080p|bluray|web-?dl|全集|更至|更新|完结|合集|国语|粤语|中字|双语|电影|剧集|动漫|番剧|综艺|第\d+季|s0\d|ep?\d+)/i;

function extractPwdId(url) {
  const m = String(url || '').match(/pan\.quark\.cn\/s\/([a-zA-Z0-9]+)/i);
  return m ? m[1] : '';
}

function buildShareUrl(rawUrl, password) {
  const pwdId = extractPwdId(rawUrl);
  if (!pwdId) return '';
  const base = 'https://pan.quark.cn/s/' + pwdId;
  const pwd = String(password || '').trim();
  if (pwd && /^[a-zA-Z0-9]{4}$/.test(pwd)) {
    return base + '?pwd=' + pwd;
  }
  return base;
}

function scoreItem(note, datetime) {
  let score = 0;
  const n = String(note || '');
  if (/4k|2160p/i.test(n)) score += 30;
  if (/hdr|杜比|dolby|原盘|remux|高码/i.test(n)) score += 20;
  if (/1080p|蓝光|全集|合集|完结|更至/i.test(n)) score += 12;
  if (VIDEO_BOOST_RE.test(n)) score += 8;
  if (String(datetime || '').indexOf('2026') === 0 || String(datetime || '').indexOf('2025') === 0) {
    score += 5;
  }
  return score;
}

function cleanNoteTitle(note, fallback) {
  let s = String(note || '').replace(/[\r\n\t]+/g, ' ').replace(/\s+/g, ' ').trim();
  if (!s) s = fallback;
  if (s.length > 48) s = s.slice(0, 48) + '…';
  return s;
}

async function search(keyword) {
  const kw = String(keyword || '').trim();
  if (!kw) return [];

  const body = await post(META.host + '/api/search', {
    headers: COMMON_HEADERS,
    body: JSON.stringify({
      kw: kw,
      res: 'merge',
      cloud_types: ['quark'],
    }),
  });

  let parsed;
  try {
    parsed = JSON.parse(body);
  } catch (e) {
    return [];
  }

  const rawList =
    (parsed &&
      parsed.data &&
      parsed.data.merged_by_type &&
      parsed.data.merged_by_type.quark) ||
    [];
  if (!Array.isArray(rawList) || rawList.length === 0) return [];

  const seenPwd = {};
  const candidates = [];

  for (let i = 0; i < rawList.length; i++) {
    const it = rawList[i];
    if (!it || !it.url) continue;
    const note = String(it.note || '').trim();
    if (NOISE_RE.test(note)) continue;

    const pwdId = extractPwdId(it.url);
    if (!pwdId || seenPwd[pwdId]) continue;
    seenPwd[pwdId] = true;

    const shareUrl = buildShareUrl(it.url, it.password);
    if (!shareUrl) continue;

    const dateTag = String(it.datetime || '').slice(0, 10);
    const qualityTag = /4k|2160p/i.test(note)
      ? '夸克4K'
      : /1080p|蓝光/i.test(note)
        ? '夸克1080P'
        : '夸克原画';

    candidates.push({
      shareUrl: shareUrl,
      title: cleanNoteTitle(note, kw),
      remarks: dateTag ? qualityTag + ' · ' + dateTag : qualityTag,
      score: scoreItem(note, it.datetime),
    });
  }

  candidates.sort(function (a, b) {
    return b.score - a.score;
  });

  const top = candidates.slice(0, 12);
  if (top.length === 0) return [];

  const results = [];

  // 首条聚合前 3 个最高评分的夸克分享作为多线路合集，避免单个分享失效
  if (top.length >= 2) {
    const bundleUrls = top.slice(0, 3).map(function (x) {
      return x.shareUrl;
    });
    results.push({
      id: 'bundle::' + bundleUrls.join('|'),
      title: kw + '（夸克4K多线路精选）',
      remarks: '夸克精选 · ' + bundleUrls.length + ' 条备用分享',
    });
  }

  for (let i = 0; i < top.length; i++) {
    results.push({
      id: top[i].shareUrl,
      title: top[i].title,
      remarks: top[i].remarks,
    });
  }

  return results;
}

async function detail(id) {
  const raw = String(id || '').trim();
  if (!raw) return { routes: [] };

  if (raw.indexOf('bundle::') === 0) {
    const urls = raw
      .slice(8)
      .split('|')
      .map(function (s) {
        return s.trim();
      })
      .filter(function (s) {
        return s.length > 0;
      });
    const routes = [];
    for (let i = 0; i < urls.length; i++) {
      routes.push({
        name: '夸克精选线路 ' + (i + 1),
        episodes: [{ title: '夸克网盘资源', url: urls[i] }],
      });
    }
    return { routes: routes };
  }

  return {
    routes: [
      {
        name: '夸克原画',
        episodes: [{ title: '夸克网盘资源', url: raw }],
      },
    ],
  };
}

async function play(flag, id) {
  return { url: id, parse: 0 };
}
