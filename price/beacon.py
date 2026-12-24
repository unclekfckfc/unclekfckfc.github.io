#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""给每个页面注入统计 + 页脚订阅入口 + 结构化数据，并在构建时抓回真实访问数。

- 只记 path / 来源（优先 ?src= 参数，其次 referrer 主机名）/ UA 截断 / 本地随机访客号；不种 cookie、不取 IP、不取账号。
- 数据落在自家 Supabase（cn-beijing），anon key 只允许 insert，读不到明细。
- 构建时读聚合视图 hits_daily，写 dist/stats.json 与 dist/stats/index.html。
- 页脚订阅入口每个页面出现一次（标记 data-foot="sub"）；邮件订阅表单每页一次（标记 data-sub="form"）。
- 模型页补 Product.offers.priceSpecification + FAQPage；数据页补 Dataset；
  计算器支持 ?u=&o=&m= 分享参数与复制链接。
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
SUB_MARK = 'data-sub="form"'
SCHEMA_MARK = 'data-schema="price-faq"'
CSV = 'https://raw.githubusercontent.com/unclekfckfc/ai-model-prices/main/data/models.csv'

BEACON = f"""<script {MARK}>(function(){{try{{
var k='pv_sid',s=localStorage.getItem(k);
if(!s){{s=Math.random().toString(36).slice(2)+Date.now().toString(36);localStorage.setItem(k,s);}}
var r='';try{{var q=(new URLSearchParams(location.search).get('src')||'').slice(0,40);r=q||(document.referrer?new URL(document.referrer).hostname:'');}}catch(e){{}}
var b={{path:location.pathname,ref:r,ua:(navigator.userAgent||'').slice(0,120),sid:s}};
fetch('{BASE}/rest/v1/pageviews',{{method:'POST',keepalive:true,
headers:{{'apikey':'{KEY}','Authorization':'Bearer {KEY}','Content-Type':'application/json','Prefer':'return=minimal'}},
body:JSON.stringify(b)}}).catch(function(){{}});
}}catch(e){{}}}})();</script>"""

FOOT = ('<div data-foot="sub" style="margin:34px 0 0;padding-top:14px;border-top:1px solid #1E2733;'
        'color:#8A99AC;font-size:13px">'
        f'<a style="color:#5AB0FF;text-decoration:none" href="{PREFIX}/subscribe/">免费订阅价格提醒</a>'
        f' · <a style="color:#5AB0FF;text-decoration:none" href="{CSV}">免费 CSV</a>'
        f' · <a style="color:#5AB0FF;text-decoration:none" href="{PREFIX}/data.html">字段与接口</a>'
        f' · <a style="color:#5AB0FF;text-decoration:none" href="{PREFIX}/stats/">访问数据</a></div>')

SUB = """<div data-sub="form" style="margin:26px 0 0;padding:16px 18px;border:1px solid #1E2733;border-radius:10px;background:#0E141C">
<div style="color:#C9D6E5;font-size:14px;margin-bottom:10px">价格真变了才发一封，多数日子没有；也可以 <a href="__FEED__">订阅 RSS</a>，不用留邮箱</div>
<form id="subf" style="display:flex;gap:8px;flex-wrap:wrap;margin:0">
<input id="sube" type="email" required placeholder="you@example.com" style="flex:1 1 220px;padding:9px 12px;border-radius:8px;border:1px solid #2A3A4E;background:#0A0F16;color:#E6EDF6;font-size:14px">
<button type="submit" style="padding:9px 16px;border-radius:8px;border:0;background:#2563EB;color:#fff;font-size:14px;cursor:pointer">免费收提醒</button>
</form>
<div id="subm" style="color:#8A99AC;font-size:12px;margin-top:8px">只发价格变更，不发广告，随时可退。</div>
</div>
<script data-sub="1">(function(){var f=document.getElementById('subf');if(!f)return;
f.addEventListener('submit',function(e){e.preventDefault();
var i=document.getElementById('sube'),m=document.getElementById('subm');var v=(i.value||'').trim();
if(!v||v.indexOf('@')<1){m.textContent='邮箱格式不对';return;}
var r='';try{var q=(new URLSearchParams(location.search).get('src')||'').slice(0,40);r=q||(document.referrer?new URL(document.referrer).hostname:'');}catch(x){}
fetch('__BASE__/rest/v1/subscribers',{method:'POST',keepalive:true,
headers:{'apikey':'__KEY__','Authorization':'Bearer __KEY__','Content-Type':'application/json','Prefer':'return=minimal'},
body:JSON.stringify({email:v,path:location.pathname,ref:r,ua:(navigator.userAgent||'').slice(0,120)})})
.then(function(x){m.textContent=x.ok?'已记录，通道开通后按名单通知你':(x.status===409?'这个邮箱已经订过了':'提交失败，稍后再试');if(x.ok)i.value='';})
.catch(function(){m.textContent='网络错误，稍后再试';});});})();</script>""".replace('__BASE__', BASE).replace('__KEY__', KEY).replace('__FEED__', PREFIX + '/feed.xml')

