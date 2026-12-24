#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""付款页 + 订阅落页。

支付通道由环境变量切换，不必改代码：
  PAY_URL_DATA / PAY_URL_CUSTOM / PAY_URL_MONITOR = 微信/支付宝/Stripe/收款链接
  未配置时：数据授权默认指向爱发电订阅页（AFDIAN_URL），其余显示“申请付款链接”。
输出：dist/pay.html、dist/pay/index.html、dist/subscribe/；并把 /pay/ 与 /subscribe/ 链进 sitemap.xml；
     同时给首页首屏挂上“免费 CSV + 订阅”两个入口。
路径前缀 BASE_PATH 未注入时，直接从 SITE_URL 推导，避免 CI 漏传环境变量。
"""
import html, json, os
from urllib.parse import quote, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, 'dist')
SITE = os.environ.get('SITE_URL', 'https://aimodelprice.com').rstrip('/')
BASE = os.environ.get('BASE_PATH', '').rstrip('/') or urlparse(SITE).path.rstrip('/')
GH_ISSUES = 'https://github.com/unclekfckfc/unclekfckfc.github.io/issues/new'
MAIL = os.environ.get('CONTACT_MAIL', '330190191@qq.com')

DARK = ("background:#0B0F14;color:#E6EDF7;font:15px/1.75 system-ui,-apple-system,"
        "Segoe UI,sans-serif;max-width:900px;margin:0 auto;padding:40px 20px")
A = 'color:#5AB0FF;text-decoration:none'
CARD = 'background:#121821;border:1px solid #1E2733;border-radius:10px;padding:16px 18px;margin:12px 0'
BTN = ('display:inline-block;background:#1F6FEB;color:#fff;padding:10px 18px;border-radius:8px;'
       'text-decoration:none;font-size:14px')

AFDIAN = os.environ.get('AFDIAN_URL', 'https://afdian.com/a/ai-model-prices').strip()

try:
    from subscribe_block import SUB_BLOCK
except Exception:
    SUB_BLOCK = ''

TIERS = [
    ('数据授权', '¥68', '月', 'PAY_URL_DATA',
     ['每日更新的 CSV / JSON 价目表（{count} 个模型，链接不变）',
      '变更摘要（价格真变了才发，多数日子没有）：本周谁涨价、谁降价、幅度多少',
      '可商用（CC BY 4.0）；不转售原始数据',
      '按月起停，未使用天数按比例退'], '数据授权'),
    ('定制对比 / 内容共建', '$420', '篇', 'PAY_URL_CUSTOM',
     ['指定 5–20 个模型或场景，出数据与页面',
      '5 个工作日内交付，可署名共建',
      '一次交付，7 天内可要求一次修改'], '定制对比'),
    ('涨价监控', '$120', '月', 'PAY_URL_MONITOR',
     ['你给的模型清单，变动 2 小时内推送（Webhook / 邮件）',
      '含变动幅度与前后价对比', '按月起停'], '涨价监控'),
]


def stats():
    try:
        d = json.load(open(os.path.join(DIST, 'feed.json'), encoding='utf-8'))
        return d.get('generated_at'), len(d.get('models', []))
    except Exception:
        return None, None


def card(name, price, per, env, bullets, slug):
    url = (os.environ.get(env) or '').strip()
    if not url and env == 'PAY_URL_DATA' and AFDIAN:
        url = AFDIAN
    lis = ''.join(f'<li>{html.escape(b)}</li>' for b in bullets)
    if url:
        action = f'<a style="{BTN}" href="{html.escape(url)}">在线支付 {price}</a>'
        rail = '在线支付：爱发电（微信 / 支付宝），付款即刻生效，链接不变'
    else:
        title = quote(f'[付款] {name} {price}/{per}', safe='')
        body = quote(f'档位：{name}（{price}/{per}）\n开票信息：\n'
                     f'付款方式偏好（微信/支付宝/对公转账）：\n用途一句话：\n', safe='')
        action = (f'<a style="{BTN}" href="{GH_ISSUES}?title={title}&amp;body={body}'
                  f'&amp;labels=business">申请付款链接</a>'
                  f'<a style="margin-left:12px;font-size:13px;{A}" '
                  f'href="mailto:{MAIL}?subject={title}">或发邮件</a>')
        rail = '人工开具：提交后 1 个工作日内发一次性付款链接（微信 / 支付宝 / 对公转账）'
    return f"""<div style="{CARD}">
