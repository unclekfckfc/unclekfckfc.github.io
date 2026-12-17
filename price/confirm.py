#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""次日确认门禁：只有「第二天复核仍成立」的调价才进 RSS 与分发文案。

规则
  candidate = 昨天相对前天的差异（D-1 vs D-2）
  confirmed = candidate 中，今天价格与昨天一致的条目
  反转的（今天又回来了）直接丢掉，不对外发布。
"""
import json, os, glob, datetime, html

HERE = os.path.dirname(os.path.abspath(__file__))
SNAP = os.path.join(HERE, 'data', 'snapshots')
DIST = os.path.join(HERE, 'dist')
SITE = os.environ.get('SITE_URL', 'https://aimodelprice.com').rstrip('/')
THRESH = 0.005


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


def load_snaps():
    out = []
    for f in sorted(glob.glob(os.path.join(SNAP, '*.json'))):
        day = os.path.basename(f)[:-5]
        try:
            out.append((day, json.load(open(f, encoding='utf-8'))))
        except Exception as e:
            print('skip', f, e)
    return out


def names():
    p = os.path.join(HERE, 'data', 'models.json')
    if not os.path.isfile(p):
        return {}
    return {m['s']: m['n'] for m in json.load(open(p, encoding='utf-8'))}


def diff(s1, s2):
    out = {}
    for k, v in s2.items():
        o = s1.get(k)
        if not o or not v:
            continue
        op, np = o[0], v[0]
        if op is None or np is None or not op or not np:
            continue
        pct = (np - op) / op * 100
        if abs(pct) >= THRESH * 100:
            out[k] = (op, np, pct)
    return out


def main():
    snaps = load_snaps()
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d')
    nm = names()
    confirmed, d_src = [], ''
    if len(snaps) >= 3:
        (d0, s0), (d1, s1), (d2, s2) = snaps[-3], snaps[-2], snaps[-1]
        d_src = d1
        for k, (op, np, pct) in diff(s0, s1).items():
            now = (s2.get(k) or [None])[0]
            if now is None or np is None:
                continue
            if abs(now - np) <= max(1e-6, np * THRESH):
                confirmed.append({'slug': k, 'name': nm.get(k, k), 'from': op, 'to': np, 'pct': pct})
        confirmed.sort(key=lambda z: z['pct'])
    else:
        d_src = snaps[-1][0] if snaps else ''

    down = [c for c in confirmed if c['pct'] < 0]
    up = [c for c in confirmed if c['pct'] > 0]

    items = []
    if confirmed:
        if down:
            head = '降幅最大：%s %s → %s /M（%+.1f%%）' % (
                confirmed[0]['name'], money(confirmed[0]['from']), money(confirmed[0]['to']), confirmed[0]['pct'])
        else:
            head = '涨幅最大：%s %s → %s /M（%+.1f%%）' % (
                confirmed[-1]['name'], money(confirmed[-1]['from']), money(confirmed[-1]['to']), confirmed[-1]['pct'])
        title = '%s：确认 %d 个模型调价（%d 降 / %d 涨）' % (d_src, len(confirmed), len(down), len(up))
        desc = '%s。已次日复核：当天价与前一天一致，不是源站短时波动。' % head
        link = '%s/changes/%s.html' % (SITE, d_src)
        items.append((title, desc, link))

    ents = ''.join(
        '<item><title>%s</title><link>%s</link><guid>%s</guid><description>%s</description></item>'
        % (html.escape(t), u, u, html.escape(ds)) for t, ds, u in items)
    os.makedirs(DIST, exist_ok=True)
    open(os.path.join(DIST, 'feed.xml'), 'w', encoding='utf-8').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0"><channel><title>AI 模型价格变动（次日确认）</title>'
        '<link>%s/changes.html</link><description>只发布次日复核仍成立的调价，源站短时波动不记</description>'
        '<language>zh-cn</language>%s</channel></rss>' % (SITE, ents))

    os.makedirs(os.path.join(DIST, 'social'), exist_ok=True)
    if confirmed:
        lines = '；'.join('%s %s→%s（%+.1f%%）' % (c['name'], money(c['from']), money(c['to']), c['pct'])
                         for c in confirmed[:3])
        x = ('%s 确认调价 %d 条（%d 降 %d 涨）\n%s\n次日复核过才发，源站短时波动不算。\n%s/changes/'
             % (d_src, len(confirmed), len(down), len(up), lines, SITE))
        jk = ('%s 确认调价 %d 条\n\n%s\n\n口径：只发第二天价格还是这个数的变动，'
              '当日快照差异只留档不发布。\n全部模型：%s/\n变动归档：%s/changes/'
              % (d_src, len(confirmed), lines, SITE, SITE))
        hn = ('Confirmed LLM price changes, %s (%d models)\n\n%s\n\n'
              'Rule: a change is published only if the price still holds the next day, '
              'so single-hour source fluctuations never appear here.\n%s/changes/'
              % (d_src, len(confirmed), lines, SITE))
    else:
        x = jk = hn = ('%s 无已确认调价（候选差异未通过次日复核）。%s/changes/' % (today, SITE))
    open(os.path.join(DIST, 'social', today + '.txt'), 'w', encoding='utf-8').write(
        '=== X ===\n%s\n\n=== 即刻 ===\n%s\n\n=== HN ===\n%s\n' % (x, jk, hn))

    days = sorted([f[:-4] for f in os.listdir(os.path.join(DIST, 'social')) if f.endswith('.txt')], reverse=True)[:60]
    rows = ''.join("<li><a href='/%s.txt'>%s</a></li>" % (d, d) for d in days)
    open(os.path.join(DIST, 'social', 'index.html'), 'w', encoding='utf-8').write(
        "<!doctype html><html lang=zh-CN><meta charset=utf-8><title>每日分发文案</title>"
        "<meta name=viewport content='width=device-width,initial-scale=1'>"
        "<body style='font:15px/1.7 system-ui;max-width:720px;margin:40px auto;padding:0 20px;background:#0B0F14;color:#E6EDF7'>"
        "<h1>每日分发文案</h1><p style='color:#8A99AC'>每天构建自动生成，只含已次日复核的调价；直接复制发到 X / 即刻 / HN。</p>"
        "<ul>%s</ul><p><a style='color:#7DD3FC' href='/'>返回价格库</a></p></body></html>" % rows)

    json.dump({'generated_at': today, 'source_day': d_src, 'confirmed': confirmed},
              open(os.path.join(DIST, 'confirmed.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, separators=(',', ':'))
    print(json.dumps({'day': today, 'source_day': d_src, 'confirmed': len(confirmed),
                      'down': len(down), 'up': len(up)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
