#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自动谈合作：为 20 家目标生成可直接发送的外联邮件 + 一键复制/发信页。

输入：dist/feed.json、dist/confirmed.json
输出：dist/outreach/index.html（今日 5 家优先）
      dist/outreach/<slug>.html（单家发信页：复制正文 / mailto 直发）
      dist/outreach/<slug>.md（纯文本留档）

邮件内容每天按当日真实数据重写；发送动作不代做（需要邮箱凭据）。
"""
import json, os, html, datetime
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, 'dist')
SITE = os.environ.get('SITE_URL', 'https://aimodelprice.com').rstrip('/')
# 站点根（audit / answers 在仓库根层级，不在 /price/site 下）
ROOT = SITE.split('/price/')[0].rstrip('/')
REPORT = ROOT + '/audit/report/'
CASE = ROOT + '/audit/case/'
AUDIT = ROOT + '/audit/'

TARGETS = [
    ('requesty', 'Requesty', 'A', '做模型路由，需要一个可引用的第二方价格口径来支撑比价页', '官网表单 / X', 'en'),
    ('martian', 'Martian', 'A', '主打自动选最合适的模型，价格对比是它对外解释成本的核心', '官网表单', 'en'),
    ('unify', 'Unify', 'A', '路由器产品，对外展示价格差异能直接说明路由价值', '官网表单', 'en'),
    ('portkey', 'Portkey', 'A', 'LLM 网关，客户最常问“换模型能省多少”', 'GitHub issue / 官网', 'en'),
    ('litellm', 'LiteLLM (BerriAI)', 'A', '开源网关，配置里自带价格表且需要持续维护', 'GitHub issue', 'en'),
    ('helicone', 'Helicone', 'A', '观测与成本看板，价格表是它的基础设施', 'GitHub / 官网', 'en'),
    ('langfuse', 'Langfuse', 'A', '成本归因需要可信的价格来源', 'GitHub / 官网', 'en'),
    ('openrouter', 'OpenRouter', 'A', '源站本身；作为交叉校验与引用背书素材，不推销数据', '官网联系表单', 'en'),
    ('dify', 'Dify', 'B', '应用编排里要选模型，用户天天问价格', 'GitHub issue / 社区', 'zh'),
    ('fastgpt', 'FastGPT', 'B', '知识库场景对上下文价格敏感', 'GitHub issue', 'zh'),
    ('ragflow', 'RAGFlow', 'B', '长文档场景，上下文单价直接决定成本', 'GitHub issue', 'zh'),
    ('lobechat', 'LobeChat', 'B', '客户端模型列表需要价格提示', 'GitHub issue', 'zh'),
    ('coze', '扣子 / Coze 生态', 'B', '插件市场类开发者工具需要统一价格口径', '官方社区', 'zh'),
    ('siliconflow', '硅基流动 SiliconFlow', 'B', '自身有定价，需要第三方口径做竞品对比', '官网商务', 'zh'),
    ('qbitai', '量子位', 'C', '常写“某模型降价”，缺结构化历史可引', '官网投稿 / 联系', 'zh'),
    ('jiqizhixin', '机器之心', 'C', '需要可追溯的价格变动素材', '官网', 'zh'),
    ('infoq', 'InfoQ 中国', 'C', '技术选型类选题需要横向价格数据', '官网', 'zh'),
    ('36kr', '36 氪 AI 频道', 'C', '商业化视角的比价选题', '官网', 'zh'),
    ('broker', '券商 TMT 研究团队', 'C', '模型成本是 AI 应用毛利的关键变量', '机构总机 / 官网（不猜个人邮箱）', 'zh'),
    ('newsletter', '独立 AI 投研 Newsletter', 'C', '每周需要一份价格变动摘要', 'Substack / X', 'zh'),
]

# 今日优先发的 5 家：网关/路由类优先（最缺第三方价格口径）
PRIORITY = ['litellm', 'portkey', 'langfuse', 'helicone', 'requesty',
            'dify', 'unify', 'martian', 'siliconflow', 'fastgpt']


def stats():
    n, median, cheapest, conf = 0, None, None, []
    p = os.path.join(DIST, 'feed.json')
    if os.path.isfile(p):
        d = json.load(open(p, encoding='utf-8'))
        ms = d.get('models', [])
        n = len(ms)
        paid = sorted([m['input_per_mtok_usd'] for m in ms if m.get('input_per_mtok_usd')])
        if paid:
            median, cheapest = paid[len(paid) // 2], paid[0]
    q = os.path.join(DIST, 'confirmed.json')
    if os.path.isfile(q):
        conf = json.load(open(q, encoding='utf-8')).get('confirmed', [])
    return n, median, cheapest, conf


def money(x):
    return 'n/a' if x is None else ('$%.4f' % x if x < 0.01 else '$%.2f' % x)


def top_moves(conf, k=3):
    """取当日涨跌幅最大的几条，用作邮件里的可核查事实。"""
    rows = []
    for c in conf:
        ch = c.get('pct', c.get('change_pct'))
        if ch is None:
            continue
        rows.append((abs(ch), c.get('name') or c.get('id', '?'), ch))
    rows.sort(reverse=True)
    return rows[:k]


def body(t, n, median, cheapest, conf, day):
    slug, name, cat, why, entry, lang = t
    moves = top_moves(conf)
    if moves:
        mv_en = '; '.join(f"{nm} {ch:+.1f}%" for _, nm, ch in moves)
        mv_zh = '；'.join(f"{nm} {ch:+.1f}%" for _, nm, ch in moves)
        fact_en = (f"To show how fast the numbers move: yesterday {len(conf)} confirmed changes "
                   f"(only changes that still hold the next day get published). Biggest: {mv_en}.")
        fact_zh = (f"价格动得有多快：昨天有 {len(conf)} 条通过次日复核的调价"
                   f"（只有第二天仍成立的才发布）。幅度最大：{mv_zh}。")
    else:
        fact_en = "Changes are published only after they still hold the next day, so quiet days are published as empty."
        fact_zh = "变动只发布次日复核仍成立的条目；没有变动的日子会公开发布为空，方便核对口径。"

    if cat == 'A':
        reason_en = {
            'requesty': 'a second-party price source gives your routing comparisons something citable',
            'martian': 'your pitch is picking the right model, and cost is the axis users understand fastest',
            'unify': 'showing the price gap is the shortest way to explain what routing buys',
            'portkey': '"how much would I save on a cheaper model" is the question your users keep asking',
            'litellm': 'your config already carries a price table, and keeping it current is ongoing work',
            'helicone': 'cost dashboards need a price source that is updated daily and citable',
            'langfuse': 'cost attribution is only as good as the price table behind it',
            'openrouter': 'this is a cross-check of your own public catalog, not a pitch',
        }.get(slug, 'cost per workload is the question your users keep asking')
        return f"""Subject: A free 30-second cost report your users can run themselves

