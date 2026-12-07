# -*- coding: utf-8 -*-
"""端到端测试：全部基于虚构演示数据，不联网、不读写用户真实文件。"""

import json
import os
import shutil
import tempfile
import unittest

import build_sales_sheets
import config
import demo_data
import run_analysis
import vlookup_stock
from html_table import read_table
from openpyxl import load_workbook


class SalesPipelineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.demo_dir = demo_data.ensure_demo_data()
        cls.master_path = os.path.join(cls.demo_dir, "供应商产品主数据.xls")
        cls.stock_path = os.path.join(cls.demo_dir, "海外库存.xls")
        cls.tmp = tempfile.mkdtemp(prefix="sales_test_")
        cls._old_output = config.OUTPUT_DIR
        config.OUTPUT_DIR = cls.tmp

    @classmethod
    def tearDownClass(cls):
        config.OUTPUT_DIR = cls._old_output
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_html_table_parse(self):
        header, rows = read_table(self.master_path)
        self.assertIn("供应商SKU", header)
        self.assertEqual(len(rows), 60)
        self.assertTrue(all(len(row) == len(header) for row in rows))

    def test_inventory_match_fills_zero(self):
        result = vlookup_stock.match(self.master_path, self.stock_path)
        self.assertEqual(result["stats"]["master_rows"], 60)
        self.assertGreaterEqual(result["stats"]["unmatched"], 1)
        stock_col = result["header"].index("可用库存")
        zeros = [row for row in result["rows"] if row[stock_col] == 0]
        self.assertGreaterEqual(len(zeros), 1)

    def test_end_to_end(self):
        path, stats = run_analysis.run(run_analysis.demo_params())
        self.assertTrue(os.path.exists(path))
        self.assertEqual(stats["month_count"], 25)
        self.assertEqual(stats["sku_count"], 20)

        wb = load_workbook(path)
        try:
            self.assertEqual(wb.sheetnames, ["总览", "ebay销售数据", "amazon销售数据"])
            ws = wb["ebay销售数据"]
            self.assertEqual(ws.max_row, stats["sku_count"] + 2)
            self.assertEqual(ws.max_column, len(build_sales_sheets.STATIC) + 1 + 25)
            first_month = len(build_sales_sheets.STATIC) + 2
            total = ws.cell(ws.max_row, first_month).value
            self.assertTrue(str(total).upper().startswith("=SUM("))

            # 全 0 行必须是灰底
            gray = [r for r in range(2, ws.max_row)
                    if ws.cell(r, 1).fill.fgColor.rgb == "00D9D9D9"]
            self.assertGreaterEqual(len(gray), 1)

            # 至少存在一个环比/同比标记
            formats = {ws.cell(r, c).number_format
                       for r in range(2, ws.max_row)
                       for c in range(first_month, ws.max_column)}
            self.assertTrue(any("▲" in f or "▼" in f for f in formats))
        finally:
            wb.close()
            os.remove(path)

    def test_options_roundtrip(self):
        old_path = config.OPTIONS_PATH
        config.OPTIONS_PATH = os.path.join(self.tmp, "options.json")
        try:
            saved = config.save_options({
                "suppliers": [{"code": "S9", "name": "测试供应商"}],
                "regions": ["区域X"],
                "countries": ["国家Y"],
            })
            self.assertEqual(saved["suppliers"][0]["code"], "S9")
            loaded = config.load_options()
            self.assertEqual(loaded["countries"], ["国家Y"])
            with open(config.OPTIONS_PATH, encoding="utf-8") as f:
                self.assertEqual(json.load(f)["regions"], ["区域X"])
        finally:
            config.OPTIONS_PATH = old_path


if __name__ == "__main__":
    unittest.main(verbosity=2)
