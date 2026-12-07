# 供应商销售分析自动化

> 把「登录报表站 → 下载三张表 → VLOOKUP 库存 → 拆平台 → 按 SKU×月份透视 → 手工标涨跌」这套每周重复 2–3 次的流程，压缩成网页上的两次点击。

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&logoColor=white)
![Excel](https://img.shields.io/badge/Excel-OpenPyXL-217346?logo=microsoft-excel&logoColor=white)
![Dependencies](https://img.shields.io/badge/运行时依赖-仅%20OpenPyXL-blue)
![Tests](https://img.shields.io/badge/tests-4%20passed-brightgreen)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

![界面截图](docs/screenshot.png)

## 这个项目解决什么问题

跨境电商运营每周要向供应商和管理层提交分平台销售分析。数据分散在三张内部报表里：供应商产品主数据、电商销售明细、海外库存。原来的做法是：

1. 登录报表站，按供应商 / 区域 / 国家分别导出三张表；
2. 在 Excel 里用 VLOOKUP 把库存匹配到主数据，匹配不到的手工补 0；
3. 按 eBay / Amazon 拆成两张表；
4. 按「SKU × 月份」做透视，补齐没有销量的月份；
5. 逐格判断环比、同比，手工上色、加 ▲▼；
6. 加汇总行、调格式、清理中间文件、重命名归档。

一次约 **25 分钟**，每周 **2–3 次**，而且高度依赖个人记忆：漏一个 SKU、错一行 VLOOKUP、同比公式拉错一列，都要返工。

这个工具把整条链路固化成六步流水线，运营只需要在网页上选供应商、区域、国家，点一次「开始运行」，约 **1 分钟**后拿到可直接汇报的成品 Excel。

**具体作用：**

- **对运营**：把 6 个手工步骤变成 1 次点击，单次 25 分钟 → 约 1 分钟，按每周 2–3 次计算，每年节省约 **50 小时**；
- **对管理**：统一口径——只统计主数据内的 SKU、缺失库存一律填 0、同比环比规则固定，换人做也不会出现两个版本；
- **对协作**：供应商、区域、国家都在网页里维护，新增一个供应商不用改代码；成品命名、Sheet 结构、标记颜色全部一致。

## 量化收益

| 指标 | 手工 | 使用工具 |
| --- | --- | --- |
| 单次耗时 | 约 25 分钟 | 约 1 分钟（主要耗时在报表下载） |
| 每月次数 | 约 10 次 | 约 10 次 |
| 每月耗时 | 约 4.2 小时 | 约 10 分钟 |
| 每年耗时 | 约 50 小时 | 约 2 小时 |
| 手工 VLOOKUP / 透视 / 配色 | 每步都手工 | 0 |
| 漏 SKU / 错行风险 | 靠人眼检查 | 主数据 SKU 100% 输出，缺失库存自动填 0 |
| 失败时的半成品 | 可能留下半张表 | 临时目录隔离，失败即中止，不产出半成品 |

> 演示数据在本地，端到端约 **0.3 秒**；真实模式主要耗时在报表站下载，加上选择参数和打开文件，整体约 1 分钟。

## 功能

- **一键六步流水线**：准备数据源 → 下载三张报表 → 匹配库存 → 生成三张表 → 校验成品 → 输出归档，网页实时显示进度。
- **三张 Sheet 一次生成**：`总览`、`ebay销售数据`、`amazon销售数据`；平台表按「SKU × 月份」透视，没有销量的月份补 0。
- **库存匹配**：主数据 `供应商SKU` ↔ 库存 `SKU`，取 `Num` 写入 `可用库存`；匹配不到填 0，并在结果里统计匹配 / 填 0 数量。
- **涨跌标记**：环比涨红字 ▲、跌绿字 ▼；同比涨浅绿底、跌浅黄底；25 个月全 0 的行整行灰底。标记用自定义数字格式实现，**单元格底层仍是数字，SUM 可以直接加总**。
- **汇总行**：每个平台表最后一行 `SUM` 公式，打开文件自动重算。
- **网页维护选项**：供应商代码 / 名称、区域、国家都能在「选项维护」里增删改，保存即生效。
- **演示模式**：仓库自带完全虚构的 3 家供应商、60 个 SKU、25 个月数据，克隆下来不配置任何账号就能跑通全流程。
- **失败可定位**：临时目录隔离，异常立即中止；错误日志自动打码账号密码，保留堆栈。

## 快速开始

要求 Python 3.9+，运行时只依赖 `openpyxl`。

```bash
git clone <your-repo-url>
cd supplier-sales-analysis

python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
python web_app.py
```

浏览器会自动打开 <http://127.0.0.1:8765/>。默认是**演示模式**，使用 `demo_data/` 里的虚构数据，不会连接任何外部系统。点击「开始运行」，成品输出到 `output/`。

也可以直接走命令行：

```bash
python run_analysis.py
```

想自动跑一遍演示（截图 / 自检用）：访问 <http://127.0.0.1:8765/?autorun=1>。

## 接入真实报表（可选）

公开仓库只保留通用适配层，**不包含任何真实地址、账号、报表 ID 或公司数据**。接入时设置环境变量即可：

| 变量 | 说明 | 默认值 |
| --- | --- | --- |
| `SALES_DEMO` | `0` 表示真实模式 | `1` |
| `REPORT_BASE_URL` | 报表站根地址 | `http://report.example.com:85` |
| `REPORT_USERNAME` / `REPORT_PASSWORD` | 登录账号（只从环境变量读，不落盘） | 空 |
| `REPORT_LOGIN_PATH` | 登录页路径 | `/LogOn.aspx` |
| `REPORT_EXPORT_PATH` | 导出接口路径 | `/report/export` |
| `REPORT_ID_MASTER` / `REPORT_ID_SALES` / `REPORT_ID_STOCK` | 三张报表的 ID | `1` / `2` / `3` |
| `SALES_OUTPUT_DIR` | 成品输出目录 | 仓库内 `output/` |

PowerShell 示例：

```powershell
$env:SALES_DEMO = "0"
$env:REPORT_BASE_URL = "https://report.your-company.example"
$env:REPORT_USERNAME = "your-account"
$env:REPORT_PASSWORD = "your-password"
python web_app.py
```

不同报表系统的登录表单、导出参数、字段名通常不同，适配集中在两处：

- `download_reports.py`：`HttpSource._login()` 与 `_export()` 中标了 ①② 的位置；
- `build_sales_sheets.py` 的 `ALIASES`：兼容 `供应商SKU/SKU`、`区域/Note`、`销售状态/SalesFlag` 等字段别名。

> 不要把账号密码写进代码或 `options.json`。本仓库的 `.gitignore` 已经忽略 `options.json`、`output/` 和日志。

## 输出说明

| Sheet | 内容 |
| --- | --- |
| `总览` | 供应商产品主数据 + 可用库存，保留原始字段，带筛选和冻结首行 |
| `ebay销售数据` | 静态字段 + eBay 限价 + 最近 25 个月销量 + 总数行 |
| `amazon销售数据` | 静态字段 + Amazon 限价 + 最近 25 个月销量 + 总数行 |

标记规则：

| 场景 | 表现 |
| --- | --- |
| 该行 25 个月销量全为 0 | 整行灰底 `#D9D9D9` |
| 环比上涨 | 红色 `▲`（字体 `#C00000`，数字格式 `"▲"0`） |
| 环比下跌 | 绿色 `▼`（字体 `#008000`，数字格式 `"▼"0`） |
| 同比上涨 | 浅绿底 `#C6EFCE` |
| 同比下跌 | 浅黄底 `#FFEB9C` |

环比、同比可以叠加；标记不会改变单元格的数值类型。

## 项目结构

```text
supplier-sales-analysis/
├── web_app.py              # 本地网页入口（标准库 http.server，无 Flask）
├── run_analysis.py         # 六步流水线编排 + 成品校验
├── download_reports.py     # 演示数据源 / 真实报表站适配
├── vlookup_stock.py        # SKU 匹配库存，未匹配填 0
├── build_sales_sheets.py   # 三张 Sheet、透视、涨跌标记
├── html_table.py           # 解析报表导出的「HTML 伪装 .xls」
├── config.py               # 路径、选项读写、运行模式
├── demo_data.py            # 生成完全虚构的演示数据
├── demo_data/              # 三张示例报表（可复现，无真实数据）
├── examples/               # 示例成品 Excel
├── tests/test_pipeline.py  # 4 个单元 / 端到端测试
├── docs/screenshot.png     # 界面截图
├── docs/resume-bullets.md  # 简历表述参考
├── .github/workflows/      # GitHub Actions：Python 3.9 / 3.12 跑测试
├── requirements.txt
└── options.json            # 运行后自动生成，已被 .gitignore 忽略
```

## 设计取舍

- **不用 pandas / Flask**：报表只有几千行，标准库 `csv` + `html.parser` + OpenPyXL 足够；运行时只装一个包，克隆后启动快，也方便在受限的公司电脑上跑。
- **公式而不是静态汇总**：`总数` 行写 `SUM` 公式，任何人改一格都能看到结果变化；配合 `fullCalcOnLoad`，打开文件自动重算。
- **自定义数字格式做标记**：直接把单元格改成 `▲12` 文本会破坏 `SUM`，所以只改显示格式和字体颜色，底层仍是数字。
- **临时目录 + 完整生成后再拷贝**：任何一步失败都不会污染成品目录，也不会留下半成品。
- **账号从网页移除**：早期版本把账号存在本地 JSON 里，公开仓库改成只读环境变量，避免密码进入版本历史。
- **演示数据与真实数据同格式**：`demo_data/` 里也是 HTML 表格 `.xls`，演示模式走的是和真实模式完全相同的解析、匹配、透视、标记代码，不是另一套假逻辑。

## 测试

```bash
python -m unittest discover -s tests -v
```

覆盖：HTML 表格解析、库存缺失填 0、端到端生成（Sheet 结构 / 25 个月 / SUM 公式 / 灰底行 / ▲▼ 标记）、选项读写。GitHub Actions 会在 Python 3.9 和 3.12 上各跑一遍。

## 脱敏说明

仓库内所有供应商、SKU、销量、库存、区域、国家均为虚构或泛化后的示例：

- 不含真实公司名、品牌名、报表系统地址、报表编号、接口名、内部文件路径；
- 不含任何个人姓名、账号、密码、代理地址；
- 账号密码只在运行时从环境变量读取，不写入仓库；
- 演示数据由 `demo_data.py` 确定性生成，可复现、可审查。

## 简历怎么写

完整版见 [docs/resume-bullets.md](docs/resume-bullets.md)，核心三条：

- 独立开发供应商销售分析自动化工具（Python + OpenPyXL + 本地 Web UI），把 3 张内部报表的下载、库存匹配、平台拆分、25 个月销量透视与涨跌标记整合为一次点击，单次处理由 25 分钟降至约 1 分钟，效率提升约 96%。
- 按每周 2–3 次的使用频率计算，每年节省约 50 小时重复劳动；主数据 SKU 100% 覆盖，缺失库存自动填 0，消除手工 VLOOKUP 的漏行与错行风险。
- 用临时目录隔离 + 失败即中止 + 脱敏错误日志保证不产出半成品；通过 4 个自动化测试和 GitHub Actions 双版本回归。

## License

[MIT](LICENSE)
