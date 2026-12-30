# -*- coding: utf-8 -*-
"""
verify_terms.py —— 逐条逐字段核对 data/terms.js 与原始 CSV 是否一致

核对思路（两把尺子）：
1. 严格核对：生成的每个字段，必须等于“原字段去掉首尾空白、内部换行统一为 \\n”的结果；
   不等于就算不一致，逐条列出。
2. 内容核对：把原字段和生成字段都按空白切碎（split），切出来的词必须逐字一致；
   以此证明转换只动了空白，没有增删改任何一个字。
另外检查：条数、id 顺序、空值是否一一对应、原始 CSV 文件本身有没有被改过（SHA-256）。

运行：python tools/verify_terms.py
"""
import csv
import hashlib
import io
import json
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, "data", "Result_Finial.csv")
OUT = os.path.join(BASE, "data", "terms.js")
# 阶段 1 记录的原始文件 SHA-256（原件在项目外，只做比对，不读它）
ORIGINAL_SHA256 = "b679882e25e7bff00e8649fbbf6e0a9614b77fdaa94bf422d06dced585a3d79a"

COLUMNS = [
    "id", "SimplifiedName", "TraditionalName", "PinyinName",
    "EnglishName_1", "EnglishName_2", "EnglishName_3",
    "EnglishInterpretation", "CategoryCode", "CategoryName", "sort_id",
]


def load_generated():
    txt = open(OUT, "r", encoding="utf-8").read()
    prefix = "window.TCM_DATA = "
    start = txt.index(prefix) + len(prefix)
    body = txt[start:].rstrip()
    if not body.endswith(";"):
        raise ValueError("terms.js 结尾格式不对")
    return json.loads(body[:-1])


def main() -> int:
    problems = []

    # 0. 原始 CSV 是否仍是原样（防手改）
    sha = hashlib.sha256(open(SRC, "rb").read()).hexdigest()
    print("data/Result_Finial.csv SHA-256 :", sha)
    print("与阶段 1 记录的原件哈希是否一致 :", "是" if sha == ORIGINAL_SHA256 else "否")
    if sha != ORIGINAL_SHA256:
        problems.append("原始 CSV 与阶段 1 记录不一致")

    # 1. 读原始 CSV
    with open(SRC, "r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader)
        rows = list(reader)
    if header != COLUMNS:
        problems.append("表头与预期不一致")

    # 2. 读生成文件
    data = load_generated()
    terms = data["terms"]
    print("\n原始 CSV 条数 :", len(rows))
    print("terms.js 条数 :", len(terms))
    if len(rows) != len(terms):
        problems.append("条数不一致")

    # 3. 逐条逐字段核对
    total_cells = matched = 0
    mismatch = []
    whitespace_only = 0
    for idx, (raw_row, gen) in enumerate(zip(rows, terms)):
        if len(raw_row) != len(COLUMNS):
            problems.append("第 %d 行字段数异常" % (idx + 2))
            continue
        for name, raw in zip(COLUMNS, raw_row):
            total_cells += 1
            expect = raw.strip().replace("\r\n", "\n").replace("\r", "\n")
            got = gen.get(name)
            if got == expect:
                matched += 1
            else:
                mismatch.append((idx + 2, name, raw[:60], str(got)[:60]))
            # 内容核对：非空白字符必须完全相同
            if "".join(raw.split()) == "".join(str(got).split()):
                if raw != got:
                    whitespace_only += 1
            else:
                problems.append("第 %d 行 %s 去空白后内容不一致" % (idx + 2, name))

    print("核对字段总数 :", total_cells, "（%d 行 × %d 列）" % (len(rows), len(COLUMNS)))
    print("严格一致 :", matched)
    print("不一致 :", len(mismatch))
    for m in mismatch[:20]:
        print("   不一致明细：", m)
    if mismatch:
        problems.append("存在字段不一致")

    # 4. 只动了空白、没动内容的格子数
    print("其中“仅去掉了空白/换行、文字完全相同”的格子 :", whitespace_only)

    # 5. id 顺序与唯一性
    ids = [t["id"] for t in terms]
    expect_ids = [str(i) for i in range(1, len(rows) + 1)]
    print("\nid 为 1..%d 且升序且不重复 :" % len(rows), "是" if ids == expect_ids else "否")
    if ids != expect_ids:
        problems.append("id 顺序异常")

    # 6. 空值一一对应
    empty_ok = True
    for col in COLUMNS:
        a = sum(1 for r in rows if r[COLUMNS.index(col)].strip() == "")
        b = sum(1 for t in terms if t[col] == "")
        if a != b:
            empty_ok = False
            problems.append("%s 空值数量不一致：原 %d 生成 %d" % (col, a, b))
    print("空值数量逐列对应 :", "是" if empty_ok else "否")

    # 7. 可重复生成：重新算一遍 JSON 序列化是否稳定（同内容不同次运行）
    body2 = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    body1 = open(OUT, "r", encoding="utf-8").read().split("window.TCM_DATA = ", 1)[1].rstrip()[:-1]
    print("重复序列化结果一致（可复现）:", "是" if body1 == body2 else "否")

    print("\n== 结论 ==")
    if problems:
        print("有 %d 个问题：" % len(problems))
        for p in problems:
            print("  -", p)
        return 1
    print("全部核对通过：%d 条记录、%d 个字段，全部对上。" % (len(terms), total_cells))
    return 0


if __name__ == "__main__":
    sys.exit(main())
