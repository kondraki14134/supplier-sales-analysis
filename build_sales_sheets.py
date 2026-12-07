# -*- coding: utf-8 -*-
"""第 4 步：生成「总览 + eBay + Amazon」三张表，并写入涨跌标记。

口径
----
- 只保留主数据里存在的 SKU；明细里多出来的 SKU 不计入（避免脏数据污染汇总）
- 销量 = 销售明细 SaleQTY 按「SKU × 月份 × 平台」求和
- 主数据所有 SKU 都输出，没有销量的月份填 0
- 月份取明细中实际出现的月份，升序

标记
----
- 25 个月全为 0：整行灰底
- 环比：涨 → 红色 ▲，跌 → 绿色 ▼（用自定义数字格式，底层仍是数字，SUM 可加总）
- 同比：涨 → 浅绿底，跌 → 浅黄底
- 环比、同比可叠加
"""

from collections import defaultdict

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from html_table import read_table
from vlookup_stock import to_number

STATIC = ["供应商SKU", "品名", "英文品名", "供应商", "区域", "原厂号", "可用库存", "销售状态"]

FONT_UP = Font(name="宋体", size=10, color="C00000")
FONT_DOWN = Font(name="宋体", size=10, color="008000")
FILL_YOY_UP = PatternFill("solid", fgColor="C6EFCE")
FILL_YOY_DOWN = PatternFill("solid", fgColor="FFEB9C")
FILL_ALL_ZERO = PatternFill("solid", fgColor="D9D9D9")
FMT_UP = '"▲"0'
FMT_DOWN = '"▼"0'

# 真实报表列名可能是英文，做一层别名兼容
ALIASES = {
    "供应商SKU": ["供应商SKU", "SKU", "sku"],
    "品名": ["品名", "产品名称", "ProductName"],
    "英文品名": ["英文品名", "EnglishName"],
    "供应商": ["供应商", "供应商名称"],
    "区域": ["区域", "Note"],
    "原厂号": ["原厂号", "MPN"],
    "可用库存": ["可用库存", "AvailableStockInLibrary"],
    "销售状态": ["销售状态", "SalesFlag"],
    "eBay限价": ["eBay限价"],
    "Amazon限价": ["Amazon限价"],
}


def build(master, sales_path, output_path, start_date=None, end_date=None):
    """master 为 vlookup_stock.match() 的返回值；返回统计信息。"""
    master_header = master["header"]
    master_rows = master["rows"]
    source = {name: _column(master_header, aliases) for name, aliases in ALIASES.items()}

    sales_header, sales_rows = read_table(sales_path)
    sales_sku = _column(sales_header, ["SKU", "sku"])
    sales_qty = _column(sales_header, ["SaleQTY", "销量"])
    sales_date = _column(sales_header, ["SaleDate", "销售日期"])
    sales_platform = _column(sales_header, ["MarketPlace", "平台"])

    known = {str(row[source["供应商SKU"]]).strip() for row in master_rows}
    months = set()
    month_set = set(_month_window(end_date)) if end_date else None
    valid = 0
    pivot = defaultdict(lambda: defaultdict(int))
    ignored_skus = set()

    for row in sales_rows:
        sku = str(row[sales_sku]).strip()
        if not sku:
            continue
        if sku not in known:
            ignored_skus.add(sku)
            continue
        day = _normalize_date(row[sales_date])
        if not day:
            continue
        if start_date and day < start_date:
            continue
        if end_date and day > end_date:
            continue
        ym = day[:7]
        months.add(ym)
        qty = to_number(row[sales_qty], 0) or 0
        platform = str(row[sales_platform]).strip()
        if platform in ("eBay", "Amazon") and (month_set is None or ym in month_set):
            pivot[platform][(sku, ym)] += qty
            valid += 1

    # 固定 25 个月窗口（含当月），保证不同批次生成的列数和同比位置一致
    month_list = _month_window(end_date) if end_date else sorted(months)
    if not month_list or valid == 0:
        raise ValueError("销售明细在所选时间范围内没有有效数据")

    master_rows = sorted(master_rows, key=lambda r: str(r[source["供应商SKU"]]).strip())

    wb = Workbook()
    overview = wb.active
    overview.title = "总览"
    _write_overview(overview, master_header, master_rows)

    first_month_col = len(STATIC) + 2  # 8 个静态列 + 1 个限价列
    stats = {"sku_count": len(master_rows), "month_count": len(month_list), "platforms": {}}

    for sheet_name, platform, limit_name in (
        ("ebay销售数据", "eBay", "eBay限价"),
        ("amazon销售数据", "Amazon", "Amazon限价"),
    ):
        ws = wb.create_sheet(sheet_name)
        header = STATIC + [limit_name] + [_month_label(ym) for ym in month_list]
        ws.append(header)

        limit_col = source[limit_name]
        count = pivot[platform]
        for row in master_rows:
            sku = str(row[source["供应商SKU"]]).strip()
            values = [_clean(row[source[name]]) for name in STATIC]
            values.append(_number_or_text(row[limit_col]))
            for ym in month_list:
                values.append(count.get((sku, ym), 0))
            ws.append(values)

        total_row = len(master_rows) + 2
        total = ["总数"] + [None] * (len(header) - 1)
        for col in range(first_month_col, len(header) + 1):
            letter = get_column_letter(col)
            total[col - 1] = "=SUM(%s2:%s%d)" % (letter, letter, total_row - 1)
        ws.append(total)

        zero_rows = _apply_marks(ws, first_month_col, len(month_list), total_row)
        _style_platform_sheet(ws, first_month_col, len(month_list), total_row)

        stats["platforms"][platform] = {
            "rows": len(master_rows),
            "units": sum(count.values()),
            "zero_rows": zero_rows,
        }

    # 打开文件时强制重算，避免脚本写出的 SUM 公式没有缓存值
    wb.calculation.fullCalcOnLoad = True
    wb.save(output_path)
    stats["ignored_skus"] = sorted(ignored_skus)
    return stats