<div style="display:flex;justify-content:space-between;align-items:baseline;gap:12px">
<strong style="font-size:17px">{html.escape(name)}</strong>
<span style="font-size:22px;font-weight:600">{price}<span style="font-size:13px;color:#8A99AC">/{per}</span></span></div>
<ul style="margin:10px 0 12px;padding-left:20px;color:#C6D2E1">{lis}</ul>
<p style="margin:0 0 12px;color:#8A99AC;font-size:13px">{rail}</p>
{action}</div>"""


CTA_MARK = 'data-cta="sub"'
CTA = ('<div data-cta="sub" style="margin:16px 0 4px;display:flex;gap:10px;flex-wrap:wrap;align-items:center">'
       '<a href="{base}/subscribe/" style="display:inline-block;background:#1F6FEB;color:#fff;padding:10px 16px;border-radius:8px;'
       'text-decoration:none;font-size:14px">免费收价格变动提醒</a>'
       '<a href="https://raw.githubusercontent.com/unclekfckfc/ai-model-prices/main/data/models.csv" '
       'style="display:inline-block;border:1px solid #2B3A4D;color:#E6EDF7;'
       'padding:10px 16px;border-radius:8px;text-decoration:none;font-size:14px">免费下载 CSV</a>'
       '<span style="font-size:13px;color:#8A99AC">变更只在次日复核通过后发布，不把小时级抖动当调价。</span>'
       '</div>')


def inject_home_cta():
    """在首页首屏挂上“免费 CSV + 订阅”两个入口；重复构建不会叠加。"""
    hp = os.path.join(DIST, 'index.html')
    if not os.path.exists(hp):
        return False
    s = open(hp, encoding='utf-8').read()
    if CTA_MARK in s:
        return False
    anchor = '<div class="cards">'
    if anchor not in s:
        return False
    s = s.replace(anchor, CTA.format(base=BASE) + anchor, 1)
    open(hp, 'w', encoding='utf-8').write(s)
    return True


def build_subscribe():
    """外部帖子/简介用的落页：一个页面说清“免费拿什么、付费买什么、不满意怎么退”。"""
    day, count = stats()
    csv_url = 'https://raw.githubusercontent.com/unclekfckfc/ai-model-prices/main/data/models.csv'
    page = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI 模型价格表 · 免费价格提醒与 CSV</title>
<meta name="description" content="{count} 个 AI 模型的每日挂牌价，免费 CSV / JSON 直接下载；留邮箱免费接收价格变动提醒，¥68/月 变更摘要为可选升级。变更只在次日复核通过后发布。">
<link rel="canonical" href="{SITE}/subscribe/">
</head><body style="{DARK}">
<p><a style="{A}" href="{BASE}/">← 返回价格库</a></p>
<h1>先免费拿，需要再升级</h1>
{SUB_BLOCK}
<p>{count} 个模型，单位是每百万 token 的美元价，每天重新抓取。下面都不用注册。</p>

<div style="{CARD}">
<strong style="font-size:17px">一、免费</strong>
<ul style="margin:10px 0 12px;padding-left:20px;color:#C6D2E1">
<li>留邮箱：哪家涨价、哪家降价，及时通知你（见上方表单）</li>
<li>全量 CSV / JSON，链接固定不变，可以直接写进脚本</li>
<li>每天更新，变动记录公开可查</li>
</ul>
<a style="{BTN}" href="{csv_url}">下载 CSV</a>
<a style="margin-left:12px;font-size:13px;{A}" href="{BASE}/api/v1/models.json">或取 JSON</a>
<p style="margin:6px 0 0;color:#8A99AC;font-size:12px">邮件提醒通道准备中；先留邮箱，开通后按名单通知，不发广告。</p>
</div>

<div style="{CARD}">
<strong style="font-size:17px">二、¥68/月 升级（可选）</strong>
<ul style="margin:10px 0 12px;padding-left:20px;color:#C6D2E1">
<li>变更摘要（价格真变了才发，多数日子没有）：本周谁涨价、谁降价、幅度多少</li>
<li>定制导出：按你的字段和口径出表，48 小时内交付</li>
<li>退款：首次付款 7 天内按未使用天数全额退，不需要理由</li>
</ul>
<a style="{BTN}" href="{AFDIAN or (BASE + '/pay/')}">去订阅 ¥68/月</a>
<span style="margin-left:12px;font-size:13px;color:#8A99AC">微信 / 支付宝</span>
</div>

<h2>为什么值得看这份数</h2>
<ul style="color:#C6D2E1">
<li>大多数价格站直接把接口当前值刷出去，厂商在两小时里抖动 3% 就显示成「降价」。</li>
<li>这里取昨天相对前天的差异，再看今天是否仍等于昨天，一致才发布；不一致就不发布。</li>
<li>所以大部分日子变更列表是空的——这本来就是目的，不是没人维护。</li>
</ul>
<p style="color:#6F7F93;font-size:13px">数据 CC BY 4.0，署名即可商用；
<a style="{A}" href="{BASE}/changes/">看历史变更</a> ·
<a style="{A}" href="{BASE}/picks/">按真实用量算月成本</a> ·
<a style="{A}" href="{BASE}/data.html">字段与接口</a></p>
</body></html>"""
    os.makedirs(os.path.join(DIST, 'subscribe'), exist_ok=True)
    for p in ('subscribe.html', 'subscribe/index.html'):
        open(os.path.join(DIST, p), 'w', encoding='utf-8').write(page)

    sp = os.path.join(DIST, 'sitemap.xml')
    if os.path.exists(sp):
        sm = open(sp, encoding='utf-8').read()
        if '/subscribe/' not in sm:
            sm = sm.replace('</urlset>',
                            f'<url><loc>{SITE}/subscribe/</loc><changefreq>weekly</changefreq></url></urlset>')
            open(sp, 'w', encoding='utf-8').write(sm)
    return True


