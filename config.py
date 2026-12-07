# -*- coding: utf-8 -*-
"""全局配置：路径、运行模式、选项读写、文件名安全处理。

运行模式
--------
- 演示模式（默认）：使用 demo_data/ 下的虚构数据，不连接任何外部系统。
- 真实模式：设置环境变量 SALES_DEMO=0，并提供报表站地址与账号（见 README）。
"""

import json
import os
import re

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OPTIONS_PATH = os.path.join(BASE_DIR, "options.json")
DEMO_DIR = os.path.join(BASE_DIR, "demo_data")

# 成品输出目录，可用环境变量覆盖，默认仓库内的 output/（已在 .gitignore 中忽略）
OUTPUT_DIR = os.environ.get("SALES_OUTPUT_DIR") or os.path.join(BASE_DIR, "output")

DEFAULT_OPTIONS = {
    "suppliers": [
        {"code": "S1001", "name": "示例供应商A"},
        {"code": "S1002", "name": "示例供应商B"},
        {"code": "S1003", "name": "示例供应商C"},
    ],
    "regions": ["澳洲", "北美区", "欧洲", "英国区", "中国"],
    "countries": ["美国", "德国", "澳洲"],
}


def is_demo():
    """默认演示模式；显式设置 SALES_DEMO=0/false/no 才进入真实模式。"""
    return os.environ.get("SALES_DEMO", "1").strip().lower() not in ("0", "false", "no")


def load_options():
    if not os.path.exists(OPTIONS_PATH):
        save_options(DEFAULT_OPTIONS)
        return json.loads(json.dumps(DEFAULT_OPTIONS))
    try:
        with open(OPTIONS_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return json.loads(json.dumps(DEFAULT_OPTIONS))


def save_options(data):
    """校验并保存选项，返回清洗后的数据。非法输入抛 ValueError。"""
    suppliers = data.get("suppliers", [])
    regions = data.get("regions", [])
    countries = data.get("countries", [])
    if not isinstance(suppliers, list) or not isinstance(regions, list) or not isinstance(countries, list):
        raise ValueError("数据格式错误")

    clean_suppliers = []
    for item in suppliers:
        code = str(item.get("code", "")).strip()
        name = str(item.get("name", "")).strip()
        if code and name:
            clean_suppliers.append({"code": code, "name": name})
    if not clean_suppliers:
        raise ValueError("至少保留一个供应商")

    clean_regions = [str(x).strip() for x in regions if str(x).strip()]
    clean_countries = [str(x).strip() for x in countries if str(x).strip()]
    if not clean_regions or not clean_countries:
        raise ValueError("区域和国家不能为空")

    payload = {
        "suppliers": clean_suppliers,
        "regions": clean_regions,
        "countries": clean_countries,
    }
    with open(OPTIONS_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return payload


def safe_filename(name):
    """去掉 Windows 文件名非法字符，避免供应商名里的符号破坏输出路径。"""
    cleaned = re.sub(r'[\\/:*?"<>|]', "_", str(name)).strip()
    return cleaned or "供应商销售分析"
