# -*- coding: utf-8 -*-
"""生成完全虚构的演示数据（三家供应商、60 个 SKU、25 个月销量）。

数据写进 demo_data/，格式与真实报表导出一致（HTML 表格 + .xls 扩展名），
因此演示模式会完整走一遍真实的解析、匹配、透视与标记逻辑。
"""

import os
import random
from datetime import date

import config
from html_table import write_html_table

SUPPLIERS = [
    {"code": "S1001", "name": "示例供应商A", "region": "北美区", "country": "美国"},
    {"code": "S1002", "name": "示例供应商B", "region": "欧洲", "country": "德国"},
    {"code": "S1003", "name": "示例供应商C", "region": "澳洲", "country": "澳洲"},
]

MASTER_HEADER = [
    "供应商代码", "供应商SKU", "品名", "英文品名", "供应商",
    "区域", "原厂号", "销售状态", "eBay限价", "Amazon限价",
]
SALES_HEADER = ["SKU", "SaleQTY", "SaleDate", "MarketPlace", "供应商", "国家"]
STOCK_HEADER = ["SKU", "仓库", "Num", "RegionName"]

FILES = {
    "master": "供应商产品主数据.xls",
    "sales": "销售明细.xls",
    "stock": "海外库存.xls",
}


def _months(end=None, count=25):
    end = end or date.today()
    y, m = end.year, end.month
    out = []
    for _ in range(count):
        out.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return list(reversed(out))


def ensure_demo_data(force=False):
    """数据不存在时自动生成；force=True 强制重建。返回 demo_data 目录。"""
    paths = [os.path.join(config.DEMO_DIR, name) for name in FILES.values()]
    if not force and all(os.path.exists(p) for p in paths):
        return config.DEMO_DIR

    os.makedirs(config.DEMO_DIR, exist_ok=True)
    rng = random.Random(20261203)
    months = _months()
    today = date.today()

    master_rows = []
    stock_rows = []
    sales_rows = []
    known_skus = set()

    for s_idx, supplier in enumerate(SUPPLIERS):
        skus = []
        for i in range(1, 21):
            sku = "SKU-%s-%03d" % (supplier["code"], i)
            skus.append(sku)
            known_skus.add(sku)
            status = "正常销售" if i % 7 else "停售"
            master_rows.append([
                supplier["code"], sku,
                "%s示例产品%02d" % (supplier["name"][-1], i),
                "Sample Product %02d" % i,
                supplier["name"], supplier["region"],
                "MPN-%s-%03d" % (supplier["code"], i),
                status,
                round(rng.uniform(9, 99), 2),
                round(rng.uniform(9, 99), 2),
            ])

        # 库存：故意漏掉 2 个 SKU，用来演示「匹配不到填 0」
        for sku in skus[:-2]:
            stock_rows.append([
                sku, "海外仓-%s" % supplier["country"],
                rng.randint(0, 600), supplier["country"],
            ])

        # 销量：每 10 个 SKU 留 1 个全 0 行，用来演示灰底规则
        for i, sku in enumerate(skus, start=1):
            if i % 10 == 3:
                continue
            base = 40 + s_idx * 15 + i * 6
            for m_idx, (year, month) in enumerate(months):
                season = 1.0 + 0.35 * ((m_idx % 12) in (10, 11, 0))
                qty = int(base * season * rng.uniform(0.55, 1.45))
                if rng.random() < 0.08:
                    qty = 0
                if qty == 0:
                    continue
                amazon = int(qty * rng.uniform(0.5, 0.7))
                ebay = qty - amazon
                day_num = min(15, today.day) if (year, month) == (today.year, today.month) else 15
                day = "%04d-%02d-%02d" % (year, month, day_num)
                if ebay:
                    sales_rows.append([sku, ebay, day, "eBay", supplier["name"], supplier["country"]])
                if amazon:
                    sales_rows.append([sku, amazon, day, "Amazon", supplier["name"], supplier["country"]])

    # 明细里混入 3 个主数据中不存在的 SKU，验证「只保留主数据 SKU」的口径
    last_day = "%04d-%02d-%02d" % (months[-1][0], months[-1][1], min(15, today.day))
    for i in range(3):
        sku = "SKU-UNKNOWN-%03d" % (i + 1)
        sales_rows.append([sku, 20 + i * 5, last_day, "Amazon", "示例供应商A", "美国"])
        sales_rows.append([sku, 10 + i * 3, last_day, "eBay", "示例供应商A", "美国"])

    write_html_table(os.path.join(config.DEMO_DIR, FILES["master"]),
                     MASTER_HEADER, master_rows, "供应商产品主数据（示例数据）")
    write_html_table(os.path.join(config.DEMO_DIR, FILES["sales"]),
                     SALES_HEADER, sales_rows, "销售明细（示例数据）")
    write_html_table(os.path.join(config.DEMO_DIR, FILES["stock"]),
                     STOCK_HEADER, stock_rows, "海外库存（示例数据）")
    return config.DEMO_DIR


if __name__ == "__main__":
    path = ensure_demo_data(force=True)
    print("示例数据已生成：", path)
    for name in FILES.values():
        p = os.path.join(path, name)
        print("  %-24s %8d 字节" % (name, os.path.getsize(p)))