SHARE = """<script data-share="calc">(function(){
var q=new URLSearchParams(location.search);
var i=document.getElementById('tin'),o=document.getElementById('tout'),m=document.getElementById('cur');
function fire(e){try{e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}));}catch(x){}}
function sync(){var p=new URLSearchParams();if(i)p.set('u',i.value);if(o)p.set('o',o.value);if(m&&m.value)p.set('m',m.value);
try{history.replaceState(null,'',location.pathname+'?'+p.toString());}catch(x){}}
function restore(){
 if(q.get('u')!==null&&i)i.value=q.get('u');
 if(q.get('o')!==null&&o)o.value=q.get('o');
 if(q.get('m')&&m){var n=0,t=setInterval(function(){if(m.options.length>1||n++>40){clearInterval(t);m.value=q.get('m');fire(m);sync();}},50);}
 if(i)fire(i);if(o)fire(o);
}
var box=document.createElement('div');box.setAttribute('data-share','calc');
box.style.cssText='margin:16px 0 0;font-size:13px;color:#8A99AC';
box.innerHTML='<button id="cpbtn" style="padding:6px 12px;border-radius:8px;border:1px solid #2A3A4E;background:#0E141C;color:#7DD3FC;cursor:pointer">复制分享链接</button> <span id="cpm">用量与模型会写进链接，别人打开看到的是同一笔账</span>';
var host=document.querySelector('.cards');if(host&&host.parentNode)host.parentNode.insertBefore(box,host.nextSibling);
var b=document.getElementById('cpbtn');
if(b)b.addEventListener('click',function(){sync();var u=location.href;
 (navigator.clipboard?navigator.clipboard.writeText(u):Promise.reject()).then(function(){
   var e=document.getElementById('cpm');if(e)e.textContent='已复制：'+u.substring(0,72);},function(){
   var e=document.getElementById('cpm');if(e)e.textContent=u;});});
if(i)i.addEventListener('change',sync);if(o)o.addEventListener('change',sync);if(m)m.addEventListener('change',sync);
restore();
})();</script>"""


def _slug(mid):
    s = mid.lower().replace('/', '-').replace(':', '-')
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


def _models():
    """模型页 slug -> 模型记录，供结构化数据取真实价格。"""
    p = os.path.join(DIST, 'api', 'v1', 'models.json')
    try:
        d = json.load(open(p, encoding='utf-8'))
    except Exception:
        return {}
    ms = d.get('models') if isinstance(d, dict) else d
    out = {}
    for m in ms or []:
        out[_slug(str(m.get('id', '')))] = m
    return out


def _money(v):
    if v is None:
        return '按量计费'
    if float(v) == 0:
        return '免费（$0）'
    return f'${float(v):g} / 1M token'


def _offer(m, key, label):
    v = m.get(key)
    if v is None:
        return None
    return {'@type': 'Offer', 'name': label, 'price': float(v), 'priceCurrency': 'USD',
            'priceSpecification': {'@type': 'UnitPriceSpecification', 'price': float(v),
                                   'priceCurrency': 'USD',
                                   'referenceQuantity': {'@type': 'QuantitativeValue',
                                                         'value': 1000000, 'unitText': '1M tokens'}}}