def main():
    day, count = stats()
    head = (f'数据每天 {day} 更新，当前 {count} 个模型。' if day and count else '数据每日更新。')
    cards = ''.join(card(*t) for t in TIERS)
    page = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>付款 · AI 模型价格库</title>
<meta name="description" content="数据授权 ¥68/月、定制对比 $420/篇、涨价监控 $120/月。金额、交付物、SLA 与退款规则写在页面上，付款后按约定开通。">
<link rel="canonical" href="{SITE}/pay/">
</head><body style="{DARK}">
<p><a style="{A}" href="{BASE}/">← 返回价格库</a></p>
<h1>付款</h1>
<p>价格是公开的，不用谈。{head}三档都是固定金额，付款前可以先要样例。</p>
{cards}
<h2>付款后怎么开通</h2>
<ul style="color:#C6D2E1">
<li>在线支付（爱发电）：付款成功即刻生效，交付就是页面上那份固定 CSV / JSON 地址，链接不变，随时取。</li>
<li>人工开具：收到付款链接当天完成支付，24 小时内开通；对公转账以到账为准。</li>
<li>开通内容：每日更新的 CSV / JSON 价目表 + 变更摘要（价格真变了才发；发在你的订阅动态里）。</li>
<li>退款：首次付款 7 天内不满意，按未使用天数全额退，不需要理由。</li>
</ul>
<h2>不会发生的事</h2>
<ul style="color:#C6D2E1">
<li>不索要你的账号、密码、API Key，也不需要预充值到余额。</li>
<li>不承诺源站价格本身准确：所有数字标注抓取时间与来源，变动只发布次日复核通过的条目。</li>
</ul>
<p style="color:#6F7F93;font-size:13px">免费先用：<a style="{A}" href="{BASE}/api/v1/models.json">全量 JSON</a> ·
<a style="{A}" href="{BASE}/picks/">按真实用量算月成本</a> · <a style="{A}" href="{BASE}/order.html">档位说明</a></p>
</body></html>"""
    home_cta = inject_home_cta()
    build_subscribe()
    os.makedirs(os.path.join(DIST, 'pay'), exist_ok=True)
    for p in ('pay.html', 'pay/index.html'):
        open(os.path.join(DIST, p), 'w', encoding='utf-8').write(page)

    # order.html 里加一个“看固定金额”的入口
    op = os.path.join(DIST, 'order.html')
    if os.path.exists(op):
        s = open(op, encoding='utf-8').read()
        if '/pay/' not in s:
            s = s.replace('<h2>付款与交付</h2>',
                          '<p><a style="display:inline-block;border:1px solid #2B3A4D;color:#E6EDF7;'
                          'padding:9px 16px;border-radius:8px;text-decoration:none;font-size:14px" '
                          f'href="{BASE}/pay/">看固定金额与付款方式 →</a></p>\n<h2>付款与交付</h2>', 1)
            open(op, 'w', encoding='utf-8').write(s)

    # sitemap 补一条 /pay/
    sp = os.path.join(DIST, 'sitemap.xml')
    if os.path.exists(sp):
        sm = open(sp, encoding='utf-8').read()
        if '/pay/' not in sm:
            sm = sm.replace('</urlset>',
                            f'<url><loc>{SITE}/pay/</loc><changefreq>monthly</changefreq></url></urlset>')
            open(sp, 'w', encoding='utf-8').write(sm)

    live = [t[0] for t in TIERS if (os.environ.get(t[3]) or '').strip()]
    if AFDIAN and '数据授权' not in live:
        live.append('数据授权@afdian')
    print(json.dumps({'pay_page': 'dist/pay/index.html',
                      'online_rails': live or 'none (manual invoice)',
                      'count': count, 'day': day, 'home_cta': home_cta,
                      'base': BASE or '(root)'}, ensure_ascii=False))


if __name__ == '__main__':
    main()
