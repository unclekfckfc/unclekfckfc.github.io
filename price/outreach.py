#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自动谈合作：为 20 家目标生成可直接发送的外联邮件（含当日真实数据）。

输入：dist/feed.json（模型与价格）、dist/confirmed.json（次日确认清单）
输出：dist/outreach/index.html（内部索引，noindex）、dist/outreach/<slug>.md

不代替发送：邮箱/表单要人点，脚本只把“说什么”准备好。
"""
import json, os, html, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, 'dist')
SITE = os.environ.get('SITE_URL', 'https://aimodelprice.com').rstrip('/')

TARGETS = [
    ('requesty', 'Requesty', 'A', '做模型路由，需要一个可引用的第二方价格口径来支撑比价页', '官网表单 / X', 'en'),
    ('martian', 'Martian', 'A', '主打自动选最合适的模型，价格对比是它对外解释成本的核心', '官网表单', 'en'),
    ('unify', 'Unify', 'A', '路由器产品，对外展示价格差异能直接说明路由价值', '官网 / GitHub', 'en'),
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


def stats():
    n = 0
    median = None
    cheapest = None
    conf = []
    p = os.path.join(DIST, 'feed.json')
    if os.path.isfile(p):
        d = json.load(open(p, encoding='utf-8'))
        ms = d.get('models') or d.get('data') or []
        n = len(ms)
        paid = sorted([m['input_per_mtok_usd'] for m in ms
                       if m.get('input_per_mtok_usd')], key=lambda x: x)
        if paid:
            median = paid[len(paid) // 2]
            cheapest = paid[0]
    q = os.path.join(DIST, 'confirmed.json')
    if os.path.isfile(q):
        conf = json.load(open(q, encoding='utf-8')).get('confirmed', [])
    return n, median, cheapest, conf


def money(x):
    if x is None:
        return 'n/a'
    if x < 0.01:
        return '$%.4f' % x
    return '$%.2f' % x


def body(t, n, median, cheapest, conf, day):
    slug, name, cat, why, entry, lang = t
    if cat == 'A':
        return f"""Subject: Daily price-change feed for {n} LLM APIs (free to cite)

Hi {name} team,

I run {SITE.split('//')[-1]} — a daily snapshot of list prices for {n} models
sourced from OpenRouter's public API. Median paid input price today is {money(median)}/M.

What may be useful to you: a machine-readable feed of price changes, not a scrape.
Each change is only published after it still holds the next day, so one-hour
source fluctuations don't show up as "price drops".

  Feed: {SITE}/feed.xml  (RSS)   {SITE}/feed.json  (full snapshot)
  Change log: {SITE}/changes/

If a price table inside {name} is currently maintained by hand, I can supply
either a daily diff feed (licensed, $220/mo) or a one-off comparison page
($420) for your docs. Happy to send a week of diffs first so you can check
the coverage before paying anything.

Reply here if you want the sample; I'll send the last 7 days as JSON.

— ModelPrice
"""
    if cat == 'B':
        return f"""主题：{name} 的模型价格表，要不要接一个自动源

你好，

我维护一个 AI 模型价格库：{n} 个模型的挂牌价，每天 09:17 自动抓取、自动生成页面、自动记录变动。

一个可能对你有用的点：变动只发“第二天价格还是这个数”的条目，源站一小时内抖来抖去的值不会被当成降价写进去。当日输入价中位 {money(median)}/M，最低 {money(cheapest)}/M。

  变动 RSS：{SITE}/feed.xml
  全量快照：{SITE}/feed.json
  变动归档：{SITE}/changes/

如果 {name} 里的价格提示现在是手工维护的，可以直接接这个源；也可以按你们的场景定制一页对比（选型页 / 成本说明页）。我可以先免费给一周的 diff，你看覆盖够不够再谈钱。

需要样例的话回我一句，我把最近 7 天的 JSON 发过去。

— ModelPrice
"""
    return f"""主题：一份可直接引用的 AI 模型价格变动数据（{n} 个模型，每日更新）

你好，

我做一个 AI 模型价格库，每天自动抓 {n} 个模型的挂牌价并记录涨跌，变动只发布“次日复核仍成立”的条目，避免把源站短时抖动写成“降价”。

最近一次确认记录：{day}，{len(conf)} 条。

对选题可能有用的是：不用自己抓，直接拿到结构化历史——
  变动归档（按日）：{SITE}/changes/
  RSS：{SITE}/feed.xml
  全量快照：{SITE}/feed.json

引用只需注明来源。如果你们需要固定节奏的素材（比如每周一份变动摘要，或某个模型的价格曲线），我也可以按篇/按周提供，价格从 $420/篇 起。

需要的话我先把本周的变动清单发你。

— ModelPrice
"""


def main():
    n, median, cheapest, conf = stats()
    day = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d')
    out = os.path.join(DIST, 'outreach')
    os.makedirs(out, exist_ok=True)
    rows = []
    for t in TARGETS:
        slug, name, cat, why, entry, lang = t
        txt = body(t, n, median, cheapest, conf, day)
        md = (f"# {name}（优先级 {cat}）\n\n"
              f"- 为什么找它：{why}\n"
              f"- 触达入口：{entry}\n"
              f"- 语言：{'英文' if lang == 'en' else '中文'}\n"
              f"- 生成时间：{day}\n\n"
              f"```\n{txt}\n```\n")
        open(os.path.join(out, slug + '.md'), 'w', encoding='utf-8').write(md)
        rows.append((cat, name, why, entry, slug))
    rows.sort()
    trs = ''.join(
        f"<tr><td>{c}</td><td>{html.escape(nm)}</td><td>{html.escape(w)}</td>"
        f"<td>{html.escape(e)}</td><td><a href='/{s}.md'>文案</a></td></tr>"
        for c, nm, w, e, s in rows)
    open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(
        "<!doctype html><html lang=zh-CN><meta charset=utf-8><title>外联文案（内部）</title>"
        "<meta name=viewport content='width=device-width,initial-scale=1'>"
        "<meta name=robots content=noindex>"
        "<body style='font:15px/1.7 system-ui;max-width:1000px;margin:40px auto;padding:0 20px;background:#0B0F14;color:#E6EDF7'>"
        f"<h1>外联文案 · {day}</h1>"
        "<p style='color:#8A99AC'>每天构建自动生成，内含当日真实数据（模型数、中位价、确认变动）。"
        "邮件正文直接复制，发送仍需人工点一次。</p>"
        f"<div style='overflow-x:auto'><table style='width:100%;border-collapse:collapse;font-size:14px'>"
        "<thead><tr><th>优先级</th><th>目标</th><th>为什么找它</th><th>入口</th><th></th></tr></thead>"
        f"<tbody>{trs}</tbody></table></div>"
        "<p style='color:#6F7F93;font-size:13px'>本页 noindex，不会被搜索引擎收录。</p></body></html>")
    print(json.dumps({'targets': len(TARGETS), 'models': n, 'median': median, 'confirmed': len(conf)},
                     ensure_ascii=False))


if __name__ == '__main__':
    main()
