#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AI 模型价格库 · 静态站点生成器

输入：data/or_raw.json（OpenRouter /api/v1/models 原始返回）
输出：
  dist/index.html            单文件应用（哈希路由，可直接发布）
  dist/static/models/*.html  每模型一页（SEO 长尾）
  dist/static/compare/*.html 两两对比页（SEO 长尾）
  dist/sitemap.xml robots.txt
"""
import json, os, re, html, datetime, statistics, collections

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, 'data', 'or_raw.json')
RAW2 = os.path.join(HERE, 'data', 'or_raw_2.json')  # 第二次抓取，用于剔除瞬时抖动
UNSTABLE = set()  # 两次抓取价格不一致的模型 slug，不计入变动
DIST = os.path.join(HERE, 'dist')
SITE = os.environ.get('SITE_URL', 'https://aimodelprice.com').rstrip('/')
SNAP = os.path.join(HERE, 'data', 'snapshots')
STAMP = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d %H:%M')
PCT = {}      # slug -> 输入价在付费模型中的百分位（越低越便宜）
DELTA = {}    # slug -> 与上次快照相比的变化文案  # 上线时用 SITE_URL= 覆盖
BASE = os.environ.get('BASE_PATH', '').rstrip('/')  # 部署在子路径时用 BASE_PATH=/sub 覆盖

VENDOR_CN = {
    'openai': 'OpenAI', 'anthropic': 'Anthropic', 'google': 'Google', 'meta': 'Meta',
    'meta-llama': 'Meta', 'deepseek': 'DeepSeek', 'qwen': '通义千问', 'mistralai': 'Mistral',
    'x-ai': 'xAI', 'z-ai': '智谱', 'moonshotai': '月之暗面', 'nvidia': 'NVIDIA',
    'amazon': 'Amazon', 'microsoft': 'Microsoft', 'cohere': 'Cohere', 'ai21': 'AI21',
    'perplexity': 'Perplexity', 'nousresearch': 'Nous', 'openrouter': 'OpenRouter',
}


def slug(s):
    s = s.lower().replace('/', '-')
    s = re.sub(r'[^a-z0-9\-]+', '-', s)
    return re.sub(r'-+', '-', s).strip('-')


def money(x):
    if x is None:
        return '按量'
    if x == 0:
        return '免费'
    if x < 0.01:
        return '$%.4f' % x
    if x < 1000:
        return '$%.2f' % x
    return '$%.1fk' % (x / 1000)


def price_num(m):
    return m['p'] if m['p'] is not None else 1e12


def load():
    raw = json.load(open(RAW, encoding='utf-8'))['data']
    out = []
    for m in raw:
        pr = m.get('pricing') or {}
        try:
            pin = float(pr.get('prompt') or 0) * 1e6
        except Exception:
            pin = 0.0
        if pin < 0:
            pin = None
        try:
            pout = float(pr.get('completion') or 0) * 1e6
        except Exception:
            pout = 0.0
        if pout < 0:
            pout = None
        try:
            preq = float(pr.get('request') or 0)
        except Exception:
            preq = 0.0
        arch = m.get('architecture') or {}
        mid = m['id']
        vendor = mid.split('/')[0].lstrip('~')
        out.append({
            'id': mid,
            's': slug(mid),
            'n': m.get('name') or mid,
            'v': vendor,
            'vc': VENDOR_CN.get(vendor, vendor),
            'p': round(pin, 4) if pin is not None else None,
            'c': round(pout, 4) if pout is not None else None,
            'r': preq,
            'x': m.get('context_length') or (m.get('top_provider') or {}).get('context_length') or 0,
            't': m.get('created') or 0,
            'm': arch.get('modality') or '',
            'ow': bool(m.get('is_open_weight')),
            'd': (m.get('description') or '').strip(),
        })
    out.sort(key=lambda z: (-z['t'], z['n']))
    # 稳定性门禁：同一天抓两次，价格对不上的模型视为源站抖动，不参与变动统计
    if os.path.isfile(RAW2):
        try:
            two = {x['id']: (x.get('pricing') or {}) for x in json.load(open(RAW2, encoding='utf-8'))['data']}
            for m in out:
                p2 = two.get(m['id'])
                if p2 is None:
                    UNSTABLE.add(m['s'])
                    continue
                try:
                    a2 = round(float(p2.get('prompt') or 0) * 1e6, 4)
                    b2 = round(float(p2.get('completion') or 0) * 1e6, 4)
                except Exception:
                    UNSTABLE.add(m['s'])
                    continue
                if (m['p'] is not None and abs(a2 - m['p']) > max(1e-4, m['p'] * 0.002)) or \
                   (m['c'] is not None and abs(b2 - m['c']) > max(1e-4, m['c'] * 0.002)):
                    UNSTABLE.add(m['s'])
        except Exception:
            pass
    return out


def probe(m):
    m = dict(m)
    m['d'] = m['d'][:150]
    return m


def load_prev():
    """上一次快照（按文件名倒序，跳过今天）"""
    if not os.path.isdir(SNAP):
        return None, None
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d')
    files = sorted(f for f in os.listdir(SNAP) if f.endswith('.json') and f[:-5] != today)
    if not files:
        return None, None
    f = files[-1]
    return json.load(open(os.path.join(SNAP, f), encoding='utf-8')), f[:-5]


def save_snap(models, prev=None):
    os.makedirs(SNAP, exist_ok=True)
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d')
    prev = prev or {}
    data = {}
    for m in models:
        if m['s'] in UNSTABLE and m['s'] in prev:
            data[m['s']] = prev[m['s']]      # 抖动的模型沿用上次快照值，避免制造假变动
        else:
            data[m['s']] = [m['p'], m['c']]
    json.dump(data, open(os.path.join(SNAP, today + '.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, separators=(',', ':'))


def build_deltas(models, prev, prev_day):
    if not prev:
        for m in models:
            DELTA[m['s']] = '首次建立价格基线'
        return
    for m in models:
        if m['s'] in UNSTABLE:
            DELTA[m['s']] = ''
            continue
        old = prev.get(m['s'])
        if old is None:
            DELTA[m['s']] = f'{prev_day} 之后新收录'
            continue
        op, oc = old[0], old[1]
        if op is None or m['p'] is None:
            DELTA[m['s']] = f'与 {prev_day} 快照一致'
            continue
        if abs(op - m['p']) < 1e-9 and abs((oc or 0) - (m['c'] or 0)) < 1e-9:
            DELTA[m['s']] = f'与 {prev_day} 快照一致'
        else:
            parts = []
            if abs(op - m['p']) > 1e-9:
                d = (m['p'] - op) / op * 100 if op else 0
                parts.append(f"输入价 {d:+.0f}%")
            if abs((oc or 0) - (m['c'] or 0)) > 1e-9:
                d = ((m['c'] or 0) - (oc or 0)) / oc * 100 if oc else 0
                parts.append(f"输出价 {d:+.0f}%")
            DELTA[m['s']] = '较 ' + prev_day + '：' + '、'.join(parts)


def build_pct(models):
    paid = sorted([m['p'] for m in models if m['p']])
    n = len(paid)
    for m in models:
        if not m['p'] or not n:
            PCT[m['s']] = None
            continue
        lo = sum(1 for x in paid if x < m['p'])
        PCT[m['s']] = round(lo / n * 100)


def stats(models):
    paid = [m for m in models if m['p']]
    pins = sorted(m['p'] for m in paid)
    return {
        'n': len(models),
        'paid': len(paid),
        'free': sum(1 for m in models if m['p'] == 0),
        'variable': sum(1 for m in models if m['p'] is None),
        'median': statistics.median(pins) if pins else 0,
        'cheapest': min(paid, key=lambda z: price_num(z)) if paid else models[0],
        'new30': sum(1 for m in models if m['t'] and m['t'] > (datetime.datetime.now().timestamp() - 30 * 86400)),
    }


CSS = """
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;background:#0B0F14;color:#E6EDF7;font:15px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Noto Sans SC",sans-serif}
a{color:#7DD3FC;text-decoration:none}a:hover{text-decoration:underline}
.wrap{max-width:1080px;margin:0 auto;padding:0 20px}
header.top{position:sticky;top:0;z-index:9;background:rgba(11,15,20,.86);backdrop-filter:blur(10px);border-bottom:1px solid #1C2533}
.topin{display:flex;align-items:center;gap:18px;height:56px}
.brand{font-weight:700;letter-spacing:.01em}.brand b{color:#34D399}
nav{display:flex;gap:14px;font-size:14px;flex-wrap:wrap}nav a{color:#93A4B8}nav a.on{color:#E6EDF7}
h1{font-size:30px;line-height:1.25;margin:26px 0 8px;letter-spacing:-.01em}
h2{font-size:19px;margin:30px 0 10px}
.sub{color:#8A99AC;font-size:14px;margin:0 0 18px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin:18px 0 8px}
.card{background:#111823;border:1px solid #1E2836;border-radius:12px;padding:14px 16px}
.card .k{font-size:12px;color:#8A99AC}.card .v{font-size:24px;font-weight:700;margin-top:4px;font-variant-numeric:tabular-nums}
.card .d{font-size:12px;color:#6F7F93;margin-top:4px}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:left;padding:9px 10px;border-bottom:1px solid #1A2432}
th{color:#8A99AC;font-weight:600;font-size:12.5px;text-transform:uppercase;letter-spacing:.04em;white-space:nowrap}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
tr:hover td{background:#0F1620}
.tag{display:inline-block;font-size:11px;padding:1px 7px;border-radius:99px;border:1px solid #2A3A4E;color:#9FB3C8;margin-left:6px}
.tag.free{border-color:#1F5F45;color:#34D399}.tag.ow{border-color:#3B4C63;color:#8FB3D9}
input[type=search]{width:100%;padding:11px 14px;border-radius:10px;border:1px solid #22303F;background:#0E141C;color:#E6EDF7;font-size:15px;outline:none}
input[type=search]:focus{border-color:#2E6F8F}
.row{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:14px 0}
button{background:#111823;color:#C7D4E2;border:1px solid #22303F;border-radius:8px;padding:7px 12px;font-size:13px;cursor:pointer}
button.on{border-color:#34D399;color:#34D399}
.mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
.note{color:#6F7F93;font-size:12.5px}
.tag{display:inline-block;font-size:11px;padding:1px 7px;border-radius:99px;border:1px solid #2A3A4E;color:#9FB3C8;margin-left:6px}
.tag.free{border-color:#1F5F45;color:#34D399}.tag.ow{border-color:#3B4C63;color:#8FB3D9}
@media(max-width:760px){.hide-s{display:none}}
footer{border-top:1px solid #1C2533;margin-top:40px;padding:22px 0 40px;color:#6F7F93;font-size:13px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:16px}
@media(max-width:760px){.two{grid-template-columns:1fr}h1{font-size:24px}th,td{padding:8px 6px}}
.kv{display:grid;grid-template-columns:120px 1fr;gap:6px 12px;font-size:14px;margin:10px 0}
.kv div:nth-child(odd){color:#8A99AC}
"""


def _base(htmltext):
    if not BASE:
        return htmltext
    return htmltext.replace('href="/', f'href="{BASE}/').replace("href='/", f"href='{BASE}/")


def _ld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False) + '</script>'


def _bc(canonical, title):
    short = re.split(r'[（(·]', title)[0].strip() or title
    items = [{"@type": "ListItem", "position": 1, "name": "AI 模型价格库", "item": SITE + "/"}]
    if canonical.rstrip('/') != SITE:
        items.append({"@type": "ListItem", "position": 2, "name": short, "item": canonical})
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": items}


def page_static(title, desc, canonical, body, jsonld=''):
    jsonld = _ld(_bc(canonical, title)) + jsonld
    doc = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<link rel="canonical" href="{canonical}">
<link rel="alternate" type="application/rss+xml" title="AI 模型价格变动" href="/feed.xml">
<meta property="og:title" content="{html.escape(title)}"><meta property="og:description" content="{html.escape(desc)}">
<style>{CSS}</style></head><body>
<header class="top"><div class="wrap topin"><div class="brand">AI 模型价格库 <b>·</b> ModelPrice</div>
<nav><a href="/">首页</a><a href="/pricing.html">价格榜</a><a href="/new.html">新上架</a><a href="/calculator.html">算成本</a><a href="/app.html">交互版</a><a href="/partners.html">合作</a><a href="/changes.html">变动</a><a href="/data.html">数据</a></nav></div></header>
<main class="wrap">{body}
<footer>数据来自 OpenRouter 公开模型接口，每日 09:17（北京时间）自动同步一次；价格为挂牌价，非销量加权实付价。本次快照 {STAMP}（UTC+8）。</footer>
<div class="wrap" style="padding-bottom:24px"><img src="https://hits.sh/github.io/unclekfckfc/price/site.svg?label=pageviews&color=0B0F14" alt="本页访问量" height="20" loading="lazy"></div>
</main>{jsonld}</body></html>"""
    return _base(doc)


def model_page(m, peers):
    t = f"{m['n']} 价格与参数（上下文 {m['x']//1000}k · {money(m['p'])}/M 起）"
    d = f"{m['n']}：输入 {money(m['p'])}/百万 token，输出 {money(m['c'])}/百万 token，上下文 {m['x']} tokens。含同类模型价格对比与替代方案。"
    rows = ''.join(
        f"<tr><td><a href='/static/models/{p['s']}.html'>{html.escape(p['n'])}</a></td>"
        f"<td class='num mono'>{money(p['p'])}</td><td class='num mono'>{money(p['c'])}</td><td class='num mono'>{p['x']//1000}k</td></tr>"
        for p in peers)
    body = f"""<h1>{html.escape(m['n'])}</h1>
<p class="sub">{html.escape(m['vc'])} · {html.escape(m['m'])} · 上架 {datetime.datetime.utcfromtimestamp(m['t']).strftime('%Y-%m-%d') if m['t'] else '未知'}</p>
<div class="cards">
<div class="card"><div class="k">输入价 / 百万 token</div><div class="v mono">{money(m['p'])}</div><div class="d">{'开源权重' if m['ow'] else '闭源 API'}</div></div>
<div class="card"><div class="k">输出价 / 百万 token</div><div class="v mono">{money(m['c'])}</div><div class="d">输入 : 输出 = 1 : {round(m['c']/m['p'],1) if m['p'] else '—'}</div></div>
<div class="card"><div class="k">上下文窗口</div><div class="v mono">{m['x']//1000}k</div><div class="d">tokens</div></div>
</div>
<h2>说明</h2><p>{html.escape(m['d']) or '该模型无官方描述。'}</p>
<h2>同类对比</h2><div style="overflow-x:auto"><table><thead><tr><th>模型</th><th class="num">输入/M</th><th class="num">输出/M</th><th class="num">上下文</th></tr></thead><tbody>{rows}</tbody></table></div>
<p class="note">数据核验：{STAMP}（UTC+8） · {DELTA.get(m['s'], '')} · {('输入价低于全站 %d%% 的付费模型' % (100 - PCT[m['s']])) if PCT.get(m['s']) is not None else '按量计费，不计入比价'}</p>
<p class="note">价格口径：OpenRouter 挂牌价，不含缓存折扣与批量折扣。</p>
<p><a href="/alternatives/{m['s']}.html">{html.escape(m['n'])} 的替代方案（更便宜/更长上下文）</a></p>
<p class="note">要把你的模型放进这张表？<a href="/partners.html">合作说明</a></p>"""
    ld = ('<script type="application/ld+json">' + json.dumps({
        "@context": "https://schema.org", "@type": "Product",
        "name": m['n'], "brand": {"@type": "Brand", "name": m['vc']},
        "description": m['d'][:150],
        "offers": {"@type": "Offer", "price": m['p'], "priceCurrency": "USD",
                   "description": "每百万输入 token"}
    }, ensure_ascii=False) + '</script>')
    return page_static(t, d, f"{SITE}/static/models/{m['s']}.html", body, ld)


def compare_page(a, b):
    t = f"{a['n']} vs {b['n']}：价格、上下文、怎么选"
    winner_cheap = a if a['p'] <= b['p'] else b
    d = f"{a['n']} 与 {b['n']} 对比：输入价 {money(a['p'])} vs {money(b['p'])}，上下文 {a['x']//1000}k vs {b['x']//1000}k。"
    body = f"""<h1>{html.escape(a['n'])} vs {html.escape(b['n'])}</h1>
<p class="sub">同样一百万 token，谁更便宜、谁装得更多</p>
<div style="overflow-x:auto"><table><thead><tr><th>指标</th><th class="num">{html.escape(a['n'])}</th><th class="num">{html.escape(b['n'])}</th></tr></thead><tbody>
<tr><td>输入 / 百万 token</td><td class="num mono">{money(a['p'])}</td><td class="num mono">{money(b['p'])}</td></tr>
<tr><td>输出 / 百万 token</td><td class="num mono">{money(a['c'])}</td><td class="num mono">{money(b['c'])}</td></tr>
<tr><td>上下文</td><td class="num mono">{a['x']//1000}k</td><td class="num mono">{b['x']//1000}k</td></tr>
<tr><td>厂商</td><td class="num">{html.escape(a['vc'])}</td><td class="num">{html.escape(b['vc'])}</td></tr>
</tbody></table></div>
<h2>怎么选</h2>
<p>输入价更低的是 <b>{html.escape(winner_cheap['n'])}</b>（{money(winner_cheap['p'])}/M）。若任务以长上下文读取为主，先看上下文窗口；若以生成长文为主，输出价权重更高。两者都按挂牌价计算，实际账单还受缓存命中与批处理折扣影响。</p>
<p><a href="/static/models/{a['s']}.html">{html.escape(a['n'])} 详情</a> · <a href="/static/models/{b['s']}.html">{html.escape(b['n'])} 详情</a></p>"""
    return page_static(t, d, f"{SITE}/static/compare/{a['s']}-vs-{b['s']}.html", body)



def srow(m):
    return (f"<tr><td><a href='/static/models/{m['s']}.html'>{html.escape(m['n'])}</a>"
            f"{'<span class=\"tag free\">免费</span>' if m['p'] == 0 else ('<span class=\"tag\">按量</span>' if m['p'] is None else '')}"
            f"{'<span class=\"tag ow\">开源</span>' if m['ow'] else ''}</td>"
            f"<td class='hide-s'>{html.escape(m['vc'])}</td>"
            f"<td class='num mono'>{money(m['p'])}</td><td class='num mono'>{money(m['c'])}</td>"
            f"<td class='num mono'>{m['x']//1000}k</td>"
            f"<td class='num mono hide-s'>{datetime.datetime.fromtimestamp(m['t'], datetime.timezone.utc).strftime('%m-%d') if m['t'] else '—'}</td></tr>")


def stable(rows, cap=None):
    body = ''.join(rows[:cap] if cap else rows)
    more = '' if not cap else f"<p class='note'>显示前 {cap} 条，共 {len(rows)} 条。</p>"
    return ('<div style="overflow-x:auto"><table><thead><tr><th>模型</th><th class=\'hide-s\'>厂商</th><th class=\'num\'>输入/M</th>'
            "<th class='num'>输出/M</th><th class='num'>上下文</th><th class='num hide-s'>上架</th></tr></thead>"
            f"<tbody>{body}</tbody></table></div>{more}")


def home_page(models, st):
    cheap = st['cheapest']
    paid = sorted([m for m in models if m['p']], key=lambda z: price_num(z))
    body = f"""<h1>{st['n']} 个 AI 模型，一个价格表</h1>
<p class="sub">输入多少钱、输出多少钱、能装多少上下文、谁刚上架。全部来自公开挂牌价，不做主观排名。</p>
<div class="cards">
<div class="card"><div class="k">收录模型</div><div class="v">{st['n']}</div><div class="d">免费 {st['free']} · 按量 {st['variable']} · 付费 {st['paid']}</div></div>
<div class="card"><div class="k">付费输入价中位</div><div class="v mono">{money(st['median'])}<span style="font-size:13px;color:#8A99AC">/M</span></div><div class="d">每百万 token</div></div>
<div class="card"><div class="k">当前最低价</div><div class="v mono">{money(cheap['p'])}</div><div class="d">{html.escape(cheap['n'])}</div></div>
<div class="card"><div class="k">近 30 天上架</div><div class="v">{st['new30']}</div><div class="d">迭代速度</div></div>
</div>
<h2>最便宜的 25 个付费模型</h2>{stable([srow(m) for m in paid], 25)}
<p><a href="/pricing.html">看完整价格榜（{st['n']} 个）</a> · <a href="/app.html">打开交互版（可搜索/排序）</a></p>
<div class="card" style="margin:18px 0"><div class="k">赞助位 · 面向正在选型的人</div><div style="margin-top:6px">这里每天有来找「某模型多少钱 / 哪个更便宜」的开发者。想出现在这一栏，看 <a href="/partners.html">合作说明</a>。</div></div>"""
    d = f"收录 {st['n']} 个 AI 模型的输入输出价格与上下文，每百万 token 计。付费模型输入价中位 {money(st['median'])}。"
    faq = [("这些价格从哪来、多久更新？",
            "来自 OpenRouter 公开模型接口的挂牌价，每天 09:17（北京时间）自动抓取并生成全站，历史快照逐日留存。"),
           ("价格单位是什么？",
            "每百万 token 的美元价，输入与输出分开计。不含缓存命中折扣、批量折扣与阶梯价。"),
           ("免费模型有多少？",
            f"当前收录 {st['n']} 个模型中，免费 {st['free']} 个、按量计费 {st['variable']} 个、有明确定价 {st['paid']} 个。"),
           ("能引用或商用吗？",
            "页面数据可用于引用并注明来源；批量使用、嵌入产品或对外分发见数据授权页。")]
    faq_ld = _ld({"@context": "https://schema.org", "@type": "FAQPage",
                  "mainEntity": [{"@type": "Question", "name": q,
                                  "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]})
    return page_static(f"AI 模型价格库 · {st['n']} 个模型的价格、上下文与新上架", d, f"{SITE}/", body, faq_ld)


def pricing_page(models):
    paid = sorted([m for m in models if m['p']], key=lambda z: (price_num(z), z['n']))
    free = [m for m in models if m['p'] == 0]
    body = f"""<h1>价格榜</h1><p class="sub">按输入价从低到高。共 {len(paid)} 个付费模型、{len(free)} 个免费通道。</p>
<h2>付费模型（{len(paid)}）</h2>{stable([srow(m) for m in paid])}
<h2>免费通道（{len(free)}）</h2>{stable([srow(m) for m in free]) if free else '<p class="note">暂无。</p>'}
<p class="note">价格为挂牌价 / 百万 token，不含缓存与批处理折扣。</p>"""
    return page_static(f"AI 模型价格榜 · {len(paid)} 个付费模型按输入价排序", "全部 AI 模型的输入输出价格一览，按每百万 token 从低到高排序，含免费通道。",
                       f"{SITE}/pricing.html", body)


def new_page(models):
    cut = datetime.datetime.now(datetime.timezone.utc).timestamp() - 30 * 86400
    lst = sorted([m for m in models if m['t'] and m['t'] > cut], key=lambda z: -z['t'])
    body = f"""<h1>近 30 天上架</h1><p class="sub">{len(lst)} 个新模型，按上架时间倒序。迭代速度本身就是信号。</p>
{stable([srow(m) for m in lst]) if lst else '<p class="note">近 30 天没有新模型。</p>'}"""
    return page_static(f"近 30 天新上架的 AI 模型（{len(lst)} 个）", f"过去 30 天上架的 {len(lst)} 个 AI 模型，含价格、上下文与厂商。",
                       f"{SITE}/new.html", body)


def alternatives_page(m, alts):
    """X 的替代方案：同价位、同模态、更便宜或上下文更大"""
    rows = ''.join(
        f"<tr><td><a href='/static/models/{a['s']}.html'>{html.escape(a['n'])}</a>"
        f"{'<span class=\"tag free\">免费</span>' if a['p'] == 0 else ''}</td>"
        f"<td class='num mono'>{money(a['p'])}</td><td class='num mono'>{money(a['c'])}</td>"
        f"<td class='num mono'>{a['x']//1000}k</td>"
        f"<td class='num mono'>{delta_txt(m, a)}</td></tr>"
        for a in alts)
    cheaper = [a for a in alts if a['p'] is not None and m['p'] is not None and a['p'] < m['p']]
    bigger = [a for a in alts if a['x'] > m['x']]
    verdict = []
    if cheaper:
        best = min(cheaper, key=lambda z: price_num(z))
        verdict.append(f"只想省钱：<b>{html.escape(best['n'])}</b>，输入价 {money(best['p'])}/M，比它低 {pct(m['p'], best['p'])}。")
    if bigger:
        top = max(bigger, key=lambda z: z['x'])
        verdict.append(f"要装更多上下文：<b>{html.escape(top['n'])}</b>，{top['x']//1000}k tokens。")
    if not verdict:
        verdict.append("同价位段内没有明显更优解，留在这里通常比迁移更划算。")
    t = f"{m['n']} 的替代方案：{len(alts)} 个同价位模型对比"
    d = f"{m['n']}（输入 {money(m['p'])}/M，上下文 {m['x']//1000}k）的替代方案：更便宜、上下文更大、同模态的 {len(alts)} 个模型逐项对比。"
    body = f"""<h1>{html.escape(m['n'])} 的替代方案</h1>
<p class="sub">当前：输入 {money(m['p'])}/M · 输出 {money(m['c'])}/M · 上下文 {m['x']//1000}k · {html.escape(m['vc'])}</p>
<h2>结论先行</h2><ul>{''.join(f'<li>{v}</li>' for v in verdict)}</ul>
<h2>{len(alts)} 个可替换模型</h2>
<div style="overflow-x:auto"><table><thead><tr><th>模型</th><th class="num">输入/M</th><th class="num">输出/M</th><th class="num">上下文</th><th class="num">相对价差</th></tr></thead><tbody>{rows}</tbody></table></div>
<h2>换与不换</h2>
<p>换模型的真实成本不在单价，在提示词重调、输出格式稳定性和缓存失效。单价差在 20% 以内、且现有模型上下文够用时，迁移通常不划算；差 2 倍以上、或上下文不够导致要切块，才值得动。</p>
<p><a href="/static/models/{m['s']}.html">{html.escape(m['n'])} 完整参数</a> · <a href="/pricing.html">全部价格榜</a></p>"""
    return page_static(t, d, f"{SITE}/alternatives/{m['s']}.html", body)


def pct(base, other):
    if not base or base == 0 or other is None:
        return '—'
    return f"{round((base - other) / base * 100)}%"


def delta_txt(m, a):
    if m['p'] is None or a['p'] is None:
        return '—'
    if m['p'] == 0:
        return '付费' if a['p'] > 0 else '同价'
    if a['p'] == 0:
        return '免费'
    r = (a['p'] - m['p']) / m['p'] * 100
    return f"{'+' if r > 0 else ''}{round(r)}%"


def vendor_page(v, ms):
    paid = sorted([m for m in ms if m['p']], key=lambda z: price_num(z))
    pins = [m['p'] for m in paid]
    lo, hi = (min(pins), max(pins)) if pins else (0, 0)
    t = f"{VENDOR_CN.get(v, v)} 全部 {len(ms)} 个模型价格（{money(lo)}–{money(hi)}/M）"
    d = f"{VENDOR_CN.get(v, v)} 在 OpenRouter 上的 {len(ms)} 个模型：输入价 {money(lo)}–{money(hi)}/百万 token，含上下文与上架时间。"
    body = f"""<h1>{html.escape(VENDOR_CN.get(v, v))} 模型价格</h1>
<p class="sub">{len(ms)} 个模型 · 付费 {len(paid)} 个 · 最低 {money(lo)}/M · 最高 {money(hi)}/M</p>
{stable([srow(m) for m in sorted(ms, key=lambda z: price_num(z))])}
<p class="note">同一厂商内部的价差通常对应能力档位，最贵的那个不一定是你要的那个。</p>"""
    return page_static(t, d, f"{SITE}/vendor/{slug(v)}.html", body)


def band_page(key, title, desc, ms, note):
    body = f"""<h1>{title}</h1><p class="sub">{desc}（共 {len(ms)} 个）</p>
{stable([srow(m) for m in ms])}
<p class="note">{note}</p>"""
    return page_static(f"{title}（{len(ms)} 个，按价格排序）", desc, f"{SITE}/cheapest/{key}.html", body)


def partners_page(models, st):
    t = '合作与赞助 · AI 模型价格库'
    d = '在 AI 模型价格库投放赞助位、授权价格数据或共建内容。面向正在做模型选型的开发者，页面与报价公开。'
    body = f"""<h1>合作与赞助</h1>
<p class="sub">这个站的读者只做一件事：给一个具体任务挑选模型，并且正在比较价格。这是最靠近付费决策的位置。</p>

<h2>先说清楚现状</h2>
<p>站内现有 {st['n']} 个模型页、2,000+ 个两两对比页与替代方案页，数据每 6 小时从公开接口同步。目前处于收录期，自然流量还在爬坡，所以下面的报价是<b>起步价</b>：早期合作方按当前价格锁 12 个月，流量起来后不追补。</p>

<h2>三种合作方式</h2>
<div class="two">
<div class="card"><div class="k">① 展示位</div><div class="v" style="font-size:18px">$120 / 月起<br><span style="font-size:13px;color:#8A99AC">¥800 / 月起</span></div>
<div class="d">模型页正文下方一行文字位 + 首页一张卡片，标注「赞助」。不含互斥承诺。</div></div>
<div class="card"><div class="k">② 价格数据授权</div><div class="v" style="font-size:18px">$220 / 月起<br><span style="font-size:13px;color:#8A99AC">¥1,500 / 月起</span></div>
<div class="d">每日更新的 JSON（{st['n']} 个模型的输入/输出价、上下文、模态、上架时间），可用于内部比价、采购对账。</div></div>
</div>
<div class="card" style="margin:12px 0"><div class="k">③ 定制对比 / 内容共建</div>
<div class="v" style="font-size:18px">$420 / 篇<br><span style="font-size:13px;color:#8A99AC">¥3,000 / 篇</span></div>
<div class="d">针对你的模型做一组「vs 竞品」对比页与算账示例，写进站内既有页面结构，长期可被搜索到。</div></div>

<h2>为什么不按点击计费</h2>
<p>这里的流量是搜索型流量，来得分散、意图明确。按展示时长卖比按点击卖更公平：你买的是「在这批比较页里被看到」，不是一次点击的运气。所有展示位都带 <code>rel="sponsored"</code>，不污染自然排名，也不伪装成编辑推荐。</p>

<h2>我需要你提供</h2>
<ul><li>一句话定位 + 落地页链接（不接受纯 App 下载页）</li><li>结算主体与发票信息</li><li>若做数据授权：用途说明，禁止二次分发原始数据</li></ul>

<h2>怎么开始</h2>
<p>在 <a href="https://github.com/unclekfckfc/unclekfckfc.github.io/issues/new?title=%E5%90%88%E4%BD%9C%E5%92%A8%E8%AF%A2&body=%E5%90%88%E4%BD%9C%E6%96%B9%E5%BC%8F%EF%BC%9A%0A%E4%BA%A7%E5%93%81%E5%AE%9A%E4%BD%8D%EF%BC%9A%0A%E9%A2%84%E7%AE%97%EF%BC%9A" target="_blank" rel="noopener">GitHub 开一个 issue</a>（标题写「合作咨询」），48 小时内回复。也可以直接看 <a href="/pricing.html">价格榜</a> 判断这个站的读者是不是你要的人。</p>
<p class="note">站内所有价格与页面均为公开挂牌价整理，不构成采购承诺；赞助内容一律标注。</p>"""
    return page_static(t, d, f"{SITE}/partners.html", body)


def feed_json(models):
    rows = [{'id': m['id'], 'name': m['n'], 'vendor': m['v'], 'input_per_mtok_usd': m['p'],
             'output_per_mtok_usd': m['c'], 'context': m['x'], 'modality': m['m'],
             'open_weight': m['ow'], 'created': m['t']} for m in models]
    return json.dumps({'generated_at': STAMP, 'source': 'OpenRouter public models API',
                       'currency': 'USD', 'unit': 'per 1,000,000 tokens', 'count': len(rows),
                       'models': rows}, ensure_ascii=False, indent=1)


def data_page(models, st):
    t = '价格数据下载与授权 · AI 模型价格库'
    d = f"下载 {st['n']} 个 AI 模型的输入输出价格、上下文、模态数据（JSON）。字段说明、更新频率与商用授权。"
    body = f"""<h1>价格数据</h1>
<p class="sub">一张表说清 {st['n']} 个模型每百万 token 的价格。免费下载样例，商用授权按条款。</p>
<div class="cards">
<div class="card"><div class="k">模型数</div><div class="v">{st['n']}</div><div class="d">付费 {st['paid']} · 免费 {st['free']} · 按量 {st['variable']}</div></div>
<div class="card"><div class="k">更新频率</div><div class="v" style="font-size:20px">每日</div><div class="d">源站 6 小时更新，本站日更</div></div>
<div class="card"><div class="k">单位</div><div class="v" style="font-size:20px">USD / M</div><div class="d">每百万 token</div></div>
</div>
<h2>直接下载</h2>
<p><a href="/feed.json"><b>feed.json</b></a>（{st['n']} 条，约 {round(len(feed_json(models))/1024)} KB）—— 可自由用于个人研究与非商业评估。</p>
<h2>字段</h2>
<div style="overflow-x:auto"><table><thead><tr><th>字段</th><th>含义</th><th>示例</th></tr></thead><tbody>
<tr><td class="mono">id</td><td>源站模型 ID</td><td class="mono">openai/gpt-5</td></tr>
<tr><td class="mono">input_per_mtok_usd</td><td>输入价 / 百万 token</td><td class="mono">0.5</td></tr>
<tr><td class="mono">output_per_mtok_usd</td><td>输出价 / 百万 token</td><td class="mono">2.0</td></tr>
<tr><td class="mono">context</td><td>上下文窗口（token）</td><td class="mono">200000</td></tr>
<tr><td class="mono">modality</td><td>输入→输出模态</td><td class="mono">text+image-&gt;text</td></tr>
<tr><td class="mono">open_weight</td><td>是否开源权重</td><td class="mono">true</td></tr>
<tr><td class="mono">created</td><td>上架时间（Unix 秒）</td><td class="mono">1735689600</td></tr>
</tbody></table></div>
<p class="note">价格为源站挂牌价，不含缓存折扣、批处理折扣与地区差异；<code>input_per_mtok_usd</code> 为 <code>null</code> 表示该模型按量计费、无固定单价。</p>
<h2>使用边界</h2>
<ul>
<li><b>可以</b>：内部比价、采购对账、写进自己的成本模型、做个人研究。</li>
<li><b>需要授权</b>：把你的产品/服务对外提供基于这份数据的比价功能、转售原始数据、批量抓取本站。</li>
<li><b>不提供</b>：任何价格承诺、采购建议或供应商担保。价格以供应商实际账单为准。</li>
</ul>
<p>商用授权 $220/月起，含每日更新推送与历史快照；具体见 <a href="/partners.html">合作说明</a>。</p>"""
    return page_static(t, d, f"{SITE}/data.html", body)


def changes_page(models, st):
    """价格变动记录：有历史快照就算 diff，没有就展示基线分布。"""
    import glob
    files = sorted(glob.glob(os.path.join(SNAP, '*.json')))
    snaps = [(os.path.basename(f)[:-5], json.load(open(f, encoding='utf-8'))) for f in files]
    rows, head = [], ''
    if len(snaps) >= 2:
        (d1, s1), (d2, s2) = snaps[-2], snaps[-1]
        name = {m['s']: m for m in models}
        diff = []
        for k, v in s2.items():
            old = s1.get(k)
            if not old:
                continue
            op, oc = old[0], old[1]
            np, nc = v[0], v[1]
            if op is None or np is None or op == 0 or np == 0:
                continue
            if abs(np - op) / op >= 0.005:
                diff.append((k, op, np, np - op))
        diff.sort(key=lambda z: z[3])
        head = f"<p class=\'sub\'>对比 {d1} 与 {d2} 两次快照，共 {len(diff)} 个模型价格有变动（阈值 0.5%）。</p>"
        for k, op, np, dv in diff[:80]:
            m = name.get(k)
            if not m:
                continue
            cls = 'tag free' if dv < 0 else 'tag'
            rows.append(f"<tr><td><a href='/static/models/{k}.html'>{html.escape(m['n'])}</a></td>"
                        f"<td class='num mono'>{money(op)}</td><td class='num mono'>{money(np)}</td>"
                        f"<td class='num mono'><span class='{cls}'>{('-' if dv < 0 else '+')}{abs(round(dv / op * 100, 1))}%</span></td></tr>")
    else:
        head = (f"<p class='sub'>首期基线建立于 {snaps[-1][0] if snaps else '—'}。"
                f"本站从今天起每天留一份快照，明天开始这里会出现真实的涨跌记录。</p>")

    # 基线分布：任何时候都有用
    import math as _m
    buckets = [('< $0.10', lambda p: p < 0.1), ('$0.10–0.50', lambda p: 0.1 <= p < 0.5),
               ('$0.50–1.00', lambda p: 0.5 <= p < 1), ('$1–3', lambda p: 1 <= p < 3),
               ('$3–10', lambda p: 3 <= p < 10), ('≥ $10', lambda p: p >= 10)]
    paid = [m['p'] for m in models if m['p']]
    bhtml = ''.join(f"<tr><td>{n}</td><td class='num mono'>{sum(1 for p in paid if f(p))}</td>"
                    f"<td class='num mono'>{round(sum(1 for p in paid if f(p)) / max(len(paid), 1) * 100, 1)}%</td></tr>"
                    for n, f in buckets)
    cut = datetime.datetime.now(datetime.timezone.utc).timestamp() - 30 * 86400
    new30 = sorted([m for m in models if m['t'] and m['t'] > cut], key=lambda z: -z['t'])[:15]
    nrows = ''.join(f"<tr><td><a href='/static/models/{m['s']}.html'>{html.escape(m['n'])}</a></td>"
                    f"<td class='num mono'>{money(m['p'])}</td><td class='num mono'>{m['x']//1000}k</td>"
                    f"<td class='num mono'>{datetime.datetime.fromtimestamp(m['t'], datetime.timezone.utc).strftime('%m-%d')}</td></tr>"
                    for m in new30)
    body = f"""<h1>价格变动</h1>
{head}
<h2>{'变动明细' if rows else '最新上架'}</h2>
{('<div style="overflow-x:auto"><table><thead><tr><th>模型</th><th class="num">原价/M</th><th class="num">现价/M</th><th class="num">幅度</th></tr></thead><tbody>' + ''.join(rows) + '</tbody></table></div>') if rows else ('<div style="overflow-x:auto"><table><thead><tr><th>模型</th><th class="num">输入/M</th><th class="num">上下文</th><th class="num">上架</th></tr></thead><tbody>' + nrows + '</tbody></table></div>')}
<h2>当前价格分档（{len(paid)} 个付费模型）</h2>
<div style="overflow-x:auto"><table><thead><tr><th>每百万输入 token</th><th class="num">模型数</th><th class="num">占比</th></tr></thead><tbody>{bhtml}</tbody></table></div>
<p class="note">口径：源站挂牌价，每日快照留存。0.5% 以内的变动视为抓取噪声，不记。</p>
<p>订阅变动：<a href="/feed.xml">RSS</a> · <a href="/feed.json">feed.json</a> · 历史每日归档见 <a href="/changes/">变动归档</a> · 商务用途见 <a href="/data.html">数据授权</a>。</p>"""
    return page_static('价格变动记录 · AI 模型价格库', '每日记录 AI 模型价格涨跌与新上架，含当前价格分档分布。',
                       f'{SITE}/changes.html', body)


def diff_rows(models, s1, s2):
    name = {m['s']: m for m in models}
    out = []
    for k, v in s2.items():
        old = s1.get(k)
        if not old:
            continue
        op, np = old[0], v[0]
        if op is None or np is None or not op or not np:
            continue
        if abs(np - op) / op >= 0.005:
            m = name.get(k)
            if m:
                out.append((m, op, np, (np - op) / op * 100))
    out.sort(key=lambda z: z[3])
    return out


def archive_pages(models):
    import glob
    files = sorted(glob.glob(os.path.join(SNAP, '*.json')))
    snaps = [(os.path.basename(f)[:-5], json.load(open(f, encoding='utf-8'))) for f in files]
    os.makedirs(os.path.join(DIST, 'changes'), exist_ok=True)
    urls, pages = [], []
    for i in range(1, len(snaps)):
        d1, s1 = snaps[i - 1]
        d2, s2 = snaps[i]
        rows = diff_rows(models, s1, s2)
        if not rows:
            continue
        trs = ''.join(
            f"<tr><td><a href='/static/models/{m['s']}.html'>{html.escape(m['n'])}</a></td>"
            f"<td class='num mono'>{money(op)}</td><td class='num mono'>{money(np)}</td>"
            f"<td class='num mono'><span class='{'tag free' if d < 0 else 'tag'}'>{d:+.1f}%</span></td></tr>"
            for m, op, np, d in rows)
        down = [r for r in rows if r[3] < 0]
        body = f"""<h1>{d2} 价格变动</h1>
<p class="sub">对比 {d1} 快照：{len(rows)} 个模型价格有变动，其中 {len(down)} 个降价、{len(rows) - len(down)} 个涨价。</p>
<div style="overflow-x:auto"><table><thead><tr><th>模型</th><th class="num">原价/M</th><th class="num">现价/M</th><th class="num">幅度</th></tr></thead><tbody>{trs}</tbody></table></div>
<p class="note">阈值 0.5%；数据来自挂牌价，每日快照留档。</p>
<p><a href="/changes.html">全部变动</a> · <a href="/data.html">数据下载与授权</a></p>"""
        fn = f'{d2}.html'
        open(os.path.join(DIST, 'changes', fn), 'w', encoding='utf-8').write(
            page_static(f'{d2} AI 模型价格变动（{len(rows)} 个调价）',
                        f'{d2} 相对 {d1} 的价格变动：{len(down)} 个模型降价，最大降幅 {abs(min(r[3] for r in rows)):.1f}%。',
                        f'{SITE}/changes/{fn}', body))
        urls.append(f'{SITE}/changes/{fn}')
        pages.append((d2, len(rows), len(down)))
    # 历史归档索引：人能浏览的入口，不再只能从 sitemap 里摸
    pages.sort(reverse=True)
    trs = ''.join(
        f"<tr><td><a href='/changes/{d}.html'>{d}</a></td><td class='num mono'>{n}</td>"
        f"<td class='num mono'>{dn}</td><td class='num mono'>{n - dn}</td></tr>"
        for d, n, dn in pages)
    idx_body = f"""<h1>价格变动归档</h1>
<p class="sub">每天一份快照，逐日对比。共 {len(pages)} 天有变动记录，阈值 0.5%。</p>
{('<div style="overflow-x:auto"><table><thead><tr><th>日期</th><th class="num">调价</th><th class="num">降价</th><th class="num">涨价</th></tr></thead><tbody>' + trs + '</tbody></table></div>') if pages else '<p class="note">还没有可对比的历史快照，明天开始出现第一条。</p>'}
<p class="note">RSS 订阅：<a href="/feed.xml">feed.xml</a> · 数据结构见 <a href="/data.html">数据页</a></p>"""
    os.makedirs(os.path.join(DIST, 'changes'), exist_ok=True)
    open(os.path.join(DIST, 'changes', 'index.html'), 'w', encoding='utf-8').write(
        page_static('价格变动归档 · AI 模型价格库', '每日 AI 模型价格涨跌归档，可逐日回看调价与降价记录。',
                    f'{SITE}/changes/', idx_body))
    return urls, pages, f'{SITE}/changes/'


def rss_feed(models):
    import glob
    files = sorted(glob.glob(os.path.join(SNAP, '*.json')))
    snaps = [(os.path.basename(f)[:-5], json.load(open(f, encoding='utf-8'))) for f in files]
    items = []
    for i in range(1, len(snaps)):
        d1, s1 = snaps[i - 1]
        d2, s2 = snaps[i]
        rows = diff_rows(models, s1, s2)
        if not rows:
            continue
        down = [r for r in rows if r[3] < 0]
        top = rows[0]
        title = f'{d2}：{len(rows)} 个模型调价，{len(down)} 个降价'
        desc = f'降幅最大：{top[0]["n"]} {top[1]} → {top[2]} /M（{top[3]:+.1f}%）。共 {len(rows)} 条变动。'
        items.append((d2, title, desc, f'{SITE}/changes/{d2}.html'))
    items.sort(reverse=True)
    ents = ''.join(f"""<item><title>{html.escape(t)}</title><link>{u}</link>
<guid>{u}</guid><description>{html.escape(ds)}</description></item>""" for d, t, ds, u in items[:40])
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel><title>AI 模型价格变动</title><link>{SITE}/changes.html</link>
<description>每日记录 {len(models)} 个 AI 模型的价格涨跌</description><language>zh-cn</language>{ents}</channel></rss>"""


def calculator_page(models):
    data = json.dumps([{k: m[k] for k in ('s','n','vc','p','c','x')} for m in models],
                      ensure_ascii=False, separators=(',', ':'))
    body = """<h1>模型成本计算器</h1>
<p class="sub">输入你每月的 token 用量，直接算出账单；换一个模型省多少，一眼看到。</p>
<div class="cards" style="grid-template-columns:repeat(auto-fit,minmax(210px,1fr))">
<div class="card"><div class="k">每月输入（百万 token）</div><input id="tin" type="number" value="200" min="0" step="10" style="width:100%;margin-top:6px;padding:8px;border-radius:8px;border:1px solid #22303F;background:#0E141C;color:#E6EDF7"></div>
<div class="card"><div class="k">每月输出（百万 token）</div><input id="tout" type="number" value="60" min="0" step="10" style="width:100%;margin-top:6px;padding:8px;border-radius:8px;border:1px solid #22303F;background:#0E141C;color:#E6EDF7"></div>
<div class="card"><div class="k">当前在用</div><select id="cur" style="width:100%;margin-top:6px;padding:8px;border-radius:8px;border:1px solid #22303F;background:#0E141C;color:#E6EDF7"></select></div>
</div>
<div class="cards">
<div class="card"><div class="k">当前月账单</div><div class="v mono" id="now">—</div><div class="d" id="nowd">按挂牌价估算</div></div>
<div class="card"><div class="k">换成最便宜同档可省</div><div class="v mono" id="save">—</div><div class="d" id="saved">—</div></div>
<div class="card"><div class="k">年化差额</div><div class="v mono" id="year">—</div><div class="d">×12</div></div>
</div>
<h2>同用量下最便宜的 10 个模型</h2>
<div style="overflow-x:auto"><table><thead><tr><th>模型</th><th class="num">输入/M</th><th class="num">输出/M</th><th class="num">月成本</th><th class="num">对比当前</th></tr></thead><tbody id="rows"></tbody></table></div>
<div class="card" style="margin:22px 0 8px;border-color:#2C4A6B">
<div class="k">算完了，想让人把这套结论落到你的调用上？</div>
<p style="margin:8px 0 12px;color:#B6C2D2;font-size:14px;line-height:1.7">把「月输入 token / 月输出 token / 现在用哪个模型」三行字发给我，我按同一套算式先算一版回过去，不收费、不推销。要连迁移清单、风险检查和交付文档一起看，报价页有三档（快检 ¥2,000 起）。</p>
<p style="margin:0"><a href="https://unclekfckfc.github.io/audit/" style="display:inline-block;padding:10px 16px;border-radius:10px;background:#2F81F7;color:#fff;text-decoration:none;font-weight:600">看三档报价与交付 →</a><a href="https://afdian.com/a/ai-model-prices" style="display:inline-block;margin-left:10px;padding:10px 16px;border-radius:10px;border:1px solid #2C4A6B;color:#9FB3C8;text-decoration:none">爱发电主页私信</a></p>
</div>
<p class="note">口径：挂牌价，不含缓存命中、批处理折扣与失败重试。实际账单通常比这里低 5–20%，但排序基本一致。免费与按量模型不计入比价。</p>
<script>
const D=__DATA__;
const sel=document.getElementById('cur');
const paid=D.filter(m=>m.p>0&&m.c>0).sort((a,b)=>a.p-b.p);
sel.innerHTML=paid.map(m=>`<option value="${m.s}">${m.n}（$${m.p.toFixed(2)}/M）</option>`).join('');
sel.value='openai-gpt-5' in Object.fromEntries(paid.map(m=>[m.s,1]))?'openai-gpt-5':paid[0].s;
function cost(m,tin,tout){return m.p*tin+m.c*tout;}
function fmt(x){return '$'+x.toLocaleString('en-US',{maximumFractionDigits:0});}
function run(){
  const tin=+document.getElementById('tin').value||0, tout=+document.getElementById('tout').value||0;
  const cur=paid.find(m=>m.s===sel.value)||paid[0];
  const now=cost(cur,tin,tout);
  document.getElementById('now').textContent=fmt(now);
  document.getElementById('nowd').textContent=cur.n;
  const rank=[...paid].map(m=>({m,c:cost(m,tin,tout)})).sort((a,b)=>a.c-b.c);
  const best=rank[0];
  const sv=now-best.c;
  document.getElementById('save').textContent=sv>0?fmt(sv):'已是同档最优';
  document.getElementById('saved').textContent=sv>0?`换成 ${best.m.n}（省 ${(sv/now*100).toFixed(0)}%）`:'当前就是最便宜';
  document.getElementById('year').textContent=sv>0?fmt(sv*12):'—';
  document.getElementById('rows').innerHTML=rank.slice(0,10).map(({m,c})=>{
    const d=now?((c-now)/now*100):0;
    return `<tr><td><a href="/static/models/${m.s}.html">${m.n}</a></td><td class="num mono">$${m.p.toFixed(2)}</td><td class="num mono">$${m.c.toFixed(2)}</td><td class="num mono">${fmt(c)}</td><td class="num mono">${d>0?'+':''}${d.toFixed(0)}%</td></tr>`;
  }).join('');
}
['tin','tout','cur'].forEach(id=>document.getElementById(id).addEventListener('input',run));
run();
</script>"""
    body = body.replace('__DATA__', data)
    t = "模型成本计算器：输入月用量，算出账单与可省金额"
    d = "按每月输入/输出 token 量实时计算 AI 模型账单，并列出同用量下最便宜的 10 个模型与可省金额。"
    return page_static(t, d, f"{SITE}/calculator.html", body)


def main():
    # 清掉上一轮的派生目录，避免旧页残留（改过规则后尤其重要）
    import shutil
    for sub in ('static', 'alternatives', 'vendor', 'cheapest'):
        shutil.rmtree(os.path.join(DIST, sub), ignore_errors=True)
    models = load()
    prev, prev_day = load_prev()
    build_deltas(models, prev, prev_day)
    build_pct(models)
    save_snap(models, prev)
    st = stats(models)
    arch_urls, arch_pages, arch_index = archive_pages(models)
    json.dump([probe(m) for m in models], open(os.path.join(HERE, 'data', 'models.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, separators=(',', ':'))

    # ---- 静态：模型页 ----
    os.makedirs(os.path.join(DIST, 'static', 'models'), exist_ok=True)
    by_vendor = collections.defaultdict(list)
    for m in models:
        by_vendor[m['v']].append(m)
    n_model = 0
    for m in models:
        peers = [p for p in sorted(by_vendor[m['v']], key=lambda z: price_num(z)) if p['s'] != m['s']][:5]
        if len(peers) < 3:
            peers = [p for p in sorted(models, key=lambda z: abs(z['x'] - m['x'])) if p['s'] != m['s']][:5]
        open(os.path.join(DIST, 'static', 'models', m['s'] + '.html'), 'w', encoding='utf-8').write(model_page(m, peers))
        n_model += 1

    # ---- 静态：对比页（各厂旗舰两两） ----
    os.makedirs(os.path.join(DIST, 'static', 'compare'), exist_ok=True)
    big = ['openai', 'anthropic', 'google', 'deepseek', 'qwen', 'x-ai', 'meta', 'mistralai', 'z-ai', 'moonshotai']
    flagship = []
    for v in big:
        ms = sorted(by_vendor.get(v, []), key=lambda z: -z['p'])[:2]
        flagship += ms
    seen, n_cmp = set(), 0
    urls = []
    pairs = []
    for i in range(len(flagship)):
        for j in range(i + 1, len(flagship)):
            pairs.append((flagship[i], flagship[j]))
    # 扩量：同模态 × 同价位段内相邻 3 名互相配对（同厂跳过）
    import math as _m
    buckets = collections.defaultdict(list)
    for m in models:
        if not m['p'] or m['p'] <= 0:
            continue
        band = int(_m.floor(_m.log10(m['p'])))
        buckets[(m['m'], band)].append(m)
    for key, ms in buckets.items():
        ms = sorted(ms, key=lambda z: (price_num(z), -z['t']))[:70]
        for i in range(len(ms)):
            for d in (1, 2, 3, 4, 5, 6, 7):
                if i + d < len(ms):
                    pairs.append((ms[i], ms[i + d]))
    for a, b in pairs:
        if a['v'] == b['v'] or not a['p'] or not b['p']:
            continue
        k = tuple(sorted([a['s'], b['s']]))
        if k in seen:
            continue
        seen.add(k)
        open(os.path.join(DIST, 'static', 'compare', f"{a['s']}-vs-{b['s']}.html"), 'w', encoding='utf-8').write(compare_page(a, b))
        urls.append(f"{SITE}/static/compare/{a['s']}-vs-{b['s']}.html")
        n_cmp += 1

    # ---- 替代方案页（每模型一页） ----
    os.makedirs(os.path.join(DIST, 'alternatives'), exist_ok=True)
    n_alt = 0
    alt_urls = []
    for m in models:
        pool = [z for z in models if z['s'] != m['s'] and z['v'] != m['v'] and (z['m'] or '') == (m['m'] or '')]
        if len(pool) < 6:
            pool = [z for z in models if z['s'] != m['s'] and z['v'] != m['v']]
        if m['p'] is None:
            alts = sorted(pool, key=lambda z: (price_num(z), -z['x']))[:8]
        else:
            alts = sorted(pool, key=lambda z: (abs(price_num(z) - price_num(m)) if m['p'] else price_num(z), -z['x']))[:8]
        open(os.path.join(DIST, 'alternatives', m['s'] + '.html'), 'w', encoding='utf-8').write(alternatives_page(m, alts))
        alt_urls.append(f"{SITE}/alternatives/{m['s']}.html")
        n_alt += 1

    # ---- 厂商页 ----
    os.makedirs(os.path.join(DIST, 'vendor'), exist_ok=True)
    vendor_urls = []
    for v, ms in sorted(by_vendor.items(), key=lambda kv: -len(kv[1])):
        if len(ms) < 2:
            continue
        open(os.path.join(DIST, 'vendor', slug(v) + '.html'), 'w', encoding='utf-8').write(vendor_page(v, ms))
        vendor_urls.append(f"{SITE}/vendor/{slug(v)}.html")

    # ---- 榜单页（按上下文 / 模态 / 开源 / 免费 切） ----
    os.makedirs(os.path.join(DIST, 'cheapest'), exist_ok=True)
    band_urls = []
    bands = []
    allp = [m for m in models if m['p'] and m['p'] > 0]
    bands.append(('long-context', '长上下文模型价格：≥200k 谁最便宜',
                  '上下文 ≥200k tokens 的模型按输入价排序，适合整本 PDF、整库代码', 
                  sorted([m for m in allp if m['x'] >= 200000], key=price_num),
                  '上下文越大单价通常越高，这里只列 200k 以上的，方便直接比。'))
    bands.append(('cheapest-output', '输出价最低的模型：写长文看这个',
                  '按每百万输出 token 价格排序（生成比输入贵，长输出任务看这一列）',
                  sorted([m for m in allp if m['c']], key=lambda z: z['c']), 
                  '输入便宜不等于输出便宜，比值超过 1:4 的模型不适合长文生成。'))
    bands.append(('open-weight', '开源权重模型价格：可自托管的那批',
                  '开源权重（可自行部署）的模型按输入价排序',
                  sorted([m for m in allp if m['ow']], key=price_num),
                  '开源权重能自托管，但算力成本要自己算；这里给的是托管商挂牌价。'))
    bands.append(('vision', '视觉模型价格：能读图的',
                  '模态含 image 的模型按输入价排序',
                  sorted([m for m in allp if 'image' in (m['m'] or '')], key=price_num),
                  '图片按 token 折算，实际账单取决于分辨率。'))
    bands.append(('free', '免费通道清单：0 元能用的',
                  '输入价为 0 的模型，适合试跑与低量任务',
                  sorted([m for m in models if m['p'] == 0], key=lambda z: (-z['x'], z['n'])),
                  '免费通道通常有速率与并发限制，别放在生产主链路。'))
    bands.append(('cheap-input', '输入价最低的 50 个：便宜到能批量跑',
                  '每百万输入 token 最便宜的 50 个付费模型',
                  sorted(allp, key=price_num)[:50],
                  '低价模型多为小参数或蒸馏版，长链路任务先做质量抽检。'))
    bands.append(('million-context', '百万级上下文模型：一次塞进整个代码库',
                  '上下文 ≥1,000k tokens 的模型按输入价排序',
                  sorted([m for m in allp if m['x'] >= 1000000], key=price_num),
                  '百万上下文按 token 计费，一次全库读取的费用可能是普通调用的几十倍，先算再跑。'))
    bands.append(('short-context', '32k 以内的便宜模型：够用就别买大的',
                  '上下文 ≤32k 的付费模型按输入价排序',
                  sorted([m for m in allp if m['x'] <= 32768], key=price_num),
                  '分类、抽取、改写这类任务 32k 通常够，为不需要的上下文付钱是最常见的浪费。'))
    bands.append(('mid-price', '中位价附近：$0.4–$0.8 的主力区间',
                  '输入价落在中位价 0.8–1.6 倍的模型，多数团队的实际选择区间',
                  sorted([m for m in allp if 0.4 <= m['p'] <= 0.8], key=price_num),
                  '这个区间是能力与成本的分水岭，也是选型纠结最多的地方。'))
    for key, title, desc, ms, note in bands:
        if not ms:
            continue
        open(os.path.join(DIST, 'cheapest', key + '.html'), 'w', encoding='utf-8').write(band_page(key, title, desc, ms, note))
        band_urls.append(f"{SITE}/cheapest/{key}.html")

    # ---- sitemap / robots ----
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
          f"<url><loc>{SITE}/</loc><priority>1.0</priority></url>"]
    for m in models:
        sm.append(f"<url><loc>{SITE}/static/models/{m['s']}.html</loc><priority>0.8</priority></url>")
    sm += [f"<url><loc>{SITE}/pricing.html</loc><priority>0.9</priority></url>",
           f"<url><loc>{SITE}/calculator.html</loc><priority>0.9</priority></url>",
           f"<url><loc>{SITE}/new.html</loc><priority>0.9</priority></url>",
           f"<url><loc>{SITE}/partners.html</loc><priority>0.8</priority></url>",
           f"<url><loc>{SITE}/data.html</loc><priority>0.8</priority></url>",
           f"<url><loc>{SITE}/changes.html</loc><priority>0.9</priority></url>"]
    sm += [f"<url><loc>{u}</loc><priority>0.6</priority></url>" for u in urls]
    sm += [f"<url><loc>{u}</loc><priority>0.7</priority></url>" for u in alt_urls]
    sm += [f"<url><loc>{u}</loc><priority>0.7</priority></url>" for u in vendor_urls]
    sm += [f"<url><loc>{u}</loc><priority>0.7</priority></url>" for u in band_urls]
    sm += [f"<url><loc>{u}</loc><priority>0.85</priority></url>" for u in arch_urls]
    sm.append(f"<url><loc>{arch_index}</loc><priority>0.8</priority></url>")
    sm.append(f"<url><loc>{SITE}/sitemap.html</loc><priority>0.5</priority></url>")
    sm.append('</urlset>')
    open(os.path.join(DIST, 'sitemap.xml'), 'w', encoding='utf-8').write('\n'.join(sm))
    open(os.path.join(DIST, 'robots.txt'), 'w', encoding='utf-8').write(
        f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")

    # ---- HTML 站点地图（人看的） ----
    vlinks = ''.join(f"<li><a href='/vendor/{slug(v)}.html'>{html.escape(VENDOR_CN.get(v, v))}</a>（{len(ms)}）</li>"
                     for v, ms in sorted(by_vendor.items(), key=lambda kv: -len(kv[1])) if len(ms) >= 2)
    blinks = ''.join(f"<li><a href='/cheapest/{k}.html'>{html.escape(t)}</a></li>" for k, t, _, ms, _ in bands if ms)
    smap = f"""<h1>站点地图</h1><p class="sub">{n_model} 个模型页 · {n_cmp} 个对比页 · {n_alt} 个替代方案页 · {len(vendor_urls)} 个厂商页 · {len(band_urls)} 个榜单</p>
<h2>入口</h2><ul><li><a href="/">首页</a></li><li><a href="/pricing.html">价格榜（全部）</a></li><li><a href="/new.html">近 30 天新上架</a></li><li><a href="/app.html">交互版（搜索/排序）</a></li></ul>
<h2>按厂商</h2><ul>{vlinks}</ul>
<h2>按场景</h2><ul>{blinks}</ul>
<p class="note">机器可读的完整列表见 <a href="/sitemap.xml">sitemap.xml</a>。</p>"""
    open(os.path.join(DIST, 'sitemap.html'), 'w', encoding='utf-8').write(
        page_static('站点地图 · AI 模型价格库', f'{n_model} 个模型页、{n_cmp} 个对比页、{n_alt} 个替代方案页的全站索引。',
                    f'{SITE}/sitemap.html', smap))

    # ---- 单文件应用 ----
    open(os.path.join(DIST, 'index.html'), 'w', encoding='utf-8').write(home_page(models, st))
    open(os.path.join(DIST, 'pricing.html'), 'w', encoding='utf-8').write(pricing_page(models))
    open(os.path.join(DIST, 'new.html'), 'w', encoding='utf-8').write(new_page(models))
    open(os.path.join(DIST, 'calculator.html'), 'w', encoding='utf-8').write(calculator_page(models))
    open(os.path.join(DIST, 'partners.html'), 'w', encoding='utf-8').write(partners_page(models, st))
    open(os.path.join(DIST, 'data.html'), 'w', encoding='utf-8').write(data_page(models, st))
    open(os.path.join(DIST, 'feed.json'), 'w', encoding='utf-8').write(feed_json(models))
    open(os.path.join(DIST, 'changes.html'), 'w', encoding='utf-8').write(changes_page(models, st))
    open(os.path.join(DIST, 'feed.xml'), 'w', encoding='utf-8').write(rss_feed(models))
    app = open(os.path.join(HERE, 'app.tpl.html'), encoding='utf-8').read()
    payload = json.dumps([probe(m) for m in models], ensure_ascii=False, separators=(',', ':'))
    app = app.replace('/*__DATA__*/[]', payload).replace('__STATS__', json.dumps(st, ensure_ascii=False))
    open(os.path.join(DIST, 'app.html'), 'w', encoding='utf-8').write(app)

    print(json.dumps({'models': n_model, 'compare': n_cmp, 'alternatives': n_alt, 'vendors': len(vendor_urls),
                      'bands': len(band_urls), 'sitemap_urls': 4 + n_model + n_cmp + n_alt + len(vendor_urls) + len(band_urls) + 1 + 3,
                      'median': st['median'], 'cheapest': st['cheapest']['id'], 'free': st['free'],
                      'app_kb': round(os.path.getsize(os.path.join(DIST, 'app.html')) / 1024)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
