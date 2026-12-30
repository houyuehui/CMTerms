# -*- coding: utf-8 -*-
"""
build_terms.py —— 把原始 CSV 转成网页可直接读取的数据文件 data/terms.js

规则：
1. 只读取 data/Result_Finial.csv，绝不修改它。
2. 字段内容原样保留，只做两类“去空白”处理，并在生成时统计：
   - 去掉每个字段首尾的空白（空格、制表、换行等）；
   - 字段内部的 Windows 换行（\r\n）统一成 \n（用于保留原有分行显示）。
3. 空值输出为空字符串 ""，由网页统一显示「本数据无记录」，此处不写任何中文文案。
4. 输出 data/terms.js：内容为 `window.TCM_DATA = { ...JSON... };`，
   用 <script> 引入即可，本地双击打开网页（file://）也能读到，不依赖服务器。

运行：python tools/build_terms.py
"""
import csv
import io
import json
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, "data", "Result_Finial.csv")
OUT = os.path.join(BASE, "data", "terms.js")

# 原始数据的列名（保持与 CSV 一致，方便逐字段核对）
COLUMNS = [
    "id", "SimplifiedName", "TraditionalName", "PinyinName",
    "EnglishName_1", "EnglishName_2", "EnglishName_3",
    "EnglishInterpretation", "CategoryCode", "CategoryName", "sort_id",
]

# 三条英文列对应的来源（由委托方 2026-12-30 确认：按列顺序一一对应）
SOURCES = ["WHO", "PMPH", "WFCMS"]


def clean(value: str) -> str:
    """去首尾空白；内部 CRLF 统一为 LF。其余内容一字不动。"""
    return value.strip().replace("\r\n", "\n").replace("\r", "\n")


def main() -> int:
    if not os.path.exists(SRC):
        print("找不到原始数据：", SRC)
        return 1

    # newline="" 让 csv 模块自己处理引号内的换行，避免行被切错
    with open(SRC, "r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader)
        rows = list(reader)

    if header != COLUMNS:
        print("表头与预期不一致：", header)
        return 1

    terms = []
    # 统计：每个字段“去掉了首尾空白”的条数、“去掉了内部换行符”的条数
    stat_trim = {c: 0 for c in COLUMNS}
    stat_newline = {c: 0 for c in COLUMNS}

    for lineno, row in enumerate(rows, start=2):
        if len(row) != len(COLUMNS):
            print("第 %d 行字段数不对：%d" % (lineno, len(row)))
            return 1
        rec = {}
        for name, raw in zip(COLUMNS, row):
            v = clean(raw)
            if v != raw:
                if raw.strip() != raw:
                    stat_trim[name] += 1
                elif "\r" in raw:
                    stat_newline[name] += 1
                else:
                    print("第 %d 行 %s 出现预期外的变化" % (lineno, name))
                    return 1
            rec[name] = v
        terms.append(rec)

    # 按 id 数值升序，保证每次生成结果稳定可复现
    terms.sort(key=lambda r: int(r["id"]))

    payload = {
        "meta": {
            "sourceUrl": "https://www.sciengine.com/CSD/doi/10.11922/csdata.2021.0009.zh",
            "englishSources": SOURCES,
            "count": len(terms),
            "note": "空字符串表示本数据无记录；英文三列依次为 WHO / PMPH / WFCMS",
        },
        "terms": terms,
    }

    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("// 本文件由 tools/build_terms.py 自动生成，请勿手动修改。\n")
        fh.write("// 重新生成：python tools/build_terms.py\n")
        fh.write("window.TCM_DATA = ")
        fh.write(body)
        fh.write(";\n")

    print("已生成：", OUT)
    print("记录数：", len(terms))
    print("文件大小：%.1f KB" % (os.path.getsize(OUT) / 1024))
    print("\n去首尾空白处理（涉及条数）：")
    for c in COLUMNS:
        if stat_trim[c] or stat_newline[c]:
            print("  %-22s 去首尾空白 %5d 条，内部换行符统一 %d 条" % (c, stat_trim[c], stat_newline[c]))
    print("\n空值统计（生成后仍为空字符串的条数）：")
    for c in COLUMNS:
        n = sum(1 for t in terms if t[c] == "")
        if n:
            print("  %-22s %5d 条" % (c, n))
    return 0


if __name__ == "__main__":
    sys.exit(main())
