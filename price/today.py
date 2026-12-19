#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把「今天发这 5 封」抽成机器可读的 today.json / today.md。

outreach.py 已经每天按优先级轮换选 5 家，这里只做抽取，不改选人逻辑。
产物供每日 issue 使用：人只要点开链接、复制、发送。

注：本文件在 workflow 的 paths 里，改动它会触发一次整站重建（手动重跑用）。
"""
# 2026-12-19: 手动重跑一次（当日 09:17 cron 未产出构建，此处只动注释）
import json, os, re, html

DIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dist')
OUT = os.path.join(DIST, 'outreach')
SITE = os.environ.get('SITE_URL', 'https://aimodelprice.com').rstrip('/')
GH = 'https://github.com/unclekfckfc/unclekfckfc.github.io'


def main():
    src = os.path.join(OUT, 'index.html')
    s = open(src, encoding='utf-8').read()
    m = re.search(r'今天发这 5 封\s*·\s*([0-9-]+)', s)
    day = m.group(1) if m else ''
    block = s.split('<h1', 1)[1] if '<h1' in s else s
    items = []
    for li in re.findall(r"<li[^>]*>\s*<a href='([a-z0-9-]+\.html)'>([^<]+)</a>\s*<span[^>]*>([^<]*)</span>", block):
        slug, name, meta = li
        parts = [p.strip() for p in html.unescape(meta).split('·') if p.strip()]
        items.append({'slug': slug.replace('.html', ''), 'name': html.unescape(name),
                      'type': parts[0] if parts else '', 'route': parts[1] if len(parts) > 1 else '',
                      'page': f'{SITE}/outreach/{slug}',
                      'md': f'https://raw.githubusercontent.com/unclekfckfc/unclekfckfc.github.io/main/price/site/outreach/{slug.replace(".html", ".md")}'})
        if len(items) == 5:
            break
    data = {'day': day, 'count': len(items), 'items': items}
    json.dump(data, open(os.path.join(OUT, 'today.json'), 'w'), ensure_ascii=False, indent=1)

    lines = [f"## 今天发这 5 封 · {day}", '',
             '打开链接 → 点「复制主题+正文」→ 粘贴到邮件或对方表单。发完在下面打勾。', '']
    for it in items:
        lines.append(f"- [ ] **{it['name']}**（{it['type']}，{it['route']}）— "
                     f"[打开]({it['page']}) · [纯文本]({it['md']})")
    lines += ['', f"全量 20 家与话术：{SITE}/outreach/", f"线索状态：{GH}/blob/main/leads/leads.jsonl"]
    open(os.path.join(OUT, 'today.md'), 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    print(json.dumps({'day': day, 'items': len(items)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
