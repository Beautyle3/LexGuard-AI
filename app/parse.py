import re, sys
from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from pathlib import Path

STOP_PAT = re.compile(r"^(甲方|乙方)?\s*(（.*?）)?\s*(盖章|签字)")
# 签署页常见在一张表格里：「甲方：公司名」+ 下一行「（盖章）」。
# 把整格文字用空格连成一行后，用这个正则识别，避免和普通条款里的“甲方应…签字”混淆。
PARTY_SIGN_PAT = re.compile(
    r"^(甲方|乙方)\s*(?:"
    r"[（(]\s*(?:盖章|签章|公章|签字)\s*[）)]"
    r"|[：:][^。\n]{0,60}[（(]\s*(?:盖章|签章|公章|签字)\s*[）)]"
    r")"
)
# 签署页前导句，例如「（以下为签署页，无正文）」「（本页无正文）」。
# 这类文字本身不是条款内容，不能并入末条条款正文，应作为签署页起点。
SIGN_PAGE_PREAMBLE_PAT = re.compile(
    r"^[（(]?\s*(?:以下|此页|本页|本页以下|下页).{0,12}"
    r"(?:签署页|签字页|盖章页|无正文|空白)"
)
# 目录行常见“第一条 付款方式……1”。不跳过会在正文前多出一条只有标题的假条款。
TOC_LINE_PAT = re.compile(r"(?:\.{3,}|…{2,}|\t)\s*\d{1,3}\s*$")
# 没有“第X条”的合同常用“一、”“（一）”“1.”编号。只在全文没有“第X条”时启用。
NUMBERED_HEADING_PAT = re.compile(
    r"^(?:[（(][一二三四五六七八九十百0-9]+[）)]"
    r"|[0-9]{1,2}(?:\.[0-9]+)*[、.．](?![0-9])"
    r"|[0-9]{1,2}[)）]"
    r"|[一二三四五六七八九十百]+、)"
)
OBLIGATION_START_PAT = re.compile(
    r"^(?:(?:甲方|乙方|双方|供方|需方|买方|卖方)"
    r"(?:应|须|应当|必须|负责|按照|根据|有权|不得|可以|可|将|于)"
    r"|应|须|应当|必须|负责|按照|根据|如|若)"
)


def _is_numbered_heading(paragraph: str) -> bool:
    """保守识别编号小标题，避免把“1. 甲方应……”这类义务列表当成条款标题。"""
    match = NUMBERED_HEADING_PAT.match(paragraph)
    if not match:
        return False
    if len(paragraph) > 40 or "。" in paragraph or "；" in paragraph:
        return False
    if paragraph.count("，") > 1:
        return False
    head = paragraph[match.end():].lstrip(" ：:、.．")
    return bool(head) and not OBLIGATION_START_PAT.match(head)


def _cell_text(cell) -> str:
    return " ".join(line.strip() for line in cell.text.split("\n") if line.strip())


def _append_element_texts(element, doc, texts: list[str]) -> None:
    """递归读取正文里的段落、表格、内容控件和文本框，保持文档顺序。"""
    for child in element.iterchildren():
        if child.tag == qn("w:p"):
            text = Paragraph(child, doc).text.strip()
            if text:
                texts.append(text)
            # 文本框内容挂在段落下面，Paragraph.text 读不到，需要单独递归。
            for box in child.iter(qn("w:txbxContent")):
                _append_element_texts(box, doc, texts)
        elif child.tag == qn("w:tbl"):
            for row in Table(child, doc).rows:
                seen = set()
                for cell in row.cells:
                    cell_text = _cell_text(cell)
                    if cell_text and cell_text not in seen:  # 合并单元格会重复返回同一文本
                        seen.add(cell_text)
                        texts.append(cell_text)
        elif child.tag == qn("w:sdt"):
            content = child.find(qn("w:sdtContent"))
            if content is not None:
                _append_element_texts(content, doc, texts)


def _container_texts(container) -> list[str]:
    texts: list[str] = []
    for paragraph in container.paragraphs:
        text = paragraph.text.strip()
        if text:
            texts.append(text)
    for table in container.tables:
        for row in table.rows:
            seen = set()
            for cell in row.cells:
                cell_text = _cell_text(cell)
                if cell_text and cell_text not in seen:
                    seen.add(cell_text)
                    texts.append(cell_text)
    return texts


