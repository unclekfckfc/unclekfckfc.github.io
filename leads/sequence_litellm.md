# LiteLLM（BerriAI）触达序列 · L006

渠道已核实（2026-12-18）：官网公开两个 Calendly 入口 + Discord，无需猜邮箱。
- 主入口：https://calendly.com/luke-berri/intro-meeting （HTTP 200）
- 备入口：https://calendly.com/varoon-berri/intro-call （HTTP 200）
- 社区：https://discord.com/invite/wuPM9dRgDw
- 不使用公开 issue 区发商务提案（会像垃圾信息，且容易被举报）

## D0（今天）：约 15 分钟

在 Calendly 选任意 15 分钟时段，预约表单的 "Please share anything that will help prepare for our meeting" 粘贴下面这段：

```
Purpose: a verified price feed for LiteLLM's cost tracking and routing decisions.

We maintain a daily price table for 473 models (per-1M-token input/output, context, modality), pulled from OpenRouter twice a day. The part that may matter to you: we only publish a price change after the new value holds for two consecutive days — a next-day confirmation gate. It exists because several providers flap by 1-3% within hours, which makes naive diffing produce false "price dropped" signals.

Free two-week trial, no signup, plain CSV:
https://raw.githubusercontent.com/unclekfckfc/ai-model-prices/main/data/models.csv

Fields: id, name, vendor, input_usd_per_mtok, output_usd_per_mtok, context, modality. CC BY 4.0.

If it fits, licensing starts at $2k/mo (semi-exclusive, includes the change feed and a custom export). If it does not fit, tell me and I will stop here.
```

## D0 之后 3 天：未回则一次短跟进（Discord 或同一 Calendly 线程）

```
Follow-up on the price feed — did the CSV import cleanly into your cost model?

If the schema is wrong for you, tell me which fields you actually need (e.g. cache-read price, batch price, tiered pricing above 200k context) and I will send that export instead of the generic one.
```

## D0 之后 7 天：最后一封，给结论并退出

```
Closing the loop — I will stop following up after this.

The dataset keeps updating daily here: https://github.com/unclekfckfc/ai-model-prices
If change-level alerts become useful later (which model moved, by how much, confirmed next day), reply and I will turn them on for you.
```

## 15 分钟会议议程（四段，每段 3 分钟 + 3 分钟问答）

1. 你现在的价格数据来自哪里，多久更新一次，谁在维护（先听后说）。
2. 我这边的差异只有一条：次日复核门禁，能区分“真调价”和“源站抖动”。
3. 现场打开 `data/models.csv` 与 `api/v1/models.json`，让对方当场判定字段是否够用。
4. 报价：$2k/月半独家（含变更 feed + 定制导出）；不接受就退到 $220/月标准档，再不行就结束，不留悬念。

## 判定条件

- 预约成功 → `status=contacted`，`last_touch` 写预约日。
- 会上要了定制字段 → `status=negotiating`，24 小时内交导出。
- 7 天无回 → `status=no_response`，转下一家（Portkey）。
