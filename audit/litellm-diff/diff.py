#!/usr/bin/env python3
"""LiteLLM cost map 对照脚本（可复算）。
用法: python3 diff.py  → 输出 diff.json 到 stdout
输入均为公开 URL，无凭据。
口径: 键转小写、去 openrouter/ 前缀后精确匹配；裸名单列且标歧义；
价格换算到 USD/百万 token，容差 0.1%；缺失分「专有变体」与「基础模型」。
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
