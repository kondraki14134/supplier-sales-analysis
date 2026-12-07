# -*- coding: utf-8 -*-
"""读取报表系统导出的「HTML 伪装 .xls」文件。

不少 WebForms 报表系统的导出功能，实际输出的是 HTML <table>，只是扩展名叫 .xls。
这里用标准库 html.parser 解析，避免为演示模式引入 pandas / lxml / BeautifulSoup。
"""

import csv
import os
from html import unescape
from html.parser import HTMLParser


class _TableParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.rows = []
        self._in_table = False
        self._row = None
        self._cell = None

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag == "table" and not self._in_table:
            self._in_table = True
        elif tag == "tr" and self._in_table:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append(unescape("".join(self._cell)).strip())
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if any(c for c in self._row):
                self.rows.append(self._row)
            self._row = None
        elif tag == "table" and self._in_table:
            self._in_table = False


def _decode(raw):
    for encoding in ("utf-8-sig", "gbk", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def read_html_table(path):
    """返回 (header, rows)，rows 为 list[list[str]]。"""
    with open(path, "rb") as f:
        text = _decode(f.read())
    parser = _TableParser()
    parser.feed(text)
    parser.close()
    rows = parser.rows
    if not rows:
        raise ValueError("导出文件中没有找到表格：%s" % os.path.basename(path))

    # 真实报表常在表头前放一行标题；取第一行「至少 3 个非空单元格」作为表头
    header_idx = None
    for i, row in enumerate(rows):
        if sum(1 for c in row if c) >= 3:
            header_idx = i
            break
    if header_idx is None:
        raise ValueError("无法识别表头：%s" % os.path.basename(path))

    header = [c.strip() for c in rows[header_idx]]
    data = []
    for row in rows[header_idx + 1:]:
        if not any(c.strip() for c in row):
            continue
        # 补齐/截断，避免报表末尾的合计行造成列数不一致
        row = (row + [""] * len(header))[:len(header)]
        data.append([c.strip() for c in row])
    return header, data


def read_csv_table(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        rows = [row for row in reader if any(c.strip() for c in row)]
    if not rows:
        raise ValueError("空文件：%s" % os.path.basename(path))
    header = [c.strip() for c in rows[0]]
    data = [(row + [""] * len(header))[:len(header)] for row in rows[1:]]
    return header, data


def read_table(path):
    """自动识别 CSV 或 HTML 表格。"""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".csv":
        return read_csv_table(path)
    return read_html_table(path)


def write_html_table(path, header, rows, title="Report Export"):
    """写出与真实报表同格式的 HTML 表格，供演示模式复用真实解析路径。"""
    def esc(value):
        return (str(value).replace("&", "&amp;").replace("<", "&lt;")
                .replace(">", "&gt;"))

    lines = [
        "<html><head><meta charset='utf-8'></head><body>",
        "<table border='1'>",
        "<tr><td colspan='%d'>%s</td></tr>" % (len(header), esc(title)),
        "<tr>" + "".join("<th>%s</th>" % esc(c) for c in header) + "</tr>",
    ]
    for row in rows:
        lines.append("<tr>" + "".join("<td>%s</td>" % esc(c) for c in row) + "</tr>")
    lines.append("</table></body></html>")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
