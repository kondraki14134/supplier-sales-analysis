# -*- coding: utf-8 -*-
"""第 1-2 步：获取三张报表（供应商产品主数据 / 销售明细 / 海外库存）。

演示模式
--------
从 demo_data/ 读取虚构的 HTML 表格，按参数过滤后写入本次运行的临时目录。
不联网、不需要账号，完整复用后续的真实解析与计算逻辑。

真实模式
--------
SALES_DEMO=0 时启用。通过环境变量提供报表站信息：

    REPORT_BASE_URL     报表站根地址，默认 http://report.example.com:85
    REPORT_USERNAME     登录账号
    REPORT_PASSWORD     登录密码
    REPORT_LOGIN_PATH   登录页路径，默认 /LogOn.aspx
    REPORT_EXPORT_PATH  导出接口路径，默认 /report/export
    REPORT_ID_MASTER / REPORT_ID_SALES / REPORT_ID_STOCK  三张报表的 ID

不同报表系统的登录表单与导出参数不同，接入时只需改 HttpSource 中标注的两处。
"""

import os
from datetime import date, datetime

import config
from html_table import read_table, write_html_table

BASE_URL = os.environ.get("REPORT_BASE_URL", "http://report.example.com:85")
LOGIN_PATH = os.environ.get("REPORT_LOGIN_PATH", "/LogOn.aspx")
EXPORT_PATH = os.environ.get("REPORT_EXPORT_PATH", "/report/export")
REPORT_IDS = {
    "master": os.environ.get("REPORT_ID_MASTER", "1"),
    "sales": os.environ.get("REPORT_ID_SALES", "2"),
    "stock": os.environ.get("REPORT_ID_STOCK", "3"),
}

END_DATE = date.today()
START_DATE = END_DATE.replace(year=END_DATE.year - 2)

FILE_NAMES = {
    "master": "供应商产品主数据.xls",
    "sales": "销售明细.xls",
    "stock": "海外库存.xls",
}


class DemoSource:
    """从本地虚构数据读取，用于公开演示与自动化测试。"""

    name = "demo"

    def __init__(self):
        import demo_data
        demo_data.ensure_demo_data()

    def fetch(self, params, work_dir, notify=None):
        master_path = os.path.join(config.DEMO_DIR, "供应商产品主数据.xls")
        sales_path = os.path.join(config.DEMO_DIR, "销售明细.xls")
        stock_path = os.path.join(config.DEMO_DIR, "海外库存.xls")

        master_header, master_rows = read_table(master_path)
        sales_header, sales_rows = read_table(sales_path)
        stock_header, stock_rows = read_table(stock_path)

        master_rows = [r for r in master_rows
                       if r[_idx(master_header, "供应商代码")] == params["SUPPLIER_CODE"]
                       and r[_idx(master_header, "区域")] == params["SUPPLIER_REGION"]]
        sales_rows = [r for r in sales_rows
                      if r[_idx(sales_header, "供应商")] == params["SUPPLIER_NAME"]
                      and START_DATE.isoformat() <= r[_idx(sales_header, "SaleDate")] <= END_DATE.isoformat()]
        stock_rows = [r for r in stock_rows
                      if r[_idx(stock_header, "RegionName")] == params["STOCK_REGION"]]

        _require_rows(master_rows, "供应商产品主数据（请检查供应商代码与区域是否匹配）")
        _require_rows(stock_rows, "海外库存（请检查国家是否匹配）")

        out = {}
        for key, header, rows, title in (
            ("master", master_header, master_rows, "供应商产品主数据（演示数据）"),
            ("sales", sales_header, sales_rows, "销售明细（演示数据）"),
            ("stock", stock_header, stock_rows, "海外库存（演示数据）"),
        ):
            path = os.path.join(work_dir, FILE_NAMES[key])
            write_html_table(path, header, rows, title)
            out[key] = path
            if notify:
                notify("%s：%d 行" % (FILE_NAMES[key], len(rows)))
        return out


class HttpSource:
    """真实报表站适配器（参考实现）。接入时按你的系统调整登录与导出参数。"""

    name = "http"

    def __init__(self, username, password):
        self.username = username
        self.password = password
        self.session = None

    def _login(self):
        try:
            import requests
        except ImportError as exc:
            raise RuntimeError("真实模式需要 requests：pip install requests beautifulsoup4") from exc

        session = requests.Session()
        session.headers.update({"User-Agent": "Mozilla/5.0 (compatible; sales-report-bot/1.0)"})
        login_url = BASE_URL + LOGIN_PATH

        # ① 若你的报表系统不是 ASP.NET WebForms，改这里
        page = session.get(login_url, timeout=30)
        page.raise_for_status()
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(page.text, "html.parser")
        fields = {i.get("name"): i.get("value", "")
                  for i in soup.select("input[type=hidden][name]")}
        fields["Login1$UserName"] = self.username
        fields["Login1$Password"] = self.password
        fields["Login1$LoginButton"] = "登录"
        fields.pop("Login1$Logout", None)

        resp = session.post(login_url, data=fields, timeout=60, allow_redirects=True)
        resp.raise_for_status()
        if "MainPage" not in resp.url and "main" not in resp.url.lower():
            raise RuntimeError("登录失败，请检查账号密码或登录页地址")
        self.session = session

    def _export(self, report_key, where_sql, filename, work_dir):
        from urllib.parse import quote
        url = "%s%s?id=%s&w=%s" % (
            BASE_URL, EXPORT_PATH, REPORT_IDS[report_key],
            quote(where_sql, safe=""),
        )
        # ② 若导出接口的参数名不同，改这里
        resp = self.session.get(url, timeout=300)
        resp.raise_for_status()
        if b"<table" not in resp.content[:4096].lower():
            raise RuntimeError("导出内容不是表格：%r" % resp.content[:80])
        path = os.path.join(work_dir, filename)
        with open(path, "wb") as f:
            f.write(resp.content)
        return path

    def fetch(self, params, work_dir, notify=None):
        if not self.username or not self.password:
            raise RuntimeError("真实模式需要在环境变量中设置 REPORT_USERNAME / REPORT_PASSWORD")
        self._login()

        where_master = (" and 供应商代码 = '%s' and 区域 = '%s'"
                        % (_esc(params["SUPPLIER_CODE"]), _esc(params["SUPPLIER_REGION"])))
        where_sales = (" and SaleDate >= '%s' and SaleDate <= '%s' and 供应商 = '%s'"
                       % (START_DATE, END_DATE, _esc(params["SUPPLIER_NAME"])))
        where_stock = " and RegionName = '%s'" % _esc(params["STOCK_REGION"])

        out = {}
        specs = (
            ("master", where_master, "供应商产品主数据.xls"),
            ("sales", where_sales, "销售明细.xls"),
            ("stock", where_stock, "海外库存.xls"),
        )
        for key, where, filename in specs:
            if notify:
                notify("正在下载 %s ..." % filename)
            out[key] = self._export(key, where, filename, work_dir)
        return out


def build_source():
    if config.is_demo():
        return DemoSource()
    return HttpSource(
        os.environ.get("REPORT_USERNAME", ""),
        os.environ.get("REPORT_PASSWORD", ""),
    )


def _idx(header, name):
    try:
        return header.index(name)
    except ValueError:
        raise KeyError("报表缺少列：%s（实际列：%s）" % (name, "、".join(header)))


def _require_rows(rows, label):
    if not rows:
        raise ValueError("%s 查询结果为空，请确认筛选条件" % label)


def _esc(value):
    return str(value).replace("'", "''")