def _faq(m, url):
    name = m.get('name') or m.get('id')
    i, o = m.get('input_usd_per_mtok'), m.get('output_usd_per_mtok')
    qa = [(f'{name} 每百万 token 多少钱？',
           f'输入 {_money(i)}，输出 {_money(o)}，币种 USD，口径为官方挂牌价。'),
          (f'{name} 的价格多久核对一次？',
           '每天抓取一次；变更采用次日复核，只有今天价格仍等于昨天才发布，避免把小时级抖动当成调价。'),
          ('这份价格数据能直接商用吗？',
           '可以。CSV 与 JSON 采用 CC BY 4.0 授权，无需注册即可下载。')]
    return {'@context': 'https://schema.org', '@type': 'FAQPage', 'url': url,
            'mainEntity': [{'@type': 'Question', 'name': q,
                            'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in qa]}


def schema():
    """给模型页补 offers.priceSpecification 与 FAQPage（幂等）。"""
    ms = _models()
    if not ms:
        return 0
    d = os.path.join(DIST, 'static', 'models')
    if not os.path.isdir(d):
        return 0
    n = 0
    for f in sorted(os.listdir(d)):
        if not f.endswith('.html'):
            continue
        m = ms.get(f[:-5])
        if not m or (m.get('input_usd_per_mtok') is None and m.get('output_usd_per_mtok') is None):
            continue
        p = os.path.join(d, f)
        s = open(p, encoding='utf-8').read()
        if SCHEMA_MARK in s:
            continue
        url = f'{SITE}/static/models/{f}'
        offers = [x for x in (_offer(m, 'input_usd_per_mtok', '输入'),
                              _offer(m, 'output_usd_per_mtok', '输出')) if x]
        state = {'changed': False}

        def _patch(mo):
            try:
                node = json.loads(mo.group(1))
            except Exception:
                return mo.group(0)
            if node.get('@type') != 'Product':
                return mo.group(0)
            node['url'] = url
            if offers:
                node['offers'] = offers if len(offers) > 1 else offers[0]
            state['changed'] = True
            return '<script type="application/ld+json">' + json.dumps(node, ensure_ascii=False) + '</script>'

        s = re.sub(r'<script type="application/ld\+json">(\{.*?\})</script>', _patch, s, flags=re.S)
        if '</body>' in s:
            s = s.replace('</body>', '<script type="application/ld+json" ' + SCHEMA_MARK + '>'
                          + json.dumps(_faq(m, url), ensure_ascii=False) + '</script></body>', 1)
            state['changed'] = True
        if state['changed']:
            open(p, 'w', encoding='utf-8').write(s)
            n += 1
    return n


def dataset_schema():
    """给数据页补 Dataset 结构化数据，进 Google Dataset Search 这类数据集索引。"""
    p = os.path.join(DIST, 'data.html')
    if not os.path.exists(p):
        return 0
    s = open(p, encoding='utf-8').read()
    if 'data-schema="dataset"' in s or '</body>' not in s:
        return 0
    ms = _models()
    today = __import__('datetime').datetime.now(
        __import__('datetime').timezone(__import__('datetime').timedelta(hours=8))).strftime('%Y-%m-%d')
    node = {'@context': 'https://schema.org', '@type': 'Dataset',
            'name': f'AI 模型 API 价格库（{len(ms)} 个模型，每天核对、次日复核）',
            'description': ('每 1M token 的输入/输出美元单价，覆盖主流商用与开源模型。'
                            '每天抓取一次，变更采用次日复核：只有今天价格仍等于昨天才发布，'
                            '避免把厂商小时级抖动当成调价。'),
            'url': f'{SITE}/data.html',
            'license': 'https://creativecommons.org/licenses/by/4.0/',
            'isAccessibleForFree': True,
            'creator': {'@type': 'Organization', 'name': 'AI 模型价格库', 'url': SITE},
            'keywords': ['LLM API pricing', 'token price', 'model comparison', 'AI 模型价格'],
            'variableMeasured': ['input price per 1M tokens (USD)', 'output price per 1M tokens (USD)'],
            'temporalCoverage': f'2026-07-16/{today}',
            'dateModified': today,
            'distribution': [
                {'@type': 'DataDownload', 'encodingFormat': 'text/csv', 'contentUrl': CSV},
                {'@type': 'DataDownload', 'encodingFormat': 'application/json',
                 'contentUrl': f'{SITE}/api/v1/models.json'}]}
    s = s.replace('</body>', '<script type="application/ld+json" data-schema="dataset">'
                  + json.dumps(node, ensure_ascii=False) + '</script></body>', 1)
    open(p, 'w', encoding='utf-8').write(s)
    return 1


def share_calc():
    """计算器支持 ?u=&o=&m= 分享参数，并给出复制链接按钮（幂等）。"""
    p = os.path.join(DIST, 'calculator.html')
    if not os.path.exists(p):
        return 0
    s = open(p, encoding='utf-8').read()
    if 'data-share="calc"' in s or '</body>' not in s:
        return 0
    s = s.replace('</body>', SHARE + '</body>', 1)
    open(p, 'w', encoding='utf-8').write(s)
    return 1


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
            if SUB_MARK not in s:
                add += SUB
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
    sch = schema()
    dsch = dataset_schema()
    sh = share_calc()
    n = inject()
    try:
        out = pull()
        print(json.dumps({'schema_patched': sch, 'dataset': dsch, 'share': sh,
                          'injected_pages': n, 'days': out['days'], 'views': out['total_views'],
                          'today': out['today']}, ensure_ascii=False))
    except Exception as e:
        # 统计服务不可用不应阻断发布，但要留下痕迹
        print(json.dumps({'schema_patched': sch, 'dataset': dsch, 'share': sh,
                          'injected_pages': n, 'stats_error': str(e)[:200]}, ensure_ascii=False))


if __name__ == '__main__':
    main()
