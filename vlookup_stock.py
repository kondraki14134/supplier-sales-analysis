# -*- coding: utf-8 -*-
"""第 3 步：按 SKU 把海外可用库存匹配进供应商产品主数据。

规则
----
- 主数据「供应商SKU」 ↔ 库存表「SKU」
- 取库存表「Num」作为可用库存
- 匹配不到的 SKU 填 0（不是留空，保证后续 SUM 与透视不断链）
"""

from html_table import read_table


def to_number(value, default=None):
    """把报表里的文本数字转成 int/float；空值或非数字返回 default。"""
    if value is None:
        return default
    text = str(value).strip().replace(",", "")
    if text in ("", "-", "--", "nan", "None"):
        return default
    try:
        number = float(text)
    except ValueError:
        return default
    return int(number) if number.is_integer() else number


def match(master_path, stock_path):
    """返回 {"header": [...], "rows": [[...]], "stats": {...}}。"""
    master_header, master_rows = read_table(master_path)
    stock_header, stock_rows = read_table(stock_path)

    master_key = _index(master_header, "供应商SKU")
    stock_key = _index(stock_header, "SKU")
    stock_num = _index(stock_header, "Num")

    lookup = {}
    for row in stock_rows:
        sku = row[stock_key].strip()
        if sku and sku not in lookup:
            lookup[sku] = to_number(row[stock_num], 0)

    header = list(master_header)
    if "可用库存" not in header:
        header.append("可用库存")
    stock_col = header.index("可用库存")

    out_rows = []
    matched = 0
    for row in master_rows:
        row = list(row) + [""] * (len(header) - len(row))
        sku = row[master_key].strip()
        value = lookup.get(sku)
        if value is None:
            value = 0
        else:
            matched += 1
        row[stock_col] = value
        out_rows.append(row)

    stats = {
        "master_rows": len(out_rows),
        "matched": matched,
        "unmatched": len(out_rows) - matched,
        "stock_skus": len(lookup),
    }
    return {"header": header, "rows": out_rows, "stats": stats}


def _index(header, name):
    try:
        return header.index(name)
    except ValueError:
        raise KeyError("报表缺少列：%s（实际列：%s）" % (name, "、".join(header)))
