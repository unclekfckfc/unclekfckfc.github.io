#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按真实用量算月成本的「选型页」：/picks/<场景>.html

每页一个具体工作负载（输入/输出 token、月调用次数明示为假设），用当日挂牌价排出
月成本最低的 12 个模型。这是价格库唯一别人抄不走的内容：同一套假设 + 每天变化的价格。

生成后把新 URL 追加进 dist/sitemap.xml（gen.py 生成 sitemap 在它之前）。
路径前缀 BASE_PATH 未注入时，直接从 SITE_URL 推导，避免 CI 漏传环境变量。
"""
import json, os, re, html, datetime
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, 'dist')
SITE = os.environ.get('SITE_URL', 'https://aimodelprice.com').rstrip('/')
BASE = os.environ.get('BASE_PATH', '').rstrip('/') or urlparse(SITE).path.rstrip('/')

# slug, 名称, 每次输入 token, 每次输出 token, 月调用次数, 为什么是这个量级
SCENARIOS = [
    ('customer-support', '客服问答', 800, 300, 200000,
     '单轮客服约 800 token 上下文、300 token 回复，日均 6,600 次'),
    ('rag-qa', 'RAG 知识库问答', 8000, 400, 100000,
     '检索 5-8 段文档拼进上下文，答案短'),
    ('doc-summary', '长文档摘要', 20000, 800, 5000,
     '一份 40 页 PDF 约 2 万 token，日均 160 份'),
    ('code-completion', '代码补全 / 改 bug', 3000, 500, 60000,
     '仓库片段 + 指令，日均 2,000 次'),
    ('long-context', '长文分析（合同/研报）', 60000, 1200, 2000,
     '10 万字级别输入，日均 65 次'),
    ('batch-classify', '批量分类 / 打标', 1500, 20, 500000,
     '输出极短，输入为主，日均 1.7 万条'),
    ('content-gen', '内容生成（短文/文案）', 600, 1200, 40000,
     '提示短、产出长'),
    ('translation', '翻译（中英互译）', 2500, 2500, 30000,
     '输入输出大致对等'),
    ('agent-loop', '多轮 Agent / 工具调用', 12000, 1500, 20000,
     '带历史的多轮，上下文累积'),
]


def slugify(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def money(x):
    if x is None:
        return '—'
    if x >= 10000:
        return '$%.1fk' % (x / 1000)
    if x >= 100:
        return '$%.0f' % x
    if x >= 1:
        return '$%.1f' % x
    return '$%.2f' % x


def load():
    d = json.load(open(os.path.join(DIST, 'feed.json'), encoding='utf-8'))
    return d['models'], d.get('generated_at')


def rank(ms, tin, tout, calls):
    rows = []
    for m in ms:
        pin, pout = m.get('input_per_mtok_usd'), m.get('output_per_mtok_usd')
        if not pin or not pout:   # 免费档不参与排序：额度/限速与付费档不可比
            continue
        if (m.get('context') or 0) < tin:
            continue
        per_call = tin / 1e6 * pin + tout / 1e6 * pout
        rows.append({'m': m, 'per_call': per_call, 'month': per_call * calls})
    rows.sort(key=lambda r: r['month'])
    return rows


def page(slug, name, tin, tout, calls, why, rows, day):
    top = rows[:12]
    cheapest = rows[0]
    openw = next((r for r in rows[:12]
                  if r['m'].get('open_weight') and r is not cheapest
                  and r['month'] <= cheapest['month'] * 3), None)
    dear = rows[-1]
    trs = ''
    for i, r in enumerate(top, 1):
        m = r['m']
        ms = slugify(m['id'])
        f = os.path.join(DIST, 'static', 'models', ms + '.html')
        link = f'<a href="{BASE}/static/models/{ms}.html">{html.escape(m["name"])}</a>' \
            if os.path.isfile(f) else html.escape(m['name'])
        trs += (f'<tr><td>{i}</td><td>{link}</td><td>{money(r["month"])}</td>'
                f'<td>{money(r["per_call"] * 1000)}</td>'
                f'<td>${m["input_per_mtok_usd"]:.3f}</td>'
                f'<td>${m["output_per_mtok_usd"]:.3f}</td>'
                f'<td>{(m.get("context") or 0)//1000}k</td></tr>')
    ratio = dear['month'] / cheapest['month'] if cheapest['month'] else 1
    ow = (f"<p><strong>要开放权重：</strong>{html.escape(openw['m']['name'])}，"
          f"月成本 {money(openw['month'])}，比最省贵 {money(openw['month'] - cheapest['month'])}。</p>"
          if openw else '')
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{name}用哪个模型最省：{day} 实测排价</title>
<meta name="description" content="{name}按每次 {tin} 输入 / {tout} 输出 token、月 {calls} 次调用计算，{day} 挂牌价下最省的是 {html.escape(cheapest['m']['name'])}（月 {money(cheapest['month'])}）。含 12 个候选每月成本对照。">
<link rel="canonical" href="{SITE}/picks/{slug}.html">
<script type="application/ld+json">{{{{"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[
{{"{{"@type":"ListItem","position":1,"name":"AI 模型价格库","item":"{SITE}/"}},
{{"{{"@type":"ListItem","position":2,"name":"选型","item":"{SITE}/picks/"}},
{{"{{"@type":"ListItem","position":3,"name":"{name}","item":"{SITE}/picks/{slug}.html"}}]}}</script>
<style>
body{{{{background:#0B0F14;color:#E6EDF7;font:15px/1.75 system-ui,-apple-system,"Segoe UI",sans-serif;max-width:960px;margin:0 auto;padding:36px 20px}}}}
a{{{{color:#5AB0FF;text-decoration:none}}}}h1{{{{font-size:26px;line-height:1.35}}}}
table{{{{width:100%;border-collapse:collapse;font-size:14px;margin:16px 0}}}}
th,td{{{{text-align:left;padding:8px 6px;border-bottom:1px solid #1E2733}}}}
th{{{{color:#8A99AC;font-weight:500;font-size:13px}}}}
.box{{{{background:#121821;border:1px solid #1E2733;border-radius:10px;padding:14px 18px;margin:16px 0}}}}
.muted{{{{color:#8A99AC;font-size:13px}}}}
</style></head><body>
<p class="muted"><a href="{BASE}/">AI 模型价格库</a> / <a href="{BASE}/picks/">选型</a> / {name}</p>
<h1>{name}用哪个模型最省：{html.escape(cheapest['m']['name'])}，月 {money(cheapest['month'])}</h1>
<p class="muted">按 {day} 的挂牌价算：月成本从 {money(cheapest['month'])} 到 {money(dear['month'])}。
差距主要来自输出价和上下文要求，不是单价排名。</p>
<div class="box"><strong>计算假设</strong>
<table><tbody>
<tr><td>每次输入</td><td>{tin:,} token</td></tr>
<tr><td>每次输出</td><td>{tout:,} token</td></tr>
<tr><td>月调用</td><td>{calls:,} 次</td></tr>
<tr><td>依据</td><td>{why}</td></tr>
<tr><td>上下文下限</td><td>{tin:,} token（装不下就不进候选）</td></tr>
</tbody></table></div>
<h2 style="font-size:19px">12 个候选的月成本</h2>
<div style="overflow-x:auto"><table><thead><tr><th>#</th><th>模型</th><th>月成本</th>
<th>每千次</th><th>输入 $/M</th><th>输出 $/M</th><th>上下文</th></tr></thead><tbody>{trs}</tbody></table></div>
<h2 style="font-size:19px">怎么读这张表</h2>
<div class="box">
<p><strong>最省：</strong>{html.escape(cheapest['m']['name'])}，月 {money(cheapest['month'])}；
<strong>最贵：</strong>{html.escape(dear['m']['name'])}，{money(dear['month'])}。</p>
{ow}
<p class="muted">只按付费挂牌价算：免费档（$0）不参与排序，因为额度与限速不可比；
也不含缓存命中与批处理折扣——各家规则不同，混进来会让对比失真。</p>
</div>
<h2 style="font-size:19px">价格随源站每天变</h2>
<p>本页每天 09:17 自动重算：抓价 → 按同一套假设重排 → 重新生成。历史变动见
<a href="{BASE}/changes/">变动归档</a>，只记录“次日复核仍成立”的调价。自己改参数算：
<a href="{BASE}/calculator.html">成本计算器</a>；全量清单：<a href="{BASE}/pricing.html">价格总榜</a>。</p>
<p class="muted">数据源 OpenRouter 公开接口 · 快照 {day} · 共 {len(rows)} 个候选满足上下文要求</p>
</body></html>"""


def main():
    ms, gen = load()
    day = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d')
    out = os.path.join(DIST, 'picks')
    os.makedirs(out, exist_ok=True)
    cards, urls, made = [], [], 0
    for slug, name, tin, tout, calls, why in SCENARIOS:
        rows = rank(ms, tin, tout, calls)
        if len(rows) < 5:
            print('skip', slug, 'candidates', len(rows))
            continue
        open(os.path.join(out, slug + '.html'), 'w', encoding='utf-8').write(
            page(slug, name, tin, tout, calls, why, rows, day))
        urls.append(f'{SITE}/picks/{slug}.html')
        c = rows[0]
        cards.append(f"<li style='margin:12px 0'><a href='{BASE}/picks/{slug}.html'>{name}</a>"
                     f"<span class='muted'> · 最省 {html.escape(c['m']['name'])} · 月 {money(c['month'])}</span></li>")
        made += 1

    open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>选型：按真实用量算月成本 · AI 模型价格库</title>
<meta name="description" content="9 个常见工作负载，按每次输入/输出 token 与月调用量算出各模型月成本，{day} 更新。">
<link rel="canonical" href="{SITE}/picks/">
<style>body{{{{background:#0B0F14;color:#E6EDF7;font:15px/1.75 system-ui,-apple-system,"Segoe UI",sans-serif;max-width:900px;margin:0 auto;padding:36px 20px}}}}
a{{{{color:#5AB0FF;text-decoration:none}}}}.muted{{{{color:#8A99AC;font-size:13px}}}}</style>
</head><body>
<p class="muted"><a href="{BASE}/">AI 模型价格库</a> / 选型</p>
<h1>按真实用量算：你的场景该用哪个模型</h1>
<p class="muted">每个场景都写明了输入/输出 token 和月调用量的假设，不是“最低单价”榜。
单价最低的模型经常不是月账单最低的——输出价和上下文要求会改写排序。{day} 更新。</p>
<ul style="font-size:16px">{''.join(cards)}</ul>
<p class="muted">想按自己的量算：<a href="{BASE}/calculator.html">成本计算器</a> ·
<a href="{BASE}/pricing.html">价格总榜</a> · <a href="{BASE}/changes/">变动归档</a></p>
</body></html>""")
    urls.insert(0, f'{SITE}/picks/')

    sm = os.path.join(DIST, 'sitemap.xml')
    xml = open(sm, encoding='utf-8').read()
    add = ''.join(f'<url><loc>{u}</loc><priority>0.9</priority></url>\n' for u in urls
                  if u not in xml)
    xml = xml.replace('</urlset>', add + '</urlset>')
    open(sm, 'w', encoding='utf-8').write(xml)

    print(json.dumps({'pages': made, 'urls_added': add.count('<url>'),
                      'sitemap_total': xml.count('<loc>')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
