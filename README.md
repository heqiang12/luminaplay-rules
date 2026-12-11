# 星幕 (LuminaPlay) 规则仓库

星幕客户端的远程规则订阅仓库，按插件协议 v1 组织。

客户端只需填一个订阅地址，就能拿到下面全部规则，并支持启动时增量热更新。

## 订阅地址

```
https://raw.githubusercontent.com/heqiang12/luminaplay-rules/main/index.json
```

在星幕「插件 → 一键导入 GitHub 规则仓库」里粘贴上面这行即可。

> 国内直连 `raw.githubusercontent.com` 可能不通，可在订阅的「镜像前缀」里填
> `https://gh-proxy.net/` 之类的加速前缀。

## 内容

| 引擎 | 数量 | 来源 |
|---|---|---|
| `cms_json` | 19 | 实测国内直连可用的苹果CMS v10 采集接口（含非凡、红牛、极速、电影天堂、魔都、速播、U酷、豪华、光速、金鹰、iKun、暴风等），直出 m3u8 |
| `js_rule` | 86 | 含「易搜夸克 4K网盘」聚合搜索源（配合星幕 v1.1.0+ 夸克直连引擎自动展开原画 4K 分集）、手写 JS 源与 [gaotianliuyun/gao](https://github.com/gaotianliuyun/gao) DRPY2 规则 |

DRPY 脚本内嵌在规则 JSON 的 `config.script` 里，不走远程 `scriptUrl`，
所以断网或 GitHub 被墙时已安装的规则照常可用。

动漫类 XPath 规则请直接订阅官方仓库
[Predidit/KazumiRules](https://github.com/Predidit/KazumiRules)，
本仓库不重复维护。

## 目录结构

```
.
├── index.json              客户端订阅入口（自动生成，勿手改）
├── plugins/                单条规则，一个文件一条
└── scripts/
    ├── gen_rules.py        从上游拉取 + 体检 + 生成 plugins/*.json
    └── build_index.py      扫描 plugins/*.json 重建 index.json
```

## 维护

```bash
# 全量重建（含 DRPY 域名体检，约 2-3 分钟）
python scripts/gen_rules.py && python scripts/build_index.py

# 只重建 CMS 采集源，跳过 DRPY 体检
python scripts/gen_rules.py --no-drpy && python scripts/build_index.py
```

`build_index.py` 会校验每条规则的必填字段、`id` 与文件名是否一致、
以及引擎专属配置（`cms_json.searchPath` / `xpath.searchUrl` / `js_rule.script`），
校验不通过直接报错，不会生成坏索引。

### 失效处理

这类公开采集接口寿命通常只有几周到几个月。发现某条源搜不到东西时：

1. 直接删掉 `plugins/` 下对应的 JSON 文件；
2. 重跑 `python scripts/build_index.py`；
3. 提交推送。

客户端下次启动拉取 `index.json` 时，被删掉的规则不会自动卸载，需要在
「插件」页手动移除一次。

## 说明

本仓库只存放规则（接口地址、选择器、解析脚本），不存放、不转存任何影视内容。
所有播放地址均来自第三方公开接口，可用性与合法性由各接口提供方负责。
