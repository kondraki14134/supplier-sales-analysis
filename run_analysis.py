# -*- coding: utf-8 -*-
"""第 5-6 步：串起完整流水线，并在输出前做一次数据校验。

六步：
  1. 准备数据源（演示模式本地读取 / 真实模式登录报表站）
  2. 下载三张报表
  3. SKU 匹配库存（未匹配填 0）
  4. 生成总览 + eBay + Amazon 三张表
  5. 校验成品（sheet、行数、月份、公式、文件可读）
  6. 输出到成品目录，清理临时文件

失败时立即中止，不产生半成品；错误日志中密码等敏感参数会打码。
"""

import json
import os
import shutil
import sys
import tempfile
import time
import traceback
from datetime import datetime

import build_sales_sheets
import config
import download_reports
import vlookup_stock

TOTAL_STEPS = 6


def run(params, progress=None):
    """执行完整流程，返回 (成品路径, 统计信息)。"""
    required = ("USERNAME", "PASSWORD", "SUPPLIER_CODE", "SUPPLIER_NAME",
                "SUPPLIER_REGION", "STOCK_REGION")
    missing = [key for key in required if key not in params]
    if missing:
        raise ValueError("缺少参数：%s" % "、".join(missing))

    started = time.time()
    stamp = datetime.now().strftime("%Y%m%d")
    work_dir = tempfile.mkdtemp(prefix="supplier_sales_")
    final_path = ""

    def notify(step, message):
        if progress:
            progress(step, TOTAL_STEPS, message)

    try:
        notify(1, "准备数据源（%s 模式）..." % ("演示" if config.is_demo() else "真实"))
        source = download_reports.build_source()

        notify(2, "下载供应商产品主数据 / 销售明细 / 海外库存 ...")
        paths = source.fetch(params, work_dir, notify=lambda m: notify(2, m))
        for key in ("master", "sales", "stock"):
            if not os.path.exists(paths[key]):
                raise RuntimeError("缺少报表文件：%s" % key)

        notify(3, "按 SKU 匹配可用库存（未匹配填 0）...")
        master = vlookup_stock.match(paths["master"], paths["stock"])
        stats = {"source": source.name, "inventory": master["stats"]}

        notify(4, "生成总览 / eBay / Amazon 三张分析表 ...")
        intermediate = os.path.join(work_dir, "供应商销售分析_中间结果.xlsx")
        sheet_stats = build_sales_sheets.build(
            master, paths["sales"], intermediate,
            start_date=download_reports.START_DATE.isoformat(),
            end_date=download_reports.END_DATE.isoformat(),
        )
        stats.update(sheet_stats)

        notify(5, "校验成品结构与汇总公式 ...")
        stats["validation"] = _validate(intermediate, stats)

        notify(6, "输出成品并清理临时文件 ...")
        os.makedirs(config.OUTPUT_DIR, exist_ok=True)
        file_name = "供应商销售分析_%s_%s.xlsx" % (config.safe_filename(params["SUPPLIER_NAME"]), stamp)
        final_path = os.path.join(config.OUTPUT_DIR, file_name)
        shutil.copy2(intermediate, final_path)
        stats["output"] = final_path
        stats["elapsed_seconds"] = round(time.time() - started, 2)
        return final_path, stats

    except Exception:
        _write_error_log(params, work_dir)
        raise

    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def _validate(path, stats):
    from openpyxl import load_workbook

    if not os.path.exists(path) or os.path.getsize(path) == 0:
        raise RuntimeError("成品文件为空")
    wb = load_workbook(path, read_only=False)
    try:
        expected = ["总览", "ebay销售数据", "amazon销售数据"]
        if wb.sheetnames != expected:
            raise RuntimeError("Sheet 结构异常：%s" % wb.sheetnames)
        sku_count = stats["sku_count"]
        month_count = stats["month_count"]
        for name in expected[1:]:
            ws = wb[name]
            if ws.max_row != sku_count + 2:
                raise RuntimeError("%s 行数异常：%d" % (name, ws.max_row))
            if ws.max_column != len(build_sales_sheets.STATIC) + 1 + month_count:
                raise RuntimeError("%s 列数异常：%d" % (name, ws.max_column))
            first_month = len(build_sales_sheets.STATIC) + 2
            letter = ws.cell(1, first_month).column_letter
            total_cell = ws.cell(ws.max_row, first_month).value
            if not (isinstance(total_cell, str) and total_cell.upper().startswith("=SUM(")
                    and letter in total_cell):
                raise RuntimeError("%s SUM 公式异常：%r" % (name, total_cell))
        return {
            "sheets": wb.sheetnames,
            "sku_rows": sku_count,
            "months": month_count,
            "sum_formula": True,
        }
    finally:
        wb.close()


def _write_error_log(params, work_dir):
    """失败时写日志：参数打码，堆栈保留，方便定位；不写进成品目录以外的地方。"""
    try:
        os.makedirs(config.OUTPUT_DIR, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(config.OUTPUT_DIR, "运行错误日志_%s.txt" % timestamp)
        safe = {k: ("***" if k in ("PASSWORD", "REPORT_PASSWORD") else v)
                for k, v in params.items()}
        lines = [
            "运行时间：%s" % datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "运行模式：%s" % ("演示" if config.is_demo() else "真实"),
            "运行参数：%s" % json.dumps(safe, ensure_ascii=False),
            "临时目录：%s" % work_dir,
            "",
            "详细堆栈：",
            traceback.format_exc(),
        ]
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        print("错误日志：%s" % path, file=sys.stderr)
    except Exception:
        pass


def demo_params():
    options = config.load_options()
    supplier = options["suppliers"][0]
    return {
        "USERNAME": "",
        "PASSWORD": "",
        "SUPPLIER_CODE": supplier["code"],
        "SUPPLIER_NAME": supplier["name"],
        "SUPPLIER_REGION": options["regions"][1],
        "STOCK_REGION": options["countries"][0],
    }


def main():
    print("=" * 62)
    print("供应商销售分析 · 命令行模式")
    print("=" * 62)
    path, stats = run(demo_params(), progress=lambda s, t, m: print("[%d/%d] %s" % (s, t, m)))
    print("\n完成：%s" % path)
    print("SKU %d 个 / 月份 %d 个 / 耗时 %.2f 秒"
          % (stats["sku_count"], stats["month_count"], stats["elapsed_seconds"]))
    print("库存匹配：成功 %d，未匹配填 0 %d"
          % (stats["inventory"]["matched"], stats["inventory"]["unmatched"]))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("\n[错误] %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
        sys.exit(1)
