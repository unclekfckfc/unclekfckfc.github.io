#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给每个页面注入一行统计代码 + 一行页脚订阅入口，并在构建时抓回真实访问数。

- 只记 path / referrer 主机名 / UA 截断 / 本地随机访客号；不种 cookie、不取 IP、不取账号。
- 数据落在自家 Supabase（cn-beijing），anon key 只允许 insert，读不到明细。
- 构建时读聚合视图 hits_daily，写 dist/stats.json 与 dist/stats/index.html。
- 页脚订阅入口选定每个页面都出现一次（标记 data-foot="sub"），补上“只在首屏一处”的单一入口。
"""
import json, os, re, urllib.request
from urllib.parse import urlparse

DIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dist')
BASE = os.environ.get('SUPABASE_URL',
                      'https://br-witty-goat-8c4caec3.supabase.aidap-global.cn-beijing.volces.com').rstrip('/')
KEY = os.environ.get('SUPABASE_ANON', 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZS1wbGF0Zm9ybSIsInJvbGUiOiJhbm9uIiwiZXhwIjozNjk0ODc3MjEwfQ.oe0fUebJkvBX1nOaOOt6ZWmZmLVj-rEMd-1LXttsjuA')
SITE = os.environ.get('SITE_URL', 'https://aimodelprice.com').rstrip('/')
MARK = 'data-pv="1"'
PREFIX = os.environ.get('BASE_PATH', '').rstrip('/') or urlparse(SITE).path.rstrip('/')
FOOT_MARK = 'data-foot="sub"'
CSV = 'https://raw.githubusercontent.com/unclekfckfc/ai-model-prices/main/data/models.csv'

BEACON = f"""<script {MARK}>(function(){{try{{
var k='pv_sid',s=localStorage.getItem(k);
if(!s){{s=Math.random().toString(36).slice(2)+Date.now().toString(36);localStorage.setItem(k,s);}}
var r='';try{{r=document.referrer?new URL(document.referrer).hostname:'';}}catch(e){{}}
var b={{path:location.pathname,ref:r,ua:(navigator.userAgent||'').slice(0,120),sid:s}};
fetch('{BASE}/rest/v1/pageviews',{{method:'POST',keepalive:true,
headers:{{'apikey':'{KEY}','Authorization':'Bearer {KEY}','Content-Type':'application/json','Prefer':'return=minimal'}},
body:JSON.stringify(b)}}).catch(function(){{}});
}}catch(e){{}}}})();</script>"""

FOOT = ('<div data-foot="sub" style="margin:34px 0 0;padding-top:14px;border-top:1px solid #1E2733;'
        'color:#8A99AC;font-size:13px">'
        f'<a style="color:#5AB0FF;text-decoration:none" href="{PREFIX}/subscribe/">订阅每日变更 ¥68/月</a>'
        f' · <a style="color:#5AB0FF;text-decoration:none" href="{CSV}">免费 CSV</a>'
        f' · <a style="color:#5AB0FF;text-decoration:none" href="{PREFIX}/data.html">字段与接口</a>'
        f' · <a style="color:#5AB0FF;text-decoration:none" href="{PREFIX}/stats/">访问数据</a></div>')


def inject():
    n = 0
    for root, _, files in os.walk(DIST):
        for f in files:
            if not f.endswith('.html'):
                continue
            p = os.path.join(root, f)
            s = open(p, encoding='utf-8').read()
            if '</body>' not in s:
                continue
            add = ''
            if MARK not in s:
                add += BEACON
            if FOOT_MARK not in s:
                add += FOOT
            if not add:
                continue
            s = s.replace('</body>', add + '</body>', 1)
            open(p, 'w', encoding='utf-8').write(s)
            n += 1
    return n


def pull():
    req = urllib.request.Request(f'{BASE}/rest/v1/hits_daily?select=d,views,visitors&order=d.asc',
                                 headers={'apikey': KEY, 'Authorization': f'Bearer {KEY}'})
    rows = json.load(urllib.request.urlopen(req, timeout=30))
    day = rows[-1] if rows else None
    out = {'updated_at': __import__('datetime').datetime.now(
               __import__('datetime').timezone(__import__('datetime').timedelta(hours=8))
           ).strftime('%Y-%m-%d %H:%M'),
           'today': day, 'days': len(rows), 'total_views': sum(r['views'] for r in rows),
           'total_visitors_note': 'visitors 为日内独立访客号之和，跨日不去重',
           'series': rows}
    os.makedirs(os.path.join(DIST, 'stats'), exist_ok=True)
    json.dump(out, open(os.path.join(DIST, 'stats.json'), 'w'), ensure_ascii=False, indent=1)

    rows_html = ''.join(f"<tr><td>{r['d']}</td><td>{r['views']}</td><td>{r['visitors']}</td></tr>"
                        for r in rows[-30:][::-1])
    page = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>访问数据 · AI 模型价格库</title><meta name="robots" content="noindex">
<link rel="canonical" href="{SITE}/stats/"></head>
<body style="background:#0B0F14;color:#E6EDF7;font:15px/1.75 system-ui,sans-serif;max-width:820px;margin:0 auto;padding:40px 20px">
<p><a style="color:#5AB0FF;text-decoration:none" href="{PREFIX}/">← 返回价格库</a></p>
<h1>访问数据</h1>
<p>这是本站自己数的，不接第三方统计：页面加载时上报一次浏览，按天聚合。不种 cookie、不存 IP、不关联账号。</p>
<p>累计浏览 {out['total_views']} 次，覆盖 {out['days']} 天。最近 30 天：</p>
<div style="overflow-x:auto"><table style="width:100%;border-collapse:collapse;font-size:14px">
<thead><tr><th align="left">日期</th><th align="left">浏览</th><th align="left">独立访客号</th></tr></thead>
<tbody>{rows_html or '<tr><td colspan=3>暂无数据</td></tr>'}</tbody></table></div>
<p style="color:#6F7F93;font-size:13px">机器可读：<a style="color:#5AB0FF" href="{PREFIX}/stats.json">stats.json</a>。更新于 {out['updated_at']}。</p>
</body></html>"""
    open(os.path.join(DIST, 'stats', 'index.html'), 'w', encoding='utf-8').write(page)

    sp = os.path.join(DIST, 'sitemap.xml')
    if os.path.exists(sp):
        sm = open(sp, encoding='utf-8').read()
        if '/stats/' not in sm:
            sm = sm.replace('</urlset>', f'<url><loc>{SITE}/stats/</loc><changefreq>daily</changefreq></url></urlset>')
            open(sp, 'w', encoding='utf-8').write(sm)
    return out


def main():
    n = inject()
    try:
        out = pull()
        print(json.dumps({'injected_pages': n, 'days': out['days'], 'views': out['total_views'],
                          'today': out['today']}, ensure_ascii=False))
    except Exception as e:
        # 统计服务不可用不应阻断发布，但要留下痕迹
        print(json.dumps({'injected_pages': n, 'stats_error': str(e)[:200]}, ensure_ascii=False))


if __name__ == '__main__':
    main()
