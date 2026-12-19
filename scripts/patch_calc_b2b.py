# -*- coding: utf-8 -*-
"""一次性修补：给计算器页及其生成模板插入 B 端出口回链。幂等。"""

CTA = '''<div class="card" style="margin:22px 0 8px;border-color:#2C4A6B">
<div class="k">算完了，想让人把这套结论落到你的调用上？</div>
<p style="margin:8px 0 12px;color:#B6C2D2;font-size:14px;line-height:1.7">把「月输入 token / 月输出 token / 现在用哪个模型」三行字发给我，我按同一套算式先算一版回过去，不收费、不推销。要连迁移清单、风险检查和交付文档一起看，报价页有三档（快检 ¥2,000 起）。</p>
<p style="margin:0"><a href="https://unclekfckfc.github.io/audit/" style="display:inline-block;padding:10px 16px;border-radius:10px;background:#2F81F7;color:#fff;text-decoration:none;font-weight:600">看三档报价与交付 →</a><a href="https://afdian.com/a/ai-model-prices" style="display:inline-block;margin-left:10px;padding:10px 16px;border-radius:10px;border:1px solid #2C4A6B;color:#9FB3C8;text-decoration:none">爱发电主页私信</a></p>
</div>
'''

NOTE = '<p class="note">口径：挂牌价'
MARK = '看三档报价与交付'
TARGETS = ['price/gen.py', 'price/site/calculator.html']

changed = []
for path in TARGETS:
    try:
        s = open(path, encoding='utf-8').read()
    except FileNotFoundError:
        print('missing', path)
        continue
    if MARK in s:
        print('already patched', path)
        continue
    if NOTE not in s:
        print('anchor not found', path)
        continue
    s = s.replace(NOTE, CTA + NOTE, 1)
    open(path, 'w', encoding='utf-8').write(s)
    changed.append(path)

print('changed:', changed)