Hi {name} team,

The question your users keep asking is "what would this workload cost on a cheaper model?"
I built a small free tool that answers it in one page: monthly input tokens, output tokens,
current model — out comes nominal cost, retry-adjusted cost, and a 70/30 routed alternative
with the monthly and annual saving. No signup, runs entirely in the browser, data is today's
list prices for {n} models.

  Free report: {REPORT}
  Worked example (anonymized, formula in the footer): {CASE}

{fact_en}

Useful for {name}: {reason_en}. If you'd rather answer that question inside your own product,
the same numbers are available as a daily feed: {SITE}/feed.json (CC BY 4.0, free to cite).
No charge for the report page; I do paid cost audits when a team wants it done for them.

— ModelPrice
"""
    if cat == 'B':
        return f"""主题：{name} 的用户常问「换个模型能省多少」，这有个 30 秒出答案的免费工具

你好，

我维护一个 AI 模型价格库（{n} 个模型挂牌价，每日抓取、次日复核后发布），并做了一个免费的自助成本报告页：
填月输入 token、月输出 token、当前模型三个数，直接出名义成本、含重试成本、分层路由替代方案，
以及每月/每年能省多少。不用注册，全程在浏览器本地计算，数据是当日真实挂牌价。

  免费报告：{REPORT}
  脱敏样例（公式在页脚）：{CASE}

{fact_zh}

对 {name} 的用处：{why}。同样的数字也有每日 JSON 源（CC BY 4.0，可免费引用）：{SITE}/feed.json。
报告页本身免费；需要我替团队把账算完并给落地建议时，才有付费的成本体检。

— ModelPrice
"""
    return f"""主题：{day} 已复核的 AI 模型调价（{len(conf)} 条）+ 一个可复算的成本样例

你好，

我维护一个 AI 模型价格库，每天自动抓 {n} 个模型的挂牌价，变动只发布「次日复核仍成立」的条目，
避免把源站短时抖动写成「降价」。{fact_zh}

  变动归档（按日）：{SITE}/changes/
  已复核变动（JSON）：{SITE}/confirmed.json
  RSS：{SITE}/feed.xml

另有一个可直接引用、可复算的成本样例：月输入 400M、输出 120M、重试 8%，以 GPT-6.2-sol 为基线，
名义 $2,000.00/月、含重试 $2,160.00/月、分层路由 $643.20/月，月省 $1,516.80、年化 $18,201.60。
读者可以自己动手改参数验证：{REPORT}

引用只需注明来源与快照日期。

