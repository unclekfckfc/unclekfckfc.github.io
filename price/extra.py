#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""无人值守面：llms.txt（给 AI 搜索）、开放 API（给开发者）、自助下单页（给买家）。

全部由构建生成，不依赖任何账号或第三方服务。
输出到 dist/：llms.txt、api/v1/models.json、api/index.html、openapi.json、order.html、robots.txt
"""
import json, os, html
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, 'dist')
SITE = os.environ.get('SITE_URL', 'https://aimodelprice.com').rstrip('/')
GH_ISSUES = 'https://github.com/unclekfckfc/unclekfckfc.github.io/issues/new'
MAIL = '330190191@qq.com'

DARK = ("background:#0B0F14;color:#E6EDF7;font:15px/1.75 system-ui,-apple-system,"
        "Segoe UI,sans-serif;max-width:900px;margin:0 auto;padding:40px 20px")
A = 'color:#5AB0FF;text-decoration:none'
CARD = 'background:#121821;border:1px solid #1E2733;border-radius:10px;padding:16px 18px;margin:12px 0'


def load():
    d = json.load(open(os.path.join(DIST, 'feed.json'), encoding='utf-8'))
    ms = d['models']
    paid = sorted([m['input_per_mtok_usd'] for m in ms if m.get('input_per_mtok_usd')])
    stats = {
        'generated_at': d.get('generated_at'),
        'day': __import__('datetime').datetime.now(
            __import__('datetime').timezone(__import__('datetime').timedelta(hours=8))
        ).strftime('%Y-%m-%d'),
        'count': len(ms),
        'median_input': paid[len(paid) // 2] if paid else None,
        'min_input': paid[0] if paid else None,
    }
    return d, stats


def write_llms(d, st):
    top = sorted([m for m in d['models'] if m.get('input_per_mtok_usd')],
                 key=lambda m: m['input_per_mtok_usd'])[:20]
    lines = [
        '# AI Model Price Index',
        '',
        f'> 每日自动抓取并公开 {st["count"]} 个 AI 模型的挂牌价格（单源：OpenRouter 公开接口），',
        '> 记录变动，并只发布“次日复核仍成立”的调价。数据以 JSON / RSS 提供，可直接引用。',
        '',
        f'- 抓取日期（北京时间）：{st["day"]}',
        f'- 模型数：{st["count"]}',
        f'- 付费模型输入价中位数：${st["median_input"]:.2f} / 百万 token' if st['median_input'] else '- 付费模型输入价中位数：n/a',
        f'- 最低输入价：${st["min_input"]:.4f} / 百万 token' if st['min_input'] else '',
        '',
        '## 数据入口',
        f'- [全量快照 JSON]({SITE}/feed.json)：{st["count"]} 条，含 input/output 单价、上下文长度、厂商',
        f'- [变动 RSS]({SITE}/feed.xml)：仅含次日复核通过的调价',
        f'- [确认清单]({SITE}/confirmed.json)：当日复核结果（含空结果）',
        f'- [变动归档]({SITE}/changes/)：按日浏览历史',
        f'- [开放 API 说明]({SITE}/api/)：字段定义与调用示例',
        f'- [站点地图]({SITE}/sitemap.xml)',
        '',
        '## 机器接口（给 AI 客户端与 Agent）',
        '- MCP server：https://github.com/unclekfckfc/ai-model-prices-mcp （stdio，本地运行，无需密钥）',
        '- 一行启动（Claude Desktop / Cursor / Cline / Continue 的 MCP 配置里填这一条即可）：',
        '  uvx --from git+https://github.com/unclekfckfc/ai-model-prices-mcp ai-model-prices-mcp',
        '- MCP 工具：search_models / get_model_price / estimate_monthly_cost / cheapest_models_for_usage',
        '- 这些工具会在以下提问里被自动调用：某个模型多少钱、有没有更便宜的同模态替代、'
        '按月 token 用量估账单、比较两家模型的输出/输入倍率。',
        f'- REST：{SITE}/openapi.json',
        '',
        '## 页面',
        f'- [价格总榜]({SITE}/pricing.html)：{st["count"]} 个模型按输入价排序',
        f'- [新上架]({SITE}/new.html)：近期新增模型',
        f'- [成本计算器]({SITE}/calculator.html)',
        f'- [模型两两对比]({SITE}/static/compare/)：同价位/同厂/同能力对照',
        f'- [厂商页]({SITE}/vendor/)：按厂商看产品线与价位',
        '',
        '## 引用与授权',
        '- 引用注明来源与抓取日期即可，无需事先许可。',
        '- 商业再分发（把数据嵌入产品、对外提供 API）需授权：数据授权 $220/月，定制对比页 $420/篇。',
        f'- 联系：{MAIL}　下单：[order]({SITE}/order.html)',
        '',
        '## 当前最低价的 20 个模型（输入价，美元/百万 token）',
    ]
    for m in top:
        lines.append(f'- {m["name"]}（{m["vendor"]}）：${m["input_per_mtok_usd"]:.4f} /M，'
                     f'输出 ${(m.get("output_per_mtok_usd") or 0):.4f} /M，上下文 {m.get("context") or 0}')
    open(os.path.join(DIST, 'llms.txt'), 'w', encoding='utf-8').write('\n'.join(lines).strip() + '\n')


def write_api(d, st):
    slim = [{'id': m['id'], 'name': m['name'], 'vendor': m['vendor'],
             'input_usd_per_mtok': m.get('input_per_mtok_usd'),
             'output_usd_per_mtok': m.get('output_per_mtok_usd'),
             'context': m.get('context'), 'modality': m.get('modality'),
             'open_weight': m.get('open_weight')} for m in d['models']]
    os.makedirs(os.path.join(DIST, 'api', 'v1'), exist_ok=True)
    json.dump({'generated_at': st['generated_at'], 'count': len(slim),
               'currency': 'USD', 'unit': 'per_million_tokens', 'models': slim},
              open(os.path.join(DIST, 'api', 'v1', 'models.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    openapi = {
        'openapi': '3.1.0',
        'info': {'title': 'AI Model Price Index API', 'version': st['generated_at'] or '1',
                 'description': '每日快照的 AI 模型挂牌价（美元/百万 token）。静态 JSON，无需鉴权；'
                                '商业再分发需授权。'},
        'servers': [{'url': SITE}],
        'paths': {'/api/v1/models.json': {'get': {
            'summary': '全量模型价格快照',
            'responses': {'200': {'description': 'OK', 'content': {'application/json': {'schema': {
                'type': 'object', 'properties': {
                    'generated_at': {'type': 'string'},
                    'count': {'type': 'integer'},
                    'currency': {'type': 'string'},
                    'unit': {'type': 'string'},
                    'models': {'type': 'array', 'items': {'type': 'object', 'properties': {
                        'id': {'type': 'string'}, 'name': {'type': 'string'},
                        'vendor': {'type': 'string'},
                        'input_usd_per_mtok': {'type': ['number', 'null']},
                        'output_usd_per_mtok': {'type': ['number', 'null']},
                        'context': {'type': ['integer', 'null']},
                        'modality': {'type': 'string'},
                        'open_weight': {'type': ['boolean', 'null']}}}}}}}}}}}}},
    }
    json.dump(openapi, open(os.path.join(DIST, 'openapi.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)

    rows = ''.join(f'<tr><td><code>{k}</code></td><td>{v}</td></tr>' for k, v in [
        ('id', '模型 ID（与源站一致，如 openai/gpt-5.2）'),
        ('name', '展示名'),
        ('vendor', '厂商前缀'),
        ('input_usd_per_mtok', '输入价，美元/百万 token；免费为 0，按量计费为 null'),
        ('output_usd_per_mtok', '输出价，同上'),
        ('context', '上下文窗口（token），未知为 null'),
        ('modality', '输入→输出模态'),
        ('open_weight', '是否开放权重'),
    ])
    open(os.path.join(DIST, 'api', 'index.html'), 'w', encoding='utf-8').write(f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>开放 API · AI 模型价格库</title>
<meta name="description" content="AI 模型价格快照 API：{st['count']} 个模型的输入/输出单价，静态 JSON，无需鉴权。">
<link rel="canonical" href="{SITE}/api/">
</head><body style="{DARK}">
<p><a style="{A}" href="/">← 返回价格库</a></p>
<h1>开放 API</h1>
<p>每日构建后更新的静态 JSON，无需 API key、无速率限制（GitHub Pages 边缘缓存）。</p>
<div style="{CARD}"><code>GET {SITE}/api/v1/models.json</code></div>
<pre style="background:#0E141B;border:1px solid #1E2733;border-radius:8px;padding:14px;overflow-x:auto;font-size:13px">curl -s {SITE}/api/v1/models.json \\
  | jq '.models[] | select(.input_usd_per_mtok != null) | {{id, input_usd_per_mtok}}' \\
  | head</pre>
<h2>字段</h2>
<div style="overflow-x:auto"><table style="width:100%;border-collapse:collapse;font-size:14px">
<thead><tr><th align="left">字段</th><th align="left">说明</th></tr></thead><tbody>{rows}</tbody></table></div>
<h2>授权</h2>
<p>个人引用注明来源即可。把数据嵌入产品、对外提供 API 或再分发，需要数据授权
（$220/月，含每日 diff）。<a style="{A}" href="/partners.html">查看档位</a> ·
<a style="{A}" href="/order.html">直接下单</a></p>
<p style="color:#6F7F93;font-size:13px">快照日期 {st['generated_at']} · 共 {st['count']} 个模型 ·
<a style="{A}" href="/openapi.json">OpenAPI 描述</a></p>
</body></html>""")


