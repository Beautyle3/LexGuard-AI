import re
import sys
from pathlib import Path

import pymupdf

from parse import split_clauses


CLAUSE_PATTERN = re.compile(r"^第\s*[一二三四五六七八九十百零〇0-9]+\s*条")


def load_pdf(path, max_pages: int = 50):
    """读取文本型 PDF，返回段落列表和真实页数；扫描件、超页数明确报错。"""
    lines = []
    with pymupdf.open(path) as doc:
        if doc.needs_pass:
            raise ValueError("PDF 已加密，请先解除密码保护后再上传")
        page_count = doc.page_count
        if page_count > max_pages:
            raise ValueError(
                f"PDF 共 {page_count} 页，超过单次审查上限 {max_pages} 页；"
                "MVP 只审查较短合同，请拆分后再上传"
            )
        for page in doc:
            text = page.get_text("text", sort=True)
            lines.extend(line.strip() for line in text.splitlines() if line.strip())

    total_chars = sum(len(line) for line in lines)
    if total_chars < 20:
        raise ValueError(
            "PDF 中没有读到足够文字，可能是扫描件或图片型 PDF。"
            "本 MVP 不做 OCR，请改用 DOCX 或文本型 PDF"
        )
    # 整份 PDF 平均每页不足 15 字，通常是扫描件只夹带了少量页眉/页码，不能当作可审合同。
    if page_count and total_chars / page_count < 15:
        raise ValueError(
            "PDF 平均每页可提取文字过少，可能是扫描件或图片型 PDF。"
            "本 MVP 不做 OCR，请改用 DOCX 或文本型 PDF"
        )

    # PDF 按行提取文字。把第一条之前的抬头合并，避免前言被逐行覆盖。
    first_clause = next(
        (index for index, line in enumerate(lines) if CLAUSE_PATTERN.match(line)),
        None,
    )
    if first_clause is None:
        # 没有条款编号时保留逐行结构，交给 split_clauses 的编号小标题回退切块；
        # 并成一段会把整份合同挤成一个块。
        return lines, page_count

    paragraphs = []
    if first_clause > 0:
        paragraphs.append("\n".join(lines[:first_clause]))
    paragraphs.extend(lines[first_clause:])
    return paragraphs, page_count


def main(path):
    try:
        paragraphs, page_count = load_pdf(path)
    except (ValueError, RuntimeError) as exc:
        print(f"无法解析：{exc}")
        return

    blocks = split_clauses(paragraphs)
    total_chars = sum(len(p) for p in paragraphs)

    print(f"文件：{path}")
    print(f"真实页数：{page_count}　总字数：{total_chars}")
    print(f"条款块：{len(blocks)}")
    print("=" * 60)

    for index, block in enumerate(blocks, 1):
        print(f"\n[{index}] {block['title']}　（{len(block['text'])} 字）")
        text = block["text"][:300]
        print(text + ("…" if len(block["text"]) > 300 else ""))

    keywords = ("付款", "验收", "违约")
    hits = [block["title"] for block in blocks if any(word in block["text"] for word in keywords)]
    print("\n" + "=" * 60)
    print(f"命中「付款/验收/违约」关键词的块：{len(hits)} 个")
    for title in hits:
        print("  -", title)


if __name__ == "__main__":
    default = Path(__file__).parent / "测试合同.pdf"
    main(sys.argv[1] if len(sys.argv) > 1 else str(default))
#（注：内容由AI生成）