— ModelPrice
"""


PAGE = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>{name} · 外联文案</title>
<style>
body{{background:#0B0F14;color:#E6EDF7;font:15px/1.7 system-ui,-apple-system,"Segoe UI",sans-serif;max-width:820px;margin:0 auto;padding:32px 20px}}
a{{color:#5AB0FF;text-decoration:none}}
pre{{white-space:pre-wrap;background:#0E141B;border:1px solid #1E2733;border-radius:10px;padding:16px;font:13px/1.65 ui-monospace,SFMono-Regular,Menlo,monospace}}
.btn{{display:inline-block;background:#1F6FEB;color:#fff;border:0;border-radius:8px;padding:9px 15px;font-size:14px;cursor:pointer;margin-right:10px}}
.meta{{color:#8A99AC;font-size:13px;margin:6px 0 16px}}
</style></head><body>
<p><a href="./">← 今日 5 家</a></p>
<h1>{name}</h1>
<p class="meta">优先级 {cat} · 入口：{entry} · 为什么找它：{why}</p>
<p class="meta">生成于 {day}，数据为当日真实值（{n} 个模型）</p>
<button class="btn" onclick="cp()">复制主题+正文</button>
<a class="btn" style="background:#238636" href="{mailto}">用邮件客户端打开</a>
<p class="meta" id="ok" style="color:#3FB950;display:none">已复制，粘贴到邮件或表单即可</p>
<pre id="t">{txt}</pre>
<script>
function cp(){{navigator.clipboard.writeText(document.getElementById('t').textContent)
 .then(function(){{document.getElementById('ok').style.display='block';}});}}
</script>
</body></html>"""


def main():
    n, median, cheapest, conf = stats()
    day = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d')
    out = os.path.join(DIST, 'outreach')
    os.makedirs(out, exist_ok=True)

    order = {s: i for i, s in enumerate(PRIORITY)}
    pick = sorted(TARGETS, key=lambda t: (order.get(t[0], 99), t[0]))[:5]

    rows = []
    for t in TARGETS:
        slug, name, cat, why, entry, lang = t
        txt = body(t, n, median, cheapest, conf, day)
        head, rest = txt.split('\n', 1)
        subj = head.replace('Subject: ', '').replace('主题：', '')
        mailto = 'mailto:?subject=' + quote(subj) + '&body=' + quote(rest.lstrip('\n'))
        open(os.path.join(out, slug + '.html'), 'w', encoding='utf-8').write(
            PAGE.format(name=html.escape(name), cat=cat, entry=html.escape(entry),
                        why=html.escape(why), day=day, n=n, mailto=mailto,
                        txt=html.escape(txt)))
        open(os.path.join(out, slug + '.md'), 'w', encoding='utf-8').write(
            f"# {name}（优先级 {cat}）\n\n- 为什么找它：{why}\n- 触达入口：{entry}\n"
            f"- 语言：{'英文' if lang == 'en' else '中文'}\n- 生成时间：{day}\n\n```\n{txt}\n```\n")
        rows.append((cat, name, why, entry, slug))

    card = ''.join(
        f"<li style='margin:10px 0'><a href='{t[0]}.html'>{html.escape(t[1])}</a>"
        f"<span style='color:#8A99AC'> · {t[2]} · {html.escape(t[4])}</span></li>"
        for t in pick)
    table = ''.join(
        f"<tr><td>{c}</td><td><a href='{s}.html'>{html.escape(nm)}</a></td>"
        f"<td>{html.escape(w)}</td><td>{html.escape(e)}</td></tr>"
        for c, nm, w, e, s in sorted(rows))

    open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex">
<title>外联 · {day}</title>
<style>body{{background:#0B0F14;color:#E6EDF7;font:15px/1.75 system-ui,-apple-system,"Segoe UI",sans-serif;max-width:1000px;margin:0 auto;padding:36px 20px}}
a{{color:#5AB0FF;text-decoration:none}}table{{width:100%;border-collapse:collapse;font-size:14px}}
th,td{{text-align:left;padding:8px 6px;border-bottom:1px solid #1E2733}}</style>
</head><body>
<h1>今天发这 5 封 · {day}</h1>
<p style="color:#8A99AC">数据每天自动重写（{n} 个模型，付费输入价中位 {money(median)}/M，
今日确认调价 {len(conf)} 条）。点进去 → 复制 → 粘贴到邮件或表单。发送是你唯一要动手的一步。</p>
<ol style="font-size:16px">{card}</ol>
<p style="color:#6F7F93;font-size:13px">排期逻辑：网关/路由类优先（它们最缺第三方价格口径），中文产品其次，
媒体类放在有具体变动可讲的时候。本页 noindex。</p>
<h2 style="margin-top:32px;font-size:17px">全量 20 家</h2>
<div style="overflow-x:auto"><table><thead><tr><th>优先级</th><th>目标</th><th>为什么找它</th><th>入口</th></tr></thead>
<tbody>{table}</tbody></table></div>
</body></html>""")

    print(json.dumps({'targets': len(TARGETS), 'models': n, 'median': median,
                      'confirmed': len(conf), 'today': [t[0] for t in pick]}, ensure_ascii=False))


if __name__ == '__main__':
    main()