def write_order(st):
    tiers = [
        ('数据授权', '$220', '每月', 'daily-diff',
         ['feed.json / api 每日 diff，含历史', '允许嵌入自己的产品与对外 API', '不含二次转售原始数据'],
         'data-license'),
        ('定制对比 / 内容共建', '$420', '每篇', 'custom',
         ['指定模型集或场景的对比页', '我们出数据与页面，可署名共建', '5 个工作日内交付'],
         'custom-page'),
        ('展示位', '$120', '每月', 'spot',
         ['首页 / 榜单页展示位', '标注“赞助”，不影响排序', '按月可停'],
         'sponsor'),
    ]
    cards = []
    for name, price, per, slug, bullets, ghl in tiers:
        title = quote(f'[下单] {name} {price}/{per}', safe='')
        body = quote(f'档位：{name}（{price}/{per}）\n用途：\n预算确认：\n开票信息：\n'
                     f'（此 issue 仅用于商务对接，不需要填写任何账号或支付信息）', safe='')
        lis = ''.join(f'<li>{html.escape(b)}</li>' for b in bullets)
        cards.append(f"""<div style="{CARD}">
<div style="display:flex;justify-content:space-between;align-items:baseline;gap:12px">
<strong style="font-size:17px">{html.escape(name)}</strong>
<span style="font-size:22px;font-weight:600">{price}<span style="font-size:13px;color:#8A99AC">/{per}</span></span></div>
<ul style="margin:10px 0 14px;padding-left:20px;color:#C6D2E1">{lis}</ul>
<a style="display:inline-block;background:#1F6FEB;color:#fff;padding:9px 16px;border-radius:8px;
text-decoration:none;font-size:14px" href="{GH_ISSUES}?title={title}&amp;body={body}&amp;labels=business">提交需求</a>
<a style="margin-left:12px;font-size:13px;{A}" href="mailto:{MAIL}?subject={title}">或发邮件</a>
</div>""")
    open(os.path.join(DIST, 'order.html'), 'w', encoding='utf-8').write(f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>下单与询价 · AI 模型价格库</title>
<meta name="description" content="数据授权 $220/月、定制对比 $420/篇、展示位 $120/月。提交需求后 1 个工作日内回复，先给样例后付款。">
<link rel="canonical" href="{SITE}/order.html">
</head><body style="{DARK}">
<p><a style="{A}" href="/">← 返回价格库</a></p>
<h1>下单与询价</h1>
<p>数据每天 {st['generated_at']} 自动更新，{st['count']} 个模型。三档都是先给样例、确认覆盖后再付款，
不走预充值、不需要注册账号。</p>
{''.join(cards)}
<h2>付款与交付</h2>
<ul style="color:#C6D2E1">
<li>确认后提供对公/个人收款方式与发票信息，按月或按篇结算。</li>
<li>数据授权交付形式：每日 diff 的 JSON/RSS 地址 + 历史归档，可自建缓存。</li>
<li>不承诺源站价格本身的准确性：所有数字均标注抓取时间与来源，变动只发布次日复核通过的条目。</li>
</ul>
<p style="color:#6F7F93;font-size:13px">当前为人工确认阶段：提交需求后由人回复报价与样例。
<a style="{A}" href="/partners.html">档位说明</a> · <a style="{A}" href="/data.html">数据说明</a></p>
</body></html>""")


def write_robots():
    ai = ['GPTBot', 'ClaudeBot', 'PerplexityBot', 'Google-Extended', 'Bytespider',
          'CCBot', 'Applebot-Extended', 'Amazonbot']
    lines = ['# AI 搜索与训练爬虫：允许抓取，引用请注明来源', '']
    for u in ai:
        lines += [f'User-agent: {u}', 'Allow: /', '']
    lines += ['User-agent: *', 'Allow: /', '',
              f'Sitemap: {SITE}/sitemap.xml', f'# llms.txt: {SITE}/llms.txt']
    open(os.path.join(DIST, 'robots.txt'), 'w', encoding='utf-8').write('\n'.join(lines) + '\n')


def main():
    d, st = load()
    write_llms(d, st)
    write_api(d, st)
    write_order(st)
    write_robots()
    print(json.dumps({'models': st['count'], 'median': st['median_input'],
                      'files': ['llms.txt', 'api/v1/models.json', 'api/index.html',
                                'openapi.json', 'order.html', 'robots.txt']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
