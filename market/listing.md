# 上架包：AI Model Prices API

三样东西，导入即可上架：`openapi.json`（线上已有）、本页文案、三档定价。支付由平台代收，你只提交一次。

## 一、RapidAPI 上架（唯一需要人工的一步，约 10 分钟）

1. 注册 https://rapidapi.com/provider （需绑定收款方式，平台按月打款）
2. Add New API → 填 Base URL：`https://unclekfckfc.github.io/price/site`
3. Import OpenAPI：上传 `https://unclekfckfc.github.io/price/site/openapi.json`
4. Pricing 照抄下面三档
5. 提交审核（通常 1–3 个工作日）

## 二、可直接粘的文案

**Title**
AI Model Prices — Daily Verified

**Short description (≤120 chars)**
Per-1M-token prices for 473 models, refreshed twice daily, with a next-day confirmation gate on every change.

**Long description**
Most price lists are scraped once and never re-checked. Providers move prices by 1–3% within hours, so naive diffing reports "price cuts" that were never real.

This API publishes a price only after the new value holds for two consecutive days. You get:
- 473 models with input/output price per 1M tokens, context window, and modality
- Vendor, model id, and naming as published by the source
- A change feed for the last 90 days (first seen / confirmed / delta)
- Daily update, no key rotation, JSON and CSV

Fields: `id, name, vendor, input_usd_per_mtok, output_usd_per_mtok, context, modality`

Free tier gives you today's snapshot. Paid tiers add the change feed and history.

**FAQ**
- How fresh? Pulled twice daily; published once per day.
- Why is a price sometimes missing? Some models are metered per request or free; they appear with an empty price rather than 0.
- Can I use it commercially? Yes, with attribution to the source URL.

## 三、定价（RapidAPI 三档）

| 档位 | 价格 | 配额 | 内容 |
|---|---|---|---|
| Basic | Free | 100 次/天 | 当日快照（`/api/v1/models.json`） |
| Pro | $9/月 | 10,000 次/天 | 全量 CSV + 每日更新 |
| Ultra | $49/月 | 不限 | 变更 feed + 90 天历史 + 定制导出 |

## 四、如果不想用 RapidAPI

同一条 OpenAPI 可原样导入 Apify（Actor → API）、Zapier（需 3.0）、Make。Base URL 不用改。
