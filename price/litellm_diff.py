#!/usr/bin/env python3
"""每日重建 LiteLLM cost map 对照页（audit/litellm-diff/）。
输入: price/dist/feed.json（当日已生成）+ LiteLLM 公开 cost map。
输出: audit/litellm-diff/index.html + diff.json + diff.py（独立可复算版）。
失败不阻断主构建（workflow 里 continue-on-error），页面保留上一次成功版本。
"""
import html
import json
import os
import re
import time
import urllib.request
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "audit", "litellm-diff")
LITELLM = "https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json"
FEED_URL = "https://unclekfckfc.github.io/price/site/feed.json"


def fetch(url):
    for i in range(4):
        try:
            return json.load(urllib.request.urlopen(url, timeout=60))
        except Exception:
            if i == 3:
                raise
            time.sleep(3 * (i + 1))


def norm(s):
    s = s.lower().strip()
    return s[len("openrouter/"):] if s.startswith("openrouter/") else s


def compute(feed, L):
    Lk, bare = {}, {}
    for k, v in L.items():
        Lk.setdefault(norm(k), []).append((k, v))
        bare.setdefault(norm(k).split("/")[-1], []).append((k, v))
    exact, bareonly, absent = [], [], []
    for m in feed["models"]:
        mid = norm(m["id"])
        if mid in Lk:
            exact.append(m)
        elif mid.split("/")[-1] in bare:
            bareonly.append(m)
        else:
            absent.append(m)
    mism, ok, nocmp = [], 0, 0
    for m in exact:
        k, v = Lk[norm(m["id"])][0]
        li, lo = v.get("input_cost_per_token"), v.get("output_cost_per_token")
        mi, mo = m.get("input_per_mtok_usd"), m.get("output_per_mtok_usd")
        if None in (li, lo, mi, mo):
            nocmp += 1
            continue
        li, lo = li * 1e6, lo * 1e6
        if abs(li - mi) > max(1e-9, mi * 0.001) or abs(lo - mo) > max(1e-9, mo * 0.001):
            mism.append({"id": m["id"], "litellm_key": k, "ours_in": mi, "ours_out": mo,
                         "litellm_in": round(li, 6), "litellm_out": round(lo, 6)})
        else:
            ok += 1
    variant = [m["id"] for m in absent
               if re.search(r":(batch|tee|free)$", m["id"]) or m["id"].startswith("~")]
    base_missing = [m["id"] for m in absent if m["id"] not in variant]
    return {
        "schema": "litellm-costmap-diff-v1",
        "generated_at": feed["generated_at"],
        "compare_day": datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d"),
        "sources": {"ours": FEED_URL, "litellm": LITELLM},
        "method": ("key normalization: lowercase, strip openrouter/ prefix; exact key match first; "
                   "bare-name match reported separately as ambiguous; price compare per 1M tokens "
                   "with 0.1% tolerance"),
        "counts": {
            "feed_models": len(feed["models"]), "litellm_entries": len(L),
            "exact_match": len(exact), "price_agree": ok, "price_mismatch": len(mism),
            "bare_name_only": len(bareonly),
            "bare_name_ambiguous": sum(1 for m in bareonly
                                       if len(bare[norm(m["id"]).split("/")[-1]]) > 1),
            "absent_total": len(absent),
            "absent_openrouter_variants": len(variant),
            "absent_base_models": len(base_missing)},
        "price_mismatch": mism,
        "absent_base_models": base_missing,
        "absent_variants": variant,
    }


