# -*- coding: utf-8 -*-
"""给价格库全部页面页脚插入 /bill/（AI 月账单计算器）入口。幂等：已带标记的页面跳过。

用法：python3 scripts/patch_bill_link.py [根目录，默认 price/site]
"""
import os
import sys

MARK = 'data-bill-link="1"'
SNIPPET = (
    '<div data-bill-link="1" style="max-width:1080px;margin:0 auto;padding:14px 20px 26px;'
    'border-top:1px solid #1C2533;color:#8A99AC;font-size:13px;line-height:1.7">'
    '算清你的 AI 月账单：<a href="https://unclekfckfc.github.io/bill/" style="color:#7DD3FC">'
    'AI 月账单计算器 →</a>（选模型、填月用量，看含重试的真实成本与更便宜的替代）</div>\n'
)

root = sys.argv[1] if len(sys.argv) > 1 else 'price/site'
patched = skipped = failed = 0

for dirpath, _dirs, files in os.walk(root):
    for fn in sorted(files):
        if not fn.endswith('.html'):
            continue
        p = os.path.join(dirpath, fn)
        try:
            s = open(p, encoding='utf-8').read()
        except (UnicodeDecodeError, OSError) as exc:
            print('skip', p, exc)
            failed += 1
            continue
        if MARK in s or '</body>' not in s:
            skipped += 1
            continue
        s = s.replace('</body>', SNIPPET + '</body>', 1)
        with open(p, 'w', encoding='utf-8') as fh:
            fh.write(s)
        patched += 1

print('patched=%d skipped=%d failed=%d' % (patched, skipped, failed))