"""命令行验证工具：对单条条款跑一次真实模型审查。

用法（在 app 目录下）：
    python review_clause.py 测试合同.docx 第七条
    python review_clause.py 测试合同.docx 第六条 --type 验收
    python review_clause.py 测试合同.docx 第十条 --type 违约
    python review_clause.py 测试合同.docx 第七条 --party buyer

不传 --type 时按条款标题自动归类；不传 --party 时默认我方是乙方。
Key 只从环境变量读取（SILICONFLOW_API_KEY 优先，其次 ZHIPUAI_API_KEY），不写入任何文件或输出。
"""

import argparse
import json
import sys
from pathlib import Path

from parse import load_docx, split_clauses
from parse_pdf import load_pdf
from payment_review import CLAUSE_TYPES, classify_clause, review_clause


def load_blocks(path):
    suffix = Path(path).suffix.lower()
    if suffix == ".docx":
        return split_clauses(load_docx(path))
    if suffix == ".pdf":
        paragraphs, _ = load_pdf(path)
        return split_clauses(paragraphs)
    raise ValueError("只支持 DOCX 和文本型 PDF")


def main():
    parser = argparse.ArgumentParser(description="对单条条款跑一次真实模型审查")
    parser.add_argument("path", nargs="?", default="测试合同.docx")
    parser.add_argument("query", nargs="?", default="第七条", help="条款标题里的关键字")
    parser.add_argument(
        "--type",
        dest="clause_type",
        choices=list(CLAUSE_TYPES),
        help="强制指定条款类型；不传则按标题自动归类",
    )
    parser.add_argument(
        "--party",
        choices=["seller", "buyer"],
        default="seller",
        help="我方身份：seller=乙方（供方），buyer=甲方（采购方）；默认 seller",
    )
    options = parser.parse_args()

    blocks = load_blocks(options.path)
    matches = [block for block in blocks if options.query in block["title"]]

    if not matches:
        print(f"没有找到包含“{options.query}”的条款。可选标题：")
        for block in blocks:
            print("-", block["title"])
        sys.exit(1)

    block = matches[0]
    clause_type = options.clause_type or classify_clause(block)
    if not clause_type:
        print(f"无法自动归类“{block['title']}”，请用 --type 指定 付款/验收/违约。")
        sys.exit(1)

    print(f"条款：{block['title']}　类型：{clause_type}　我方：{options.party}")
    result = review_clause(block, blocks, clause_type, party=options.party)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