def render(d):
    c = d["counts"]
    day = d["compare_day"]
    rows = "".join(
        f"<tr><td><code>{html.escape(x['id'])}</code></td>"
        f"<td>${x['ours_in']} / ${x['ours_out']}</td>"
        f"<td>${x['litellm_in']} / ${x['litellm_out']}</td></tr>"
        for x in d["price_mismatch"])
    bm = "".join(f"<li><code>{html.escape(i)}</code></li>" for i in d["absent_base_models"])
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>LiteLLM cost map 对照 · {day} · AI 模型价格库</title>
<meta name="description" content="{c['feed_models']} 个 OpenRouter 挂牌价与 LiteLLM model_prices_and_context_window.json（{c['litellm_entries']} 条）逐键对照：{c['price_mismatch']} 条价格分歧、{c['absent_base_models']} 个基础模型未收录、{c['absent_openrouter_variants']} 个 OpenRouter 专有变体。每日自动重建，方法与全量 JSON 公开。">
<style>
body{{background:#0B0F14;color:#E6EDF7;font:15px/1.75 system-ui,-apple-system,"Segoe UI",sans-serif;max-width:960px;margin:0 auto;padding:36px 20px}}
a{{color:#5AB0FF;text-decoration:none}}code{{background:#131A23;padding:1px 5px;border-radius:4px;font-size:13px}}
table{{width:100%;border-collapse:collapse;font-size:14px;margin:14px 0}}
th,td{{text-align:left;padding:8px 6px;border-bottom:1px solid #1E2733}}
.small{{color:#8A99AC;font-size:13px}}h2{{font-size:18px;margin-top:34px}}
.cols{{columns:2;font-size:13px}}@media(max-width:640px){{.cols{{columns:1}}}}
</style></head><body>
<p class="small"><a href="/audit/">← 成本体检</a> · <a href="/price/site/">价格库首页</a></p>
<h1>LiteLLM cost map 对照 · {day}</h1>
<p>LiteLLM 用 <code>model_prices_and_context_window.json</code> 给请求计费；模型不在表里时按 $0 计（见其 issue #58561）。本页把我们的 <b>{c['feed_models']} 个 OpenRouter 挂牌价</b>（{d['generated_at']} 快照）与 LiteLLM 该文件 <b>{c['litellm_entries']} 条</b>（main 分支，{day} 拉取）逐键对照，每日随价格库自动重建。全部可复算：<a href="./diff.json">diff.json</a> · <a href="./diff.py">diff.py</a>。</p>
<h2>结果一览</h2>
<table><thead><tr><th>类别</th><th>数量</th><th>说明</th></tr></thead><tbody>
<tr><td>键完全匹配</td><td>{c['exact_match']}</td><td>其中 {c['price_agree']} 条价格一致（±0.1%），{c['price_mismatch']} 条分歧</td></tr>
<tr><td>价格分歧</td><td>{c['price_mismatch']}</td><td>见下表。两个来源口径不同，不据此断言谁错</td></tr>
<tr><td>仅裸名匹配</td><td>{c['bare_name_only']}</td><td>其中 {c['bare_name_ambiguous']} 个名字对应多个 LiteLLM 键，不能机械等同</td></tr>
<tr><td>LiteLLM 未收录 · OpenRouter 专有变体</td><td>{c['absent_openrouter_variants']}</td><td>:batch / :tee / :free / ~latest，属结构性缺口</td></tr>
<tr><td>LiteLLM 未收录 · 基础模型</td><td>{c['absent_base_models']}</td><td>完整清单见下</td></tr>
</tbody></table>
<h2>{c['price_mismatch']} 条价格分歧（USD / 百万 token，输入 / 输出）</h2>
<p class="small">我们是 OpenRouter 挂牌价（常含渠道折扣）；LiteLLM 记录的是其维护的厂商口径。分歧本身是事实，原因需逐条核。</p>
<table><thead><tr><th>模型</th><th>价格库（OpenRouter）</th><th>LiteLLM</th></tr></thead><tbody>{rows}</tbody></table>
<h2>{c['absent_base_models']} 个未收录的基础模型</h2>
<ul class="cols">{bm}</ul>
<h2>方法（可复算）</h2>
<p class="small">1）两边键转小写、去掉 openrouter/ 前缀后精确匹配；2）匹配不上的按最后一段裸名找，单列且标歧义，不算命中；3）价格换算到每百万 token，容差 0.1%；4）缺失按 :batch/:tee/:free/~ 前缀分为「专有变体」与「基础模型」。脚本输入即两个公开 JSON，任何人可重跑：<code>python3 diff.py</code>。</p>
<p class="small">数据许可 CC BY 4.0，署名可商用 · <a href="/price/site/feed.json">feed.json</a> · <a href="/audit/report/">免费自助成本报告</a></p>
</body></html>"""


STANDALONE = '''#!/usr/bin/env python3
"""LiteLLM cost map 对照脚本（可复算）。
用法: python3 diff.py  → 输出 diff.json 到 stdout。输入均为公开 URL，无凭据。
"""
import json, re, sys, time, urllib.request

FEED = "https://unclekfckfc.github.io/price/site/feed.json"
LITELLM = "https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json"

def get(url):
    for i in range(4):
        try:
            return json.load(urllib.request.urlopen(url, timeout=60))
        except Exception:
            if i == 3: raise
            time.sleep(3 * (i + 1))

def norm(s):
    s = s.lower().strip()
    return s[len("openrouter/"):] if s.startswith("openrouter/") else s

def main():
    feed, L = get(FEED), get(LITELLM)
    Lk, bare = {}, {}
    for k, v in L.items():
        Lk.setdefault(norm(k), []).append((k, v))
        bare.setdefault(norm(k).split("/")[-1], []).append((k, v))
    exact, bareonly, absent = [], [], []
    for m in feed["models"]:
        mid = norm(m["id"])
        if mid in Lk: exact.append(m)
        elif mid.split("/")[-1] in bare: bareonly.append(m)
        else: absent.append(m)
    mism, ok, nocmp = [], 0, 0
    for m in exact:
        k, v = Lk[norm(m["id"])][0]
        li, lo = v.get("input_cost_per_token"), v.get("output_cost_per_token")
        mi, mo = m.get("input_per_mtok_usd"), m.get("output_per_mtok_usd")
        if None in (li, lo, mi, mo): nocmp += 1; continue
        li, lo = li * 1e6, lo * 1e6
        if abs(li - mi) > max(1e-9, mi * 0.001) or abs(lo - mo) > max(1e-9, mo * 0.001):
            mism.append({"id": m["id"], "litellm_key": k, "ours_in": mi, "ours_out": mo,
                         "litellm_in": round(li, 6), "litellm_out": round(lo, 6)})
        else: ok += 1
    variant = [m["id"] for m in absent
               if re.search(r":(batch|tee|free)$", m["id"]) or m["id"].startswith("~")]
    base_missing = [m["id"] for m in absent if m["id"] not in variant]
    out = {
        "schema": "litellm-costmap-diff-v1",
        "generated_at": feed["generated_at"],
        "sources": {"ours": FEED, "litellm": LITELLM},
        "counts": {"feed_models": len(feed["models"]), "litellm_entries": len(L),
                   "exact_match": len(exact), "price_agree": ok,
                   "price_mismatch": len(mism), "incomparable": nocmp,
                   "bare_name_only": len(bareonly),
                   "bare_name_ambiguous": sum(1 for m in bareonly
                       if len(bare[norm(m["id"]).split("/")[-1]]) > 1),
                   "absent_total": len(absent),
                   "absent_openrouter_variants": len(variant),
                   "absent_base_models": len(base_missing)},
        "price_mismatch": mism,
        "absent_base_models": base_missing,
        "absent_variants": variant,
    }
    json.dump(out, sys.stdout, ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
'''


def main():
    feed_path = os.path.join(HERE, "dist", "feed.json")
    feed = json.load(open(feed_path, encoding="utf-8")) if os.path.exists(feed_path) else fetch(FEED_URL)
    d = compute(feed, fetch(LITELLM))
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "diff.json"), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
        f.write(render(d))
    with open(os.path.join(OUT, "diff.py"), "w", encoding="utf-8") as f:
        f.write(STANDALONE)
    print("litellm-diff", d["compare_day"], json.dumps(d["counts"], ensure_ascii=False))


if __name__ == "__main__":
    main()
