# unclekfckfc.github.io

两个自动构建的公开项目。

## 1. AI 模型价格库（daily price index）

每天北京时间 09:17 自动抓取、生成、发布：**473 个 AI 模型的挂牌价格**（单源：OpenRouter 公开 API），
带价格变动记录。

- 站点：https://unclekfckfc.github.io/price/site/
- 价格总榜：https://unclekfckfc.github.io/price/site/pricing.html
- 全量快照 JSON：https://unclekfckfc.github.io/price/site/feed.json
- 变动 RSS：https://unclekfckfc.github.io/price/site/feed.xml
- 开放 API：https://unclekfckfc.github.io/price/site/api/v1/models.json
- 变动归档：https://unclekfckfc.github.io/price/site/changes/
- llms.txt：https://unclekfckfc.github.io/price/site/llms.txt

### 方法（为什么数字可以引用）

1. **单一数据源**：只从 OpenRouter 公开接口取数，不拼接厂商官网营销页，避免口径混杂。
2. **双次抓取**：同一次构建内间隔 20 秒抓两次，兜住瞬时错位。
3. **次日复核**：变动只有在“第二天价格仍是这个值”时才发布。源站在小时尺度上会抖动
   （例如 `qwen/qwen3.6-35b-a3b` 在 0.117 与 0.12 之间反复），这类抖动不会进 RSS 和分发文案。
4. **失败不静默**：页面数、关键文件、线上状态任一门禁不通，构建失败并自动开 issue。

### 字段

`id`、`name`、`vendor`、`input_usd_per_mtok`、`output_usd_per_mtok`、`context`、`modality`、`open_weight`。
免费模型输入价为 0，按量计费模型为 `null`（不伪装成 0）。

### 引用与授权

引用注明来源与抓取日期即可，无需事先许可。把数据嵌入产品、对外提供 API 或再分发需授权：
数据授权 $220/月，定制对比页 $420/篇。联系方式与下单页：
https://unclekfckfc.github.io/price/site/order.html

## 2. 有出处

每条消息标明出处与核验到哪儿。

## 构建

`.github/workflows/build-price.yml`：抓取 → 生成（约 2,800 页）→ 次日复核 →
外联文案 → 机器接口（llms.txt / API / 下单页）→ 发布 → IndexNow 推送 → 线上自检。
生成器在 `price/`：`gen.py`、`confirm.py`、`outreach.py`、`extra.py`。
