# 券商 TMT 研究团队（优先级 C）

- 为什么找它：模型成本是 AI 应用毛利的关键变量
- 触达入口：机构总机 / 官网（不猜个人邮箱）
- 语言：中文
- 生成时间：2026-12-25

```
主题：2026-12-25 已复核的 AI 模型调价（12 条）+ 一个可复算的成本样例

你好，

我维护一个 AI 模型价格库，每天自动抓 488 个模型的挂牌价，变动只发布「次日复核仍成立」的条目，
避免把源站短时抖动写成「降价」。价格动得有多快：昨天有 12 条通过次日复核的调价（只有第二天仍成立的才发布）。幅度最大：MoonshotAI: Kimi Pro Latest -78.7%；MoonshotAI: Kimi K3.1 Pro -78.7%；DeepSeek: DeepSeek V4.1 Flash 1214 (TEE) -61.8%。

  变动归档（按日）：https://unclekfckfc.github.io/price/site/changes/
  已复核变动（JSON）：https://unclekfckfc.github.io/price/site/confirmed.json
  RSS：https://unclekfckfc.github.io/price/site/feed.xml

另有一个可直接引用、可复算的成本样例：月输入 400M、输出 120M、重试 8%，以 GPT-6.2-sol 为基线，
名义 $2,000.00/月、含重试 $2,160.00/月、分层路由 $643.20/月，月省 $1,516.80、年化 $18,201.60。
读者可以自己动手改参数验证：https://unclekfckfc.github.io/audit/report/

引用只需注明来源与快照日期。

— ModelPrice

```