def load_docx(path):
    """按文档原始顺序读取段落和表格；签署页、价款表常在表格里，不能只读段落。

    页眉/页脚、内容控件和文本框也可能承载甲乙方名称或条款，一并读取；
    页眉放在正文前、页脚放在正文后，避免把页脚签名拼进最后一条条款。
    """
    doc = Document(path)
    texts: list[str] = []

    for section in doc.sections:
        texts.extend(_container_texts(section.header))
        texts.extend(_container_texts(section.first_page_header))
        texts.extend(_container_texts(section.even_page_header))

    _append_element_texts(doc.element.body, doc, texts)

    for section in doc.sections:
        texts.extend(_container_texts(section.footer))
        texts.extend(_container_texts(section.first_page_footer))
        texts.extend(_container_texts(section.even_page_footer))

    # 同一页眉/页脚会在多个 section 重复出现，按连续重复文本去重。
    deduped: list[str] = []
    for text in texts:
        if not deduped or deduped[-1] != text:
            deduped.append(text)
    return deduped


def split_clauses(paragraphs):
    """按“第X条”切块；签署行单独成块，不并入上一条款。

    全文没有“第X条”时，退回按“一、”“（一）”“1.”等编号小标题切块，
    否则整份合同会挤成一个（前言）块，付款/验收/违约无法分开审查。
    """
    blocks, cur = [], None
    pat = re.compile(r"^第\s*[一二三四五六七八九十百零〇0-9]+\s*条")
    numbered_fallback = not any(pat.match(p) for p in paragraphs)
    for p in paragraphs:
        if TOC_LINE_PAT.search(p):
            # 目录行不是条款正文，跳过，避免生成只有标题的假条款。
            continue
        if SIGN_PAGE_PREAMBLE_PAT.match(p):
            # 前导句开启签署页块，避免「以下为签署页」被并进末条条款正文。
            if cur is not None and cur["title"] != "签署页":
                blocks.append(cur)
                cur = None
            if cur is None:
                cur = {"title": "签署页", "text": p}
            else:
                cur["text"] += "\n" + p
            continue
        if PARTY_SIGN_PAT.match(p):
            if cur is not None and cur["title"] != "签署页":
                blocks.append(cur)
            if cur is None or cur["title"] != "签署页":
                cur = {"title": "签署页", "text": p}
            else:
                cur["text"] += "\n" + p
            continue
        if STOP_PAT.match(p):
            # 签署行是条款结束标记，不是条款内容；先把当前条款收尾，再丢弃签署行，
            # 否则「违约责任…签字盖章」会把整条违约责任吞掉。
            if cur is not None:
                blocks.append(cur)
            cur = None
            continue
        if numbered_fallback and _is_numbered_heading(p):
            if cur:
                blocks.append(cur)
            cur = {"title": p[:30], "text": p}
            continue
        if pat.match(p):
            if cur:
                blocks.append(cur)
            cur = {"title": p[:30], "text": p}
        elif cur:
            cur["text"] += "\n" + p
        else:
            cur = {"title": "（前言）", "text": p}
    if cur:
        blocks.append(cur)
    return blocks


def main(path):
    paras = load_docx(path)
    total_chars = sum(len(p) for p in paras)
    est_pages = round(total_chars / 1200, 1)  # docx 拿不到真实页数，按 1200 字/页估算
    blocks = split_clauses(paras)

    print(f"文件：{Path(path).name}")
    print(f"段落数：{len(paras)}　总字数：{total_chars}　估算页数：{est_pages}")
    print(f"条款块：{len(blocks)}")
    print("=" * 60)

    for i, b in enumerate(blocks, 1):
        print(f"\n[{i}] {b['title']}　（{len(b['text'])} 字）")
        text = b["text"][:300]
        print(text + ("…" if len(b["text"]) > 300 else ""))

    print("\n" + "=" * 60)
    kw = ["付款", "验收", "违约"]
    hit = [b["title"] for b in blocks if any(k in b["text"] for k in kw)]
    print(f"命中「付款/验收/违约」关键词的块：{len(hit)} 个")
    for t in hit:
        print("  -", t)


if __name__ == "__main__":
    default = Path(__file__).parent / "测试合同.docx"
    main(sys.argv[1] if len(sys.argv) > 1 else str(default))
