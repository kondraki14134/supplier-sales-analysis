# 简历表述参考

> 按投递岗位挑一条用；数字请按你的真实使用频次微调，面试时要能解释口径。

## 一句话版（项目列表）

**供应商销售分析自动化** ｜ Python · OpenPyXL · 本地 Web UI
独立开发报表自动化工具，把 3 张内部报表的下载、库存匹配、平台拆分、25 个月销量透视与涨跌标记整合为一次点击，单次 25 分钟 → 约 1 分钟，年省约 50 小时。

## 三条版（推荐）

- 独立开发**供应商销售分析自动化工具**（Python + OpenPyXL + 标准库 Web UI），打通「报表下载 → SKU 库存匹配 → eBay/Amazon 拆表 → SKU×月份透视 → 环比同比标记 → 成品归档」六步链路，将单次处理从 25 分钟压缩到约 1 分钟，效率提升约 96%。
- 按每周 2–3 次的使用频率计算，**每年减少约 50 小时重复劳动**；主数据 SKU 100% 输出、缺失库存自动填 0、汇总行使用 SUM 公式，消除手工 VLOOKUP 的漏行与错行风险，保证不同人产出的报表口径一致。
- 以**临时目录隔离 + 失败即中止 + 脱敏错误日志**保证失败时不产出半成品；为核心链路补充 4 个自动化测试与 GitHub Actions 双 Python 版本回归，并提供零账号、零网络的演示模式。

## STAR 版（适合面试展开）

- **S（背景）**：运营每周 2–3 次需要向供应商和管理层提交分平台销售分析，数据分散在产品主数据、销售明细、海外库存三张报表中，全靠手工导出、VLOOKUP、透视和逐格上色。
- **T（任务）**：把这套流程工具化，做到换人也能产出同一份报表，同时避免因为一次误操作返工半小时。
- **A（行动）**：拆出六步流水线；用「主数据 SKU 为唯一事实源 + 库存缺失填 0」固定口径；用自定义数字格式实现 ▲▼ 标记以保留 SUM 可加总性；用临时目录和原子输出保证失败不留半成品；把供应商 / 区域 / 国家做成网页可维护选项；用虚构数据做演示模式，避免真实数据进入代码仓库。
- **R（结果）**：单次 25 分钟 → 约 1 分钟，年省约 50 小时；100% SKU 覆盖；0 手工 VLOOKUP / 透视 / 配色；新供应商接入只需在网页加一行配置。

## 30 秒面试口述

“我之前每周要帮运营出 2–3 次供应商销售分析，每次大概 25 分钟，流程是固定的：登录报表站导出三张表，VLOOKUP 匹配库存，拆 eBay 和 Amazon，按 SKU 和月份透视，再手工标环比同比。这个过程最容易出错的是漏 SKU 和公式拉错列。我就用 Python 把它做成六步流水线，前面加了一个本地网页选供应商，点一次运行，一分钟左右拿到成品。库存匹配不到的统一填 0，涨跌用自定义格式标记所以不影响 SUM，失败会直接中止不留半成品。按我们的使用频率算，一年大概省 50 个小时。”

## 可能被追问的点

1. **25 分钟和 50 小时怎么算的？**
   25 分钟是手工单次的中位耗时；每周 2–3 次取 2.5 次，一年约 130 次，单次节省 24 分钟，约 52 小时，保守写成 50 小时。
2. **为什么不用 pandas？**
   报表只有几千行，标准库解析 + OpenPyXL 足够；运行时只装一个依赖，克隆后启动快，也方便在受限环境跑。真实数据量上来后可以把解析层换成 pandas，接口不变。
3. **怎么保证数据准确？**
   主数据 SKU 是唯一事实源，明细里多出来的 SKU 会被忽略并记录；库存匹配不到填 0 而不是留空；生成后自动校验 Sheet 结构、行数、月份数、SUM 公式，再输出。
4. **为什么用自定义数字格式，不直接写“▲12”？**
   写成文本会破坏 SUM 和后续透视；只改显示格式和字体颜色，单元格底层仍是数字。
5. **为什么把账号从网页里拿掉？**
   公开仓库不能有明文密码；改成运行时从环境变量读取，代码里不落盘。
6. **这个项目最大的难点？**
   不是写 Excel，而是把“口径”固定下来：哪些 SKU 算、缺库存怎么填、同比环比怎么标、失败时怎么不留脏数据。这些规则定清楚之后，代码反而简单。

## 英文版（投外企可用）

- Built an internal **supplier sales analysis automation tool** (Python, OpenPyXL, stdlib web UI) that consolidates report export, SKU-level inventory lookup, eBay/Amazon split, 25-month pivot, and MoM/YoY highlighting into a one-click workflow, cutting turnaround from ~25 minutes to ~1 minute (~96% reduction).
- Saves ~50 hours of repetitive work per year at 2–3 runs per week; guarantees 100% SKU coverage with missing inventory defaulted to 0 and formula-based totals, eliminating manual VLOOKUP errors and inconsistent reporting.
- Designed for reliability with isolated temp directories, fail-fast behavior, redacted error logs, and 4 automated tests running on GitHub Actions across two Python versions; ships with a fully fictional demo mode that requires no credentials or network.