def _write_overview(ws, header, rows):
    ws.append(header)
    for row in rows:
        ws.append([_number_or_text(value) for value in row])
    for cell in ws[1]:
        cell.font = Font(name="宋体", size=10, bold=True)
        cell.alignment = Alignment(horizontal="center", wrap_text=True)
        cell.fill = PatternFill("solid", fgColor="F2F2F2")
    widths = [14, 16, 20, 20, 14, 10, 14, 11, 11, 11]
    for index, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(index)].width = width
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = "A1:%s%d" % (get_column_letter(len(header)), len(rows) + 1)


def _apply_marks(ws, month_col, month_count, total_row):
    """按环比/同比规则着色；返回全 0 行数量。"""
    max_col = ws.max_column
    zero_rows = 0
    for row_idx in range(2, total_row):
        values = [ws.cell(row_idx, month_col + i).value or 0 for i in range(month_count)]
        if all(v == 0 for v in values):
            for col in range(1, max_col + 1):
                ws.cell(row_idx, col).fill = FILL_ALL_ZERO
            zero_rows += 1
            continue
        for i in range(month_count):
            cell = ws.cell(row_idx, month_col + i)
            value = values[i]
            if i >= 1:
                prev = values[i - 1]
                if value > prev:
                    cell.number_format = FMT_UP
                    cell.font = FONT_UP
                elif value < prev:
                    cell.number_format = FMT_DOWN
                    cell.font = FONT_DOWN
            if i >= 12:
                last_year = values[i - 12]
                if value > last_year:
                    cell.fill = FILL_YOY_UP
                elif value < last_year:
                    cell.fill = FILL_YOY_DOWN
    return zero_rows


def _style_platform_sheet(ws, first_month_col, month_count, total_row):
    widths = [16, 16, 20, 20, 10, 14, 10, 10, 10] + [8] * month_count
    for index, width in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(index)].width = width
    for cell in ws[1]:
        cell.font = Font(name="宋体", size=10)
        cell.alignment = Alignment(
            wrap_text=True,
            horizontal="center" if cell.column >= first_month_col else "left",
        )
    for row in ws.iter_rows(min_row=2, max_row=total_row - 1):
        for cell in row:
            if cell.column >= first_month_col:
                cell.alignment = Alignment(horizontal="center")
            elif cell.column == 7:
                cell.number_format = "#,##0"
    for cell in ws[total_row]:
        cell.font = Font(name="宋体", size=11, bold=True)
    ws.freeze_panes = "B2"


def _column(header, aliases):
    for name in aliases:
        if name in header:
            return header.index(name)
    raise KeyError("缺少列：%s（实际列：%s）" % ("/".join(aliases), "、".join(header)))


def _month_label(ym):
    return "%d年%d月" % (int(ym[:4]), int(ym[5:7]))


def _month_window(end_date, count=25):
    """以 end_date 所在月为终点，向前取 count 个月，返回 YYYY-MM 升序列表。"""
    year, month = int(end_date[:4]), int(end_date[5:7])
    out = []
    for _ in range(count):
        out.append("%04d-%02d" % (year, month))
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return list(reversed(out))


def _normalize_date(value):
    """兼容 2026-01-05 / 2026/1/5 / 20260105。"""
    text = str(value).strip().replace("/", "-")
    if not text:
        return None
    parts = text.split(" ")[0].split("-")
    if len(parts) == 3 and all(p.isdigit() for p in parts):
        return "%04d-%02d-%02d" % (int(parts[0]), int(parts[1]), int(parts[2]))
    if len(text) == 8 and text.isdigit():
        return "%s-%s-%s" % (text[:4], text[4:6], text[6:])
    return None


def _clean(value):
    if value is None or isinstance(value, (int, float)):
        return value
    text = str(value).strip()
    return text


def _number_or_text(value):
    number = to_number(value)
    return value if number is None else number
