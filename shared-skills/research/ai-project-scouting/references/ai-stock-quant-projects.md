# AI 炒股 / 量化开源项目快照（2026-12 核查）

凡哥连发两条抖音「AI 股票神器」类 → 两个项目都用 GitHub API 核过。星数是 2026-12-22 的快照，引用时报日期。

## ZhuLinsen/daily_stock_analysis —「AI 每日复盘报告」

- GitHub ★78.5k / fork 60.3k / MIT / Python / 创建 2026-01-10；抖音口径「7.7万颗星」对得上。
- 定位：LLM 驱动的多市场（A股 / 港股 / 美股 / 日股 / 韩股 / 台股 / 澳股 / ETF）自选股分析系统。
- 流程：填 `STOCK_LIST` → 每个工作日 18:00（GitHub Actions）抓行情 / K线 / 技术指标 / 新闻 / 公告 → LLM 写「决策仪表盘」（核心结论、评分、趋势、买卖点位、风险警报、催化因素、操作检查清单）→ 推送 企微 / 飞书 / Telegram / Discord / Slack / 邮件。
- 数据源：AkShare / Baostock / YFinance 免费默认；Tushare / Longbridge 可选 token。新闻源 SerpAPI / Tavily / Bocha / Brave / MiniMax / SearXNG。
- 部署：GitHub Actions（fork → 填 Secrets → 开 Actions）、本地 `pip install -r requirements.txt`、Docker、Web 工作台 `python main.py --webui`（127.0.0.1:8000）。
- 其他：Agent 策略问股（20 种内置策略、多轮追问）、回测、持仓、图片 / CSV 导入、大盘复盘 `--market-review`。
- 免责声明原文：「本项目仅供学习和研究使用，不构成任何投资建议。股市有风险，投资需谨慎。作者不对使用本项目产生的任何损失负责。」
- 判词：对小白是「每天 5 分钟的看盘练习 + 信息整理」，不是赚钱机器；这条视频是「豆包工作」推广（多个号同款文案）。

## HKUDS/Vibe-Trading —「个人交易代理 / 量化研究实验室」

- GitHub ★42.2k / fork 6.7k / MIT / Python / 创建 2026-04-01；香港大学数据科学实验室 HKUDS（也做 LightRAG）。
- 定位：把金融问题变成研究报告、可运行回测、模拟组合；可授权券商实盘（设限额 + kill switch，项目自称 experimental、未在真实券商账户验证过）。
- 能力：31 个预设研究小组（多空辩论等）、478 个 alpha 因子（Qlib / Alpha101 / GTJA 等）、回测（A股涨跌停 / crypto funding / 期货保证金）、Paper Trading、Shadow Account、Options Lab、DCF / comps 估值、25 个行情数据源（A股 腾讯→东财）、20 家券商连接器（老虎 / 富途 / 长桥 / 盈透 / alpaca / binance / okx …）、CLI + Web（Docker :8899）+ MCP。
- 安装：Python 3.11–3.14 → `pip install vibe-trading-ai` → `vibe-trading init` → `vibe-trading`。Web：git clone → `agent/.env` 填 provider key → `docker compose up --build`。
- 免责声明：research and trading software, not investment advice；broker-trading 是实验性。
- 判词：比 daily_stock_analysis 重得多（量化研究室），小白门槛高；适合「想验证策略靠不靠谱」阶段。

## 怎么对比着讲

- 「没炒过股的人」→ 先看 daily_stock_analysis（轻、看得懂）；Vibe-Trading 等想认真研究策略再动。
- 评论区共同的怀疑要转述：「如果 AI 能判断买卖点 那股市谁还亏钱」——回答里要认这一条。
