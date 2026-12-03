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


def _cell_text(cell) -> str:
    return " ".join(line.strip() for line in cell.text.split("\n") if line.strip())


def load_docx(path):
    """按文档原始顺序读取段落和表格；签署页、价款表常在表格里，不能只读段落。"""
    doc = Document(path)
    texts = []
    for child in doc.element.body.iterchildren():
        if child.tag == qn("w:p"):
            text = Paragraph(child, doc).text.strip()
            if text:
                texts.append(text)
        elif child.tag == qn("w:tbl"):
            for row in Table(child, doc).rows:
                seen = set()
                for cell in row.cells:
                    cell_text = _cell_text(cell)
                    if cell_text and cell_text not in seen:  # 合并单元格会重复返回同一文本
                        seen.add(cell_text)
                        texts.append(cell_text)
    return texts


def split_clauses(paragraphs):
    """按“第X条”切块；签署行单独成块，不并入上一条款。"""
    blocks, cur = [], None
    pat = re.compile(r"^第\s*[一二三四五六七八九十百零〇0-9]+\s*条")
    for p in paragraphs:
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
            cur = None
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
    default = Path(__file__).parent / "samples" / "测试合同.docx"
    main(sys.argv[1] if len(sys.argv) > 1 else str(default))
