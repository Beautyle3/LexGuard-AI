"""LexGuard AI 页面层。

页面只负责展示与交互：解析、机械核对、付款/验收/违约三类条款审查全部调用现有模块，
不在前端重复实现任何审查规则。
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import streamlit as st

from checks import check_amount, check_party_names, check_tax
from parse import load_docx, split_clauses
from parse_pdf import load_pdf
from payment_review import (
    CLAUSE_ACCEPTANCE,
    CLAUSE_BREACH,
    CLAUSE_PAYMENT,
    PARTY_BUYER,
    PARTY_OPTIONS,
    PARTY_SELLER,
    classify_clause_types,
    party_label,
    resolve_provider,
    review_clause,
)

SCAN_PDF_MESSAGE = "扫描件暂不识别，请上传文本型 PDF 或 DOCX"
REVIEW_LIMITS = {
    CLAUSE_PAYMENT: 3,
    CLAUSE_ACCEPTANCE: 2,
    CLAUSE_BREACH: 2,
}
TYPE_ORDER = (CLAUSE_PAYMENT, CLAUSE_ACCEPTANCE, CLAUSE_BREACH)
TYPE_LABELS = {
    CLAUSE_PAYMENT: "付款条款",
    CLAUSE_ACCEPTANCE: "交付验收条款",
    CLAUSE_BREACH: "违约责任条款",
}
MAX_HIGH_RISK_SHOWN = 5
MAX_TALK_POINTS_SHOWN = 3
MAX_UPLOAD_BYTES = 15 * 1024 * 1024
MAX_TEXT_CHARS = 200_000
MAX_REVIEW_WORKERS = 5

LEVEL_ORDER = {"高风险": 0, "可谈点": 1, "需人工确认": 2, "无风险": 3}
LEVEL_STYLE = {
    "高风险": ("#B42318", "#FEF3F2", "#FDA29B"),
    "可谈点": ("#B54708", "#FFFAEB", "#FEDF89"),
    "需人工确认": ("#175CD3", "#EFF8FF", "#B2DDFF"),
    "无风险": ("#475467", "#F2F4F7", "#D0D5DD"),
}
CHECK_STYLE = {
    "一致": ("#475467", "#F2F4F7", "#D0D5DD"),
    "已明确": ("#475467", "#F2F4F7", "#D0D5DD"),
    "不一致": ("#B42318", "#FEF3F2", "#FDA29B"),
    "已推断": ("#B54708", "#FFFAEB", "#FEDF89"),
    "需人工确认": ("#B54708", "#FFFAEB", "#FEDF89"),
    "未确认": ("#B54708", "#FFFAEB", "#FEDF89"),
}

STYLE = """
<style>
.block-container, .stMainBlockContainer, [data-testid="stMainBlockContainer"] {
    max-width: 1080px !important; margin-left: auto !important; margin-right: auto !important;
    padding-left: 1.5rem !important; padding-right: 1.5rem !important;
    padding-top: 2rem !important; padding-bottom: 3rem !important;}
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] {visibility: hidden;}
header[data-testid="stHeader"] {visibility: hidden;}
.lg-title {font-size: 30px; font-weight: 700; color: #101828; letter-spacing: -0.02em; margin: 0;}
.lg-subtitle {font-size: 14px; color: #475467; margin-top: 6px;}
.lg-scope {background: #F9FAFB; border: 1px solid #E4E7EC; border-radius: 8px;
    padding: 13px 16px; margin: 20px 0 10px; color: #344054; font-size: 13px;
    line-height: 1.9; white-space: pre-line;}
.lg-privacy {color: #667085; font-size: 12.5px; line-height: 1.75; margin: 0 0 18px;}
.lg-section {font-size: 20px; font-weight: 650; color: #101828; margin: 30px 0 4px;}
.lg-note-under {color: #667085; font-size: 13px; line-height: 1.7; margin-bottom: 12px;}
.lg-summary {background: #FFFFFF; border: 1px solid #E4E7EC; border-radius: 8px;
    padding: 18px 20px; margin: 2px 0 14px;}
.lg-summary-label {font-size: 12px; letter-spacing: .04em; color: #667085; text-transform: uppercase;}
.lg-summary-scope {font-size: 15px; font-weight: 600; color: #101828; margin: 4px 0 10px;}
.lg-summary-counts {font-size: 14px; color: #344054; line-height: 1.8;}
.lg-summary-counts b {font-weight: 600;}
.lg-summary-concl {margin-top: 10px; padding-top: 10px; border-top: 1px solid #F2F4F7;
    font-size: 14px; color: #344054; line-height: 1.7;}
.lg-fileinfo {display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px;
    background: #F9FAFB; border: 1px solid #E4E7EC; border-radius: 8px; padding: 14px 16px;}
.lg-fileinfo div span {display: block; font-size: 12px; color: #667085; margin-bottom: 3px;}
.lg-fileinfo div b {font-size: 14px; color: #101828; font-weight: 600; word-break: break-all;}
.lg-badge {display: inline-block; padding: 2px 9px; border-radius: 999px; font-size: 12px;
    font-weight: 600; border: 1px solid; white-space: nowrap; line-height: 1.6;}
.lg-quote {background: #F2F4F7; border-left: 3px solid #98A2B3; border-radius: 4px;
    padding: 12px 14px; color: #344054; font-size: 13.5px; line-height: 1.8;
    white-space: pre-wrap; word-break: break-word; margin: 4px 0 6px;}
.lg-warn {background: #FEF3F2; border: 1px solid #FDA29B; border-radius: 6px;
    padding: 10px 12px; color: #7A271A; font-size: 13px; line-height: 1.75; margin: 8px 0;}
.lg-warn-title {font-weight: 600; margin-bottom: 4px;}
.lg-warn ul, .lg-note ul {margin: 0; padding-left: 18px;}
.lg-note {background: #F2F4F7; border: 1px solid #E4E7EC; border-radius: 6px;
    padding: 10px 12px; color: #475467; font-size: 13px; line-height: 1.75; margin: 8px 0;}
.lg-note-title {font-weight: 600; margin-bottom: 4px; color: #344054;}
.lg-confirm {background: #EFF8FF; border: 1px solid #B2DDFF; border-radius: 6px;
    padding: 10px 12px; color: #175CD3; font-size: 13.5px; line-height: 1.75; margin: 8px 0 10px;}
.lg-confirm-title {font-weight: 600; margin-bottom: 3px;}
.lg-check-name {font-size: 15px; font-weight: 600; color: #101828; margin-bottom: 6px;}
.lg-check-loc {font-size: 12.5px; color: #667085; margin: 8px 0 4px;}
.lg-check-detail {font-size: 13px; color: #344054; line-height: 1.7; word-break: break-word;}
.lg-empty {background: #FFFAEB; border: 1px solid #FEDF89; border-radius: 8px;
    padding: 16px 18px; color: #B54708; font-size: 14px; line-height: 1.8;}
.lg-muted {font-size: 12.5px; color: #667085; line-height: 1.7;}
.lg-steps {border: 1px solid #E4E7EC; border-radius: 8px; padding: 14px 16px;
    background: #FFFFFF; margin: 10px 0 4px;}
.lg-steps-title {font-size: 13px; color: #667085; margin-bottom: 8px;}
.lg-step {display: flex; align-items: center; gap: 8px; font-size: 13.5px;
    color: #475467; line-height: 2;}
.lg-step-mark {display: inline-flex; width: 16px; justify-content: center; color: #98A2B3;}
.lg-step-done {color: #344054;}
.lg-step-done .lg-step-mark {color: #667085;}
.lg-step-active {color: #175CD3; font-weight: 600;}
.lg-step-active .lg-step-mark {color: #175CD3;}
.lg-step-failed {color: #B42318;}
.lg-step-failed .lg-step-mark {color: #B42318;}
.lg-card-head {font-size: 15px; font-weight: 600; color: #101828; margin-bottom: 2px;}

[class*="st-key-rcard-high-"] {border-left: 4px solid #B42318; padding-left: 12px;}
div[data-testid="stExpander"] {border: 1px solid #E4E7EC; border-radius: 8px; background: #FFFFFF;}
div[data-testid="stExpander"] summary {font-size: 14px;}
div[data-testid="stExpander"] summary p {font-weight: 600; color: #101828;}
[class*="st-key-check-"] {border: 1px solid #E4E7EC; border-radius: 8px;
    padding: 14px 16px; background: #FFFFFF;}

div[data-testid="stExpanderDetails"] {max-width: 800px;}

div.stButton > button {border-radius: 6px; font-size: 14px;}
div.stButton > button[kind="primary"],
div.stButton > button[data-testid="stBaseButton-primary"] {background: #1D4ED8; border-color: #1D4ED8; color: #FFFFFF;}
div.stButton > button[kind="primary"]:hover,
div.stButton > button[data-testid="stBaseButton-primary"]:hover {background: #175CD3; border-color: #175CD3;}
div.stButton > button[kind="secondary"],
div.stButton > button[data-testid="stBaseButton-secondary"] {background: #FFFFFF; border-color: #D0D5DD; color: #344054;}

@media (max-width: 720px) {
  .block-container {padding-left: 1rem; padding-right: 1rem;}
  .lg-fileinfo {grid-template-columns: repeat(2, minmax(0, 1fr));}
  .lg-title {font-size: 24px;}
}
</style>
"""


class ScanPDFError(Exception):
    """扫描件 PDF：不做 OCR，明确拦截。"""


def esc(text: object) -> str:
    return html.escape(str(text or ""))


def badge(level: str) -> str:
    color, background, border = LEVEL_STYLE.get(level, LEVEL_STYLE["需人工确认"])
    return (
        f'<span class="lg-badge" style="color:{color};background:{background};'
        f'border-color:{border}">{esc(level)}</span>'
    )


STEP_NAMES = ["解析合同", "金额/主体/税率机械核对", "AI 审查付款、验收、违约条款"]
STEP_MARKS = {"done": "✓", "active": "●", "pending": "○", "failed": "!"}


def render_steps(slot, states: list[str], title: str = "正在检查合同") -> None:
    """中性灰蓝的三步状态，不使用绿色完成态。"""
    rows = "".join(
        f'<div class="lg-step lg-step-{state}">'
        f'<span class="lg-step-mark">{STEP_MARKS.get(state, "○")}</span>'
        f"<span>{name}</span></div>"
        for name, state in zip(STEP_NAMES, states)
    )
    slot.markdown(
        f'<div class="lg-steps"><div class="lg-steps-title">{esc(title)}</div>{rows}</div>',
        unsafe_allow_html=True,
    )


def read_uploaded_file(uploaded_file) -> tuple[list[str], str, int, bool]:
    """把上传文件落到临时文件后解析，完成后立即删除。返回段落、页数文案、字数、是否超长 PDF。"""
    suffix = Path(uploaded_file.name).suffix.lower()
    if suffix not in (".docx", ".pdf"):
        raise ValueError("只支持 DOCX 和文本型 PDF")
    if uploaded_file.size and uploaded_file.size > MAX_UPLOAD_BYTES:
        raise ValueError(
            f"文件超过 {MAX_UPLOAD_BYTES // (1024 * 1024)} MB 上限；"
            "请压缩图片或拆分合同后再上传"
        )

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_file.write(uploaded_file.getbuffer())
            temp_path = temp_file.name

        if suffix == ".docx":
            paragraphs = load_docx(temp_path)
            total_chars = sum(len(paragraph) for paragraph in paragraphs)
            if total_chars == 0:
                raise ValueError("DOCX 中没有读到文字，可能是空文档或内容全在不可读取的图片里")
            if total_chars > MAX_TEXT_CHARS:
                raise ValueError(
                    f"合同文字约 {total_chars} 字，超过单次审查上限 {MAX_TEXT_CHARS} 字；"
                    "请拆分后再上传"
                )
            page_text = f"约 {round(total_chars / 1200, 1)} 页（按字数估算）"
            return paragraphs, page_text, total_chars, False

        try:
            paragraphs, page_count = load_pdf(temp_path)
        except ValueError as exc:
            message = str(exc)
            if "扫描件" in message or "OCR" in message or "没有读到足够文字" in message or "可提取文字过少" in message:
                raise ScanPDFError(message) from exc
            raise

        total_chars = sum(len(paragraph) for paragraph in paragraphs)
        if total_chars > MAX_TEXT_CHARS:
            raise ValueError(
                f"合同文字约 {total_chars} 字，超过单次审查上限 {MAX_TEXT_CHARS} 字；"
                "请拆分后再上传"
            )
        return paragraphs, f"{page_count} 页", total_chars, page_count > 20
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)


def _upload_fingerprint(uploaded_file, party: str) -> str:
    """缓存键必须包含文件内容哈希；只看文件名和大小，换文件同名同大小时会误用旧结果。"""
    try:
        digest = hashlib.sha256(uploaded_file.getbuffer()).hexdigest()[:16]
    except Exception:
        digest = "unreadable"
    return f"{uploaded_file.name}:{uploaded_file.size}:{digest}:{party}"


def failed_review(block: dict, exc: Exception, clause_type: str = CLAUSE_PAYMENT) -> dict:
    """单条审查异常兜底：页面不崩，该条转人工确认，不允许放行。"""
    label = TYPE_LABELS.get(clause_type, "条款")
    return {
        "location": block.get("title", "") or label,
        "original_text": block.get("text", ""),
        "clause_type": clause_type,
        "risk_level": "需人工确认",
        "risk_title": f"{label}审查异常",
        "reason": "审查过程出现异常，该条款已转人工确认；如反复出现，请联系管理员检查服务配置。",
        "rule_note": "未获得程序规则结果，不能据此放行。",
        "suggestion": f"请人工复核{label}。",
        "replacement_text": "",
        "fallback_plan": "",
        "text_warnings": [],
        "program_notes": [],
        "prepay_days": None,
        "tail_days": None,
        "acceptance_status": "未判断",
        "context_titles": [],
        "ai_error": str(exc),
    }


def run_clause_reviews(
    blocks: list[dict],
    party: str = PARTY_SELLER,
) -> tuple[list[dict], list[dict], dict[str, int]]:
    """按三类条款分别审查，返回审查结果、已送审条款、每类超限数量。

    不同条款之间互不依赖，并行送模型；单条超时/报错只影响自己。
    否则 5 条 × 3 次重试 × 90 秒会让一份合同最坏跑 20 分钟以上。
    """
    reviews: list[dict] = []
    reviewed_blocks: list[dict] = []
    extra: dict[str, int] = {}
    tasks: list[tuple[str, dict]] = []

    for clause_type in TYPE_ORDER:
        typed_blocks = [
            block for block in blocks if clause_type in classify_clause_types(block)
        ]
        # 验收、违约同类条款由 review_clause 合并后一次送审；
        # 付款仍按条审查，因为每条付款条款的账期事实可能不同。
        review_blocks = (
            typed_blocks[:1]
            if clause_type in (CLAUSE_ACCEPTANCE, CLAUSE_BREACH)
            else typed_blocks[:REVIEW_LIMITS[clause_type]]
        )
        for block in review_blocks:
            tasks.append((clause_type, block))
        if clause_type in (CLAUSE_ACCEPTANCE, CLAUSE_BREACH):
            reviewed_blocks.extend(typed_blocks)
            extra[clause_type] = 0
        else:
            reviewed_blocks.extend(review_blocks)
            extra[clause_type] = max(
                0, len(typed_blocks) - REVIEW_LIMITS[clause_type]
            )

    def run_task(task: tuple[str, dict]) -> tuple[str, dict, dict]:
        clause_type, block = task
        try:
            return clause_type, block, review_clause(block, blocks, clause_type, party=party)
        except Exception as exc:  # 单条失败不影响其他条款与机械核对
            return clause_type, block, failed_review(block, exc, clause_type)

    if tasks:
        with ThreadPoolExecutor(max_workers=min(MAX_REVIEW_WORKERS, len(tasks))) as pool:
            results = list(pool.map(run_task, tasks))
        # 按三类固定顺序汇总，保证页面展示顺序稳定。
        reviews = [
            result
            for clause_type in TYPE_ORDER
            for task_type, _block, result in results
            if task_type == clause_type
        ]

    return dedupe_reviews(reviews), reviewed_blocks, extra


def collect_unreviewed(blocks: list[dict], reviewed_blocks: list[dict]) -> list[dict]:
    """收集本轮没有实质审查的相关条款，标题去重，已送审的不再列一次。"""
    reviewed_ids = {id(block) for block in reviewed_blocks}
    unreviewed = []
    seen_titles = set()
    for block in blocks:
        if id(block) in reviewed_ids:
            continue
        title = str(block.get("title", "") or "").strip()
        text = str(block.get("text", "") or "")
        if not title or title == "（前言）":
            continue
        if not any(word in title or word in text for word in ("付款", "验收", "违约")):
            continue
        if title in seen_titles:
            continue
        seen_titles.add(title)
        unreviewed.append({"title": title, "text": text})
    return unreviewed


def strip_repeated_title(block: dict) -> str:
    """折叠标题已经显示条款名，正文里重复的首行去掉。"""
    text = str(block.get("text", "") or "").strip()
    title = str(block.get("title", "") or "").strip()
    lines = text.splitlines()
    if lines and lines[0].strip() == title:
        return "\n".join(lines[1:]).strip() or text
    return text


def normalize_level(value: object) -> str:
    level = str(value or "").strip()
    return level if level in LEVEL_STYLE else "需人工确认"


def sort_reviews(reviews: list[dict]) -> list[dict]:
    return sorted(reviews, key=lambda review: LEVEL_ORDER.get(normalize_level(review.get("risk_level")), 9))


def select_hidden_talk(reviews: list[dict], max_talk_shown: int = MAX_TALK_POINTS_SHOWN) -> list[dict]:
    """可谈点超过展示上限的部分，统一折叠，不再逐张展开。"""
    talk_reviews = [
        review
        for review in reviews
        if normalize_level(review.get("risk_level")) == "可谈点"
    ]
    return talk_reviews[max_talk_shown:]


def dedupe_reviews(reviews: list[dict]) -> list[dict]:
    """同一类型 + 同一等级 + 同一风险标题的卡片只保留一张。

    不能跨类型合并：付款和违约可能碰巧用了同一标题，但审查依据不同。
    同一位置也不能直接丢弃：若原文不同，说明同一位置有两条独立风险，必须保留。
    """
    kept: list[dict] = []
    seen: dict[str, dict] = {}
    for review in reviews:
        level = normalize_level(review.get("risk_level"))
        title = re.sub(r"\s+", "", str(review.get("risk_title", "") or ""))
        if level == "无风险" or review.get("ai_error") or not title:
            kept.append(review)
            continue

        clause_type = str(review.get("clause_type") or CLAUSE_PAYMENT)
        key = f"{clause_type}|{level}|{title}"
        first = seen.get(key)
        if first is None:
            seen[key] = review
            kept.append(review)
            continue

        location = str(review.get("location", "") or "").strip()
        if not location:
            continue
        if location == str(first.get("location", "")).strip():
            first_text = re.sub(r"\s+", "", str(first.get("original_text", "") or ""))
            current_text = re.sub(r"\s+", "", str(review.get("original_text", "") or ""))
            if first_text == current_text:
                continue
            # 同一位置、同一标题但原文不同：这是另一条独立风险，不能静默丢掉。
            kept.append(review)
            continue
        locations = first.setdefault("duplicate_locations", [])
        if location not in locations:
            locations.append(location)
    return kept


def confirm_points(review: dict) -> list[str]:
    """把“需要人工确认”具体到确认什么；只有付款条款才列付款事实。"""
    points = []
    clause_type = review.get("clause_type") or CLAUSE_PAYMENT
    if review.get("ai_error"):
        points.append("AI 审查失败，条款风险未完成判断")
    if clause_type == CLAUSE_PAYMENT:
        if review.get("prepay_applicable", True) and review.get("prepay_days") is None:
            points.append("付款期限未约定（预付款缺少具体天数或日期）")
        acceptance = review.get("acceptance_status")
        if acceptance == "模糊":
            points.append("验收起算点模糊（只有“及时”等说法）")
        elif acceptance == "缺失":
            points.append("验收起算点缺失")
        if review.get("tail_days") is None:
            points.append("尾款付款期限未约定")
    if not points:
        points.append(str(review.get("risk_title", "") or "该条款存在未确认事项"))
    return points


def render_scope() -> None:
    st.markdown('<div class="lg-title">LexGuard AI</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="lg-subtitle">企业合同智能初筛系统 · 开发验证版</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="lg-scope">本次只审查付款、交付验收、违约责任三类条款。\n'
        f"付款最多自动审查 {REVIEW_LIMITS[CLAUSE_PAYMENT]} 条；"
        "验收、违约责任同类条款合并后审查，超出部分需人工复核\n"
        "未审查：附件、免责条款、保密、争议解决等其他条款\n"
        "AI 辅助判断，不构成法律意见</div>",
        unsafe_allow_html=True,
    )
    provider, _provider_error = resolve_provider()
    model_text = provider.label if provider else "未配置模型 Key（语义审查将转人工确认）"
    st.markdown(
        f'<div class="lg-privacy">当前模型服务：{esc(model_text)}。'
        "解析在本机完成后删除临时文件。点击“开始检查”后，"
        "上述三类条款及必要参考条款会发送给第三方模型服务；请勿上传涉密合同。</div>",
        unsafe_allow_html=True,
    )


def _review_loss_text(review: dict) -> str:
    """根据程序已提取的事实生成“不改会怎样”，不编造原文没有的内容。"""
    if (review.get("clause_type") or CLAUSE_PAYMENT) != CLAUSE_PAYMENT:
        return ""
    parts: list[str] = []
    tail_days = review.get("tail_days")
    if isinstance(tail_days, int) and tail_days > 60:
        tail_display = review.get("tail_display") or f"{tail_days}日"
        parts.append(f"尾款账期过长（当前{tail_display}），货款可能被长期占压")
    prepay_days = review.get("prepay_days")
    if review.get("prepay_applicable", True) and prepay_days is None:
        parts.append("预付款未约定支付期限，付款时间不受控")
    acceptance = review.get("acceptance_status")
    if acceptance == "模糊":
        parts.append("验收期限模糊，尾款起算点可能被无限拖延")
    elif acceptance == "缺失":
        parts.append("未约定验收期限，尾款起算点不可控")
    return "；".join(parts)


# 程序规则上调模型等级时才用的顺序（无风险<可谈点<高风险）；与模块顶部用于排序的 LEVEL_ORDER 分开，避免互相覆盖。
UPGRADE_ORDER = {"无风险": 0, "可谈点": 1, "高风险": 2}


def compute_unexpanded_hint(
    counts: dict[str, int],
    max_high_shown: int,
    max_talk_shown: int = MAX_TALK_POINTS_SHOWN,
) -> str:
    """BUG-11：摘要各档用规则产出的总数；某档已展开卡片数少于该档总数时，返回提示 HTML，否则空串。

    各档独立判断，n = 该档总数 − 该档已展开卡片数，n≥1 才显示。
    高风险受单类上限限制；可谈点超过展示上限时折叠到「其余可谈点」。
    """
    rendered = dict(counts)
    if rendered.get("高风险", 0) > max_high_shown:
        rendered["高风险"] = max_high_shown
    if rendered.get("可谈点", 0) > max_talk_shown:
        rendered["可谈点"] = max_talk_shown
    hint_lines = []
    for lvl in ("高风险", "可谈点", "需人工确认"):
        n = counts.get(lvl, 0) - rendered.get(lvl, 0)
        if n >= 1:
            if lvl == "可谈点":
                hint_lines.append(
                    f"另有 {n} 条可谈点已折叠在页面下方「其余可谈点」中，仍可展开查看。"
                )
            else:
                hint_lines.append(
                    f"另有 {n} 条{lvl}因超出单类上限未展开，"
                    "请展开页面下方「其余高风险」逐条人工复核。"
                )
    if not hint_lines:
        return ""
    return '<div class="lg-summary-hint">' + "<br>".join(hint_lines) + "</div>"


def build_reason_text(reason: str, rule_level: str, model_level: str, rule_note: str) -> str:
    """BUG-12：程序规则把模型初判等级上调时，在理由末尾追加上调说明；下调或“需人工确认”不追加。"""
    text = str(reason or "")
    rule_rank = UPGRADE_ORDER.get(rule_level)
    model_rank = UPGRADE_ORDER.get(model_level)
    if rule_rank is not None and model_rank is not None and rule_rank > model_rank:
        note = str(rule_note or "").strip() or "规则复核不通过"
        text = text.rstrip("。") + f"。程序复核后上调为{rule_level}，原因：{note}。"
    return text


def truncate_title(title: str, max_len: int = 30) -> str:
    """BUG-13：在渲染边界截断过长的模型生成标题，避免展开器标题栏被撑爆；只改显示，不改模型产出内容。"""
    text = str(title or "").strip()
    if len(text) <= max_len:
        return text
    return text[:max_len].rstrip() + "…"


def render_summary(result: dict) -> None:
    reviews = result.get("clause_reviews", [])
    counts = {"高风险": 0, "可谈点": 0, "需人工确认": 0, "无风险": 0}
    for review in reviews:
        level = normalize_level(review.get("risk_level"))
        counts[level] += 1

    if not reviews:
        conclusion = "未识别到付款、交付验收或违约责任条款，本次未能给出审查结论，需人工确认合同是否包含相关约定。"
    elif counts["高风险"] > 0:
        high_locations: list[str] = []
        first_high: dict | None = None
        for review in reviews:
            if normalize_level(review.get("risk_level")) == "高风险":
                if first_high is None:
                    first_high = review
                location = str(review.get("location", "") or "").strip()
                if location and location not in high_locations:
                    high_locations.append(location)
        suffix = f"（{'、'.join(high_locations)}）" if high_locations else ""
        conclusion = f"存在必须先修改的高风险条款{suffix}"
        loss_text = _review_loss_text(first_high) if first_high else ""
        if loss_text:
            conclusion += f"，不改会：{loss_text}"
        conclusion += "；未审查部分仍需人工复核。"
    elif counts["可谈点"] + counts["需人工确认"] > 0:
        conclusion = "存在需要谈判或人工确认的条款；未审查部分仍需人工复核。"
    else:
        conclusion = "本次未在付款、交付验收、违约责任三类条款中发现严重问题；其他条款未审查，风险未知，签署前仍需人工确认。"

    counts_html = (
        f'<div class="lg-summary-counts">发现：高风险 {counts["高风险"]} 条｜'
        f'可谈点 {counts["可谈点"]} 条｜需人工确认 {counts["需人工确认"]} 条</div>'
        if reviews
        else ""
    )

    # 修改 4：摘要各档数字继续用规则产出的总数；某档实际展开卡片数少于该档总数时，
    # 在摘要下方追加提示，引导去「本次未审查的相关条款」人工复核；各档独立判断。
    hidden_hint = compute_unexpanded_hint(counts, MAX_HIGH_RISK_SHOWN) if reviews else ""

    st.markdown(
        '<div class="lg-summary">'
        '<div class="lg-summary-label">结果摘要</div>'
        '<div class="lg-summary-scope">本次审查范围：付款、交付验收、违约责任</div>'
        f'<div class="lg-summary-scope">审查立场：{esc(party_label(result.get("party")))}</div>'
        f"{counts_html}"
        f"{hidden_hint}"
        f'<div class="lg-summary-concl">本次结果：{esc(conclusion)}</div>'
        "</div>",
        unsafe_allow_html=True,
    )

    filename = str(result.get("filename", "") or "")
    page_label = "页数（PDF 真实页数）" if filename.lower().endswith(".pdf") else "估算页数（DOCX 按字数折算）"

    st.markdown(
        '<div class="lg-fileinfo">'
        f'<div><span>文件名</span><b>{esc(result.get("filename", ""))}</b></div>'
        f'<div><span>{page_label}</span><b>{esc(result.get("page_text", ""))}</b></div>'
        f'<div><span>总字数</span><b>{result.get("total_chars", 0)}</b></div>'
        f'<div><span>条款块数</span><b>{result.get("blocks_count", 0)}</b></div>'
        "</div>",
        unsafe_allow_html=True,
    )


def _error_category(message: object) -> str:
    """把技术错误归成用户能看懂的一类，不在异常区暴露原始接口细节。"""
    text = str(message or "")
    lower = text.lower()
    if "未设置" in text and "api_key" in lower:
        return "AI 服务未配置"
    if "timed out" in lower or "超时" in text:
        return "模型响应超时"
    if "http" in lower:
        return "模型接口返回错误"
    if "连接失败" in text:
        return "模型接口连接失败"
    return "单条审查异常"


def render_exception_status(result: dict) -> None:
    """独立异常状态区：模型超时、服务未配置或部分条款失败时，明确说明没完成什么。"""
    reviews = result.get("clause_reviews", [])
    failed = [
        review
        for review in reviews
        if str(review.get("ai_error", "") or "").strip()
    ]
    if not failed:
        return

    total = len(reviews)
    failed_count = len(failed)
    st.markdown(
        '<div class="lg-section">本次未能完成的审查</div>',
        unsafe_allow_html=True,
    )

    if failed_count == total:
        st.error(f"AI 语义审查未完成：{failed_count}/{total} 条条款没有拿到模型结果。")
        st.markdown(
            '<div class="lg-note-under">三项机械核对已完成；付款、交付验收、违约责任的语义审查没有完成。'
            "因此不能据此判断合同风险，也不能当作“已检查、无问题”。</div>",
            unsafe_allow_html=True,
        )
    else:
        st.warning(
            f"部分条款未能完成 AI 语义审查：{failed_count}/{total} 条。"
            "以下条款不能按无风险处理，需要人工复核。"
        )

    grouped: dict[str, list[str]] = {}
    for review in failed:
        location = str(review.get("location", "") or "未命名条款").strip()
        category = _error_category(review.get("ai_error"))
        grouped.setdefault(category, []).append(location)

    for category, locations in grouped.items():
        st.markdown(
            f'<div class="lg-note"><div class="lg-note-title">{esc(category)}</div>'
            f'{esc("、".join(locations))}</div>',
            unsafe_allow_html=True,
        )

    st.caption(
        "处理建议：未配置 Key 时先配置 SILICONFLOW_API_KEY（或 ZHIPUAI_API_KEY）；"
        "超时或连接失败可稍后重试；仍失败时请人工审查上述条款。"
        "技术细节可展开对应条款卡片查看。"
    )


def render_timings(result: dict) -> None:
    """展示本次各阶段实测耗时；仅作参考，不宣称达到性能目标。"""
    timings = result.get("timings")
    if not timings:
        return
    st.markdown(
        '<div class="lg-note"><div class="lg-note-title">本次耗时</div>'
        f"解析 {timings.get('parse', 0)} 秒 · 机械核对 {timings.get('checks', 0)} 秒 · "
        f"AI 审查 {timings.get('review', 0)} 秒 · 合计 {timings.get('total', 0)} 秒"
        "（单份初筛目标 ≤3 分钟，此处为实测参考，不代表已达标）</div>",
        unsafe_allow_html=True,
    )


def render_checks(checks: list[dict]) -> None:
    st.markdown('<div class="lg-section">三项机械核对</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="lg-note-under">机械核对只检查文字和数字一致性，不判断法律风险。</div>',
        unsafe_allow_html=True,
    )

    columns = st.columns(3, gap="medium")
    for index, (column, check) in enumerate(zip(columns, checks)):
        raw_status = str(check.get("status", "") or "")
        status = "未确认" if raw_status in ("信息不全", "未确认") else raw_status
        color, background, border = CHECK_STYLE.get(status, CHECK_STYLE["需人工确认"])
        with column:
            with st.container(key=f"check-{index}"):
                st.markdown(
                    f'<div class="lg-check-name">{esc(check.get("item", ""))}</div>'
                    f'<span class="lg-badge" style="color:{color};background:{background};'
                    f'border-color:{border}">{esc(status)}</span>'
                    f'<div class="lg-check-loc">位置：{esc(check.get("location", ""))}</div>'
                    f'<div class="lg-check-detail">{esc(check.get("detail", ""))}</div>',
                    unsafe_allow_html=True,
                )


def render_no_risk_card(review: dict, index: int) -> None:
    location = review.get("location", "")
    label = TYPE_LABELS.get(review.get("clause_type") or CLAUSE_PAYMENT, "条款")
    with st.expander(f"无风险｜本条未发现需要修改的问题｜{location}", expanded=False):
        with st.container(key=f"rcard-none-{index}"):
            st.markdown(
                f'<div class="lg-card-head">{badge("无风险")} 本条未发现需要修改的问题</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<div class="lg-note"><div class="lg-note-title">原因</div>'
                f'{esc(review.get("reason", "") or "本条未发现需要修改的问题。")}</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<div class="lg-note"><div class="lg-note-title">程序观察 / 规则复核</div>'
                f'{esc(review.get("rule_note", ""))}</div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<div class="lg-muted">仅代表本条{label}在本次三类问题检查中未发现需要修改的内容，不代表整份合同可直接签署。</div>',
                unsafe_allow_html=True,
            )


_PROGRAM_NOTE_PREFIX = "【程序补充】"
_CN_NUMERALS = "零一二三四五六七八九十百"
_CLAUSE_GUIDE_VERBS = ("修改为", "改为", "修订为", "调整为")


def _strip_clause_guide(text: str) -> str:
    """去掉模型按 SYSTEM_PROMPT 要求写的“将第X条修改为：”引导语，只保留条款正文。"""
    stripped = text.lstrip()
    if not stripped.startswith("将第"):
        return text
    rest = stripped[2:]
    index = rest.find("条")
    if index <= 0:
        return text
    numeral = rest[:index]
    if not all(ch in _CN_NUMERALS or ch.isdigit() for ch in numeral):
        return text
    after = rest[index + 1:]
    for verb in _CLAUSE_GUIDE_VERBS:
        if after.startswith(verb):
            tail = after[len(verb):]
            if tail[:1] in ("：", ":"):
                tail = tail[1:]
            return tail.lstrip()
    return text


def _clean_for_copy(text: str) -> str:
    """生成可复制的干净文本：去掉“【程序补充】”标记和“将第X条修改为：”引导语，但保留补充条款正文。"""
    normalized = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    kept: list[str] = []
    blank = False
    for raw_line in normalized.split("\n"):
        line = raw_line
        if line.strip().startswith(_PROGRAM_NOTE_PREFIX):
            line = line.strip()[len(_PROGRAM_NOTE_PREFIX):].lstrip()
            if not line:
                continue
        line = _strip_clause_guide(line)
        if not line.strip():
            if blank:
                continue
            blank = True
            kept.append("")
        else:
            blank = False
            kept.append(line.rstrip())
    return "\n".join(kept).strip()


def _json_for_inline_script(value: object) -> str:
    """把文本安全嵌入 <script>：json.dumps 不会转义 </script>，必须自己处理。"""
    payload = json.dumps(value, ensure_ascii=False)
    return (
        payload.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def render_replacement_text(replacement: str) -> None:
    """替换文本：右上角常显复制按钮，复制的是清洗后的文本。"""
    copy_text = _clean_for_copy(replacement)
    escaped = html.escape(copy_text)
    payload = _json_for_inline_script(copy_text)
    block = f"""
<!DOCTYPE html>
<html><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline';">
<style>
  * {{box-sizing: border-box;}}
  html, body {{margin: 0; padding: 0; background: transparent;
    font-family: -apple-system, "Segoe UI", "Microsoft YaHei", sans-serif;}}
  .box {{position: relative; border: 1px dashed #D0D5DD; border-radius: 8px;
    background: #FFFFFF; padding: 12px 16px 14px;}}
  .toolbar {{position: absolute; top: 8px; right: 10px;}}
  .copy {{font-family: inherit; font-size: 12.5px; line-height: 1.6; cursor: pointer;
    color: #344054; background: #FFFFFF; border: 1px solid #D0D5DD; border-radius: 6px;
    padding: 3px 10px;}}
  .copy:hover {{border-color: #98A2B3;}}
  .copy.copied {{color: #175CD3; border-color: #B2DDFF; background: #EFF8FF;}}
  pre {{margin: 0; padding-right: 62px; white-space: pre-wrap; word-break: break-word;
    font-family: ui-monospace, SFMono-Regular, "Cascadia Mono", Consolas, monospace;
    font-size: 13px; line-height: 1.75; color: #101828;}}
</style></head><body>
  <div class="box">
    <div class="toolbar"><button class="copy" id="lexguard-copy" type="button">复制</button></div>
    <pre id="lexguard-text">{escaped}</pre>
  </div>
  <script>
    (function () {{
      var text = {payload};
      var btn = document.getElementById("lexguard-copy");
      function fallbackCopy() {{
        var area = document.createElement("textarea");
        area.value = text;
        area.style.position = "fixed";
        area.style.top = "0";
        area.style.left = "0";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.focus();
        area.select();
        var ok = false;
        try {{ ok = document.execCommand("copy"); }} catch (err) {{ ok = false; }}
        document.body.removeChild(area);
        feedback(ok);
      }}
      function feedback(ok) {{
        btn.textContent = ok ? "已复制" : "复制失败";
        btn.className = ok ? "copy copied" : "copy";
        setTimeout(function () {{ btn.textContent = "复制"; btn.className = "copy"; }}, 1600);
      }}
      btn.addEventListener("click", function () {{
        if (navigator.clipboard && navigator.clipboard.writeText) {{
          navigator.clipboard.writeText(text).then(function () {{ feedback(true); }}, fallbackCopy);
        }} else {{
          fallbackCopy();
        }}
      }});
    }})();
  </script>
</body></html>
"""
    st.iframe(block, width="stretch", height="content", alt="建议改法")


def render_risk_card(review: dict, index: int, level: str, expanded: bool) -> None:
    label = TYPE_LABELS.get(review.get("clause_type") or CLAUSE_PAYMENT, "条款")
    location = str(review.get("location", "") or label)
    title = truncate_title(str(review.get("risk_title", "") or f"{label}风险"))
    model_level = str(review.get("model_risk_level", "") or "").strip()

    with st.container(key=f"rcard-{'high' if level == '高风险' else 'std'}-{index}"):
        with st.expander(f"{level}｜{title}｜{location}", expanded=expanded):
            st.markdown(
                f'<div class="lg-check-loc">条款位置：{esc(location)}</div>',
                unsafe_allow_html=True,
            )
            duplicate_locations = [
                str(item)
                for item in (review.get("duplicate_locations") or [])
                if item
            ]
            if duplicate_locations:
                st.markdown(
                    f'<div class="lg-check-loc">同一问题另见：{esc("、".join(duplicate_locations))}</div>',
                    unsafe_allow_html=True,
                )

            st.markdown('<div class="lg-muted">原文引用</div>', unsafe_allow_html=True)
            st.markdown(
                f'<div class="lg-quote">{esc(review.get("original_text", ""))}</div>',
                unsafe_allow_html=True,
            )

            st.markdown('<div class="lg-muted">为什么</div>', unsafe_allow_html=True)
            if level == "需人工确认":
                points = " / ".join(confirm_points(review))
                st.markdown(
                    '<div class="lg-confirm"><div class="lg-confirm-title">需要人工确认</div>'
                    f"{esc(points)}</div>",
                    unsafe_allow_html=True,
                )
            # 修改 5：程序规则把模型初判等级上调时，在“为什么”末尾追加上调说明（见 build_reason_text）。
            reason_text = build_reason_text(
                str(review.get("reason", "") or ""),
                level,
                model_level,
                str(review.get("rule_note", "") or ""),
            )
            st.markdown(
                f'<div style="font-size:14px;color:#344054;line-height:1.8;">'
                f"{esc(reason_text)}</div>",
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<div class="lg-note"><div class="lg-note-title">程序观察 / 规则复核</div>'
                f'{esc(review.get("rule_note", ""))}</div>',
                unsafe_allow_html=True,
            )
            ai_error = str(review.get("ai_error", "") or "").strip()
            if ai_error:
                st.markdown('<div class="lg-muted">技术信息（排查用，普通用户可忽略）</div>', unsafe_allow_html=True)
                st.code(ai_error)

            text_warnings = review.get("text_warnings") or []
            if text_warnings:
                items = "".join(f"<li>{esc(item)}</li>" for item in text_warnings)
                st.markdown(
                    '<div class="lg-warn"><div class="lg-warn-title">模型文本需人工核对，不能直接照抄</div>'
                    f"<ul>{items}</ul></div>",
                    unsafe_allow_html=True,
                )

            program_notes = review.get("program_notes") or []
            if program_notes:
                items = "".join(f"<li>{esc(item)}</li>" for item in program_notes)
                st.markdown(
                    '<div class="lg-note"><div class="lg-note-title">程序补充说明</div>'
                    f"<ul>{items}</ul></div>",
                    unsafe_allow_html=True,
                )

            suggestion = str(review.get("suggestion", "") or "").strip()
            if suggestion:
                st.markdown('<div class="lg-muted">建议</div>', unsafe_allow_html=True)
                st.markdown(
                    f'<div style="font-size:14px;color:#344054;line-height:1.8;">{esc(suggestion)}</div>',
                    unsafe_allow_html=True,
                )

            replacement = (
                str(review.get("replacement_text", "") or "")
                .replace("\r\n", "\n")
                .replace("\r", "\n")
                .strip()
            )
            if replacement:
                st.markdown(
                    '<div class="lg-muted">建议改法（发给对方沟通用，引导语不要写进合同正文）</div>',
                    unsafe_allow_html=True,
                )
                if text_warnings:
                    st.text_area(
                        "框内可直接修改，改好后手动全选复制",
                        value=_clean_for_copy(replacement),
                        height=220,
                        key=f"replacement-fix-{'high' if level == '高风险' else 'std'}-{index}",
                    )
                    st.caption("该替换文本存在上列问题，未提供一键复制；请在框内修正后手动复制使用。")
                else:
                    render_replacement_text(replacement)

            fallback = str(review.get("fallback_plan", "") or "").strip()
            if fallback:
                st.markdown('<div class="lg-muted">对方坚持时的退让方案</div>', unsafe_allow_html=True)
                st.markdown(
                    f'<div style="font-size:14px;color:#344054;line-height:1.8;">{esc(fallback)}</div>',
                    unsafe_allow_html=True,
                )

            context_titles = [str(item) for item in (review.get("context_titles") or []) if item]
            with st.popover("本次送入的参考条款", key=f"ctx-{'high' if level == '高风险' else 'std'}-{index}"):
                if context_titles:
                    for context_title in context_titles:
                        st.markdown(f"- {esc(context_title)}", unsafe_allow_html=True)
                else:
                    st.markdown("（无）")

            if model_level:
                conflict_note = str(review.get("conflict_note", "") or "").strip()
                if conflict_note:
                    st.markdown(
                        f'<div class="lg-muted">模型初判：{esc(model_level)}；'
                        f"{esc(conflict_note)}</div>",
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown(
                        f'<div class="lg-muted">模型初判：{esc(model_level)}；'
                        f"程序规则判定：{esc(level)}；最终以程序规则为准。</div>",
                        unsafe_allow_html=True,
                    )


def render_clause_reviews(reviews: list[dict]) -> None:
    st.markdown(
        '<div class="lg-section">条款审查（付款 / 交付验收 / 违约责任）</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="lg-note-under">三类条款分别审查；未列出的其他条款未审查，不代表没有风险。</div>',
        unsafe_allow_html=True,
    )

    if not reviews:
        st.markdown(
            '<div class="lg-empty">未识别到付款、交付验收或违约责任条款，需人工确认合同是否包含相关约定；'
            "本次未能给出审查结论。</div>",
            unsafe_allow_html=True,
        )
        return

    card_index = 0
    high_seen = 0
    hidden_high: list[dict] = []
    hidden_talk = select_hidden_talk(reviews)
    hidden_talk_ids = {id(review) for review in hidden_talk}

    for clause_type in TYPE_ORDER:
        typed_reviews = [
            review
            for review in reviews
            if (review.get("clause_type") or CLAUSE_PAYMENT) == clause_type
        ]
        label = TYPE_LABELS[clause_type]
        st.markdown(
            f'<div class="lg-card-head" style="margin:18px 0 4px;">{esc(label)}</div>',
            unsafe_allow_html=True,
        )

        if not typed_reviews:
            st.markdown(
                f'<div class="lg-muted">未识别到{esc(label)}，本轮未审查；不代表没有风险。</div>',
                unsafe_allow_html=True,
            )
            continue

        for review in sort_reviews(typed_reviews):
            level = normalize_level(review.get("risk_level"))
            if level == "可谈点" and id(review) in hidden_talk_ids:
                continue
            if level == "高风险":
                high_seen += 1
                if high_seen > MAX_HIGH_RISK_SHOWN:
                    hidden_high.append(review)
                    continue
                render_risk_card(review, card_index, level, expanded=True)
            elif level == "无风险":
                render_no_risk_card(review, card_index)
            else:
                render_risk_card(review, card_index, level, expanded=False)
            card_index += 1

    if hidden_talk:
        with st.expander(f"其余可谈点（{len(hidden_talk)} 条，已折叠）", expanded=False):
            st.markdown(
                '<div class="lg-muted">以下条款已审查，按产品要求折叠展示；'
                "折叠不代表没有风险，需要时仍应逐条处理。</div>",
                unsafe_allow_html=True,
            )
            for review in hidden_talk:
                location = str(review.get("location", "") or "").strip() or "未命名条款"
                title = truncate_title(str(review.get("risk_title", "") or "可谈点"))
                st.markdown(f"- **{esc(location)}**：{esc(title)}", unsafe_allow_html=True)
                reason = str(review.get("reason", "") or "").strip()
                if reason:
                    st.caption(reason)

    if hidden_high:
        with st.expander(f"其余高风险（{len(hidden_high)} 条，建议逐条人工复核）", expanded=False):
            st.markdown(
                '<div class="lg-muted">受页面展示上限限制未展开完整建议；'
                "以下条款仍按高风险计入结论，不能因为折叠而忽略。</div>",
                unsafe_allow_html=True,
            )
            for review in hidden_high:
                location = str(review.get("location", "") or "").strip() or "未命名条款"
                title = truncate_title(str(review.get("risk_title", "") or "高风险"))
                st.markdown(f"- **{esc(location)}**：{esc(title)}", unsafe_allow_html=True)
                reason = str(review.get("reason", "") or "").strip()
                if reason:
                    st.caption(reason)

    st.markdown(
        '<div class="lg-muted">以上为 AI 辅助判断，不构成法律意见。'
        "所有等级的条款（含可谈点与无风险）都不代表已经处理完毕；"
        "高风险与需人工确认的条款仍需逐条处理，未审查部分风险未知，签署前仍需人工确认。</div>",
        unsafe_allow_html=True,
    )


def render_unreviewed(unreviewed: list[dict]) -> None:
    st.markdown('<div class="lg-section">本次未审查的相关条款</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="lg-note-under">以下条款本轮没有做实质风险判断（超出上限或无法归入三类），'
        "未列出的条款也不代表无风险。</div>",
        unsafe_allow_html=True,
    )

    if not unreviewed:
        st.markdown(
            '<div class="lg-muted">没有其他相关的付款、验收或违约条款。</div>',
            unsafe_allow_html=True,
        )
        return

    for block in unreviewed:
        with st.expander(block.get("title", "相关条款"), expanded=False):
            st.markdown(
                f'<div class="lg-quote">{esc(strip_repeated_title(block))}</div>',
                unsafe_allow_html=True,
            )


def render_notice(notice: dict | None) -> None:
    if not notice:
        return
    kind = notice.get("kind")
    text = notice.get("text", "")
    if kind == "scan_pdf":
        st.error(text)
        st.caption("本版不做 OCR，也不从图片中提取文字，因此不会对扫描件给出任何审查结论。")
    elif kind == "error":
        st.error(text)


def main() -> None:
    st.set_page_config(page_title="LexGuard AI", layout="wide")
    st.markdown(STYLE, unsafe_allow_html=True)

    st.session_state.setdefault("analysis", None)
    st.session_state.setdefault("notice", None)
    st.session_state.setdefault("checked_key", None)

    render_scope()

    party = st.radio(
        "我方身份",
        [PARTY_BUYER, PARTY_SELLER],
        index=1,
        format_func=lambda key: PARTY_OPTIONS[key],
        horizontal=True,
        help="选择你在合同中的身份，审查建议会按该立场生成；切换身份后需要重新检查。",
    )

    uploaded_file = st.file_uploader(
        "上传一份合同",
        type=["docx", "pdf"],
        key="uploader",
        help="支持 .docx 和文本型 .pdf；扫描件暂不识别",
    )

    current_key = (
        _upload_fingerprint(uploaded_file, party)
        if uploaded_file is not None
        else None
    )
    existing = st.session_state.get("analysis")
    already_checked = bool(
        current_key
        and st.session_state.get("checked_key") == current_key
        and existing
        and existing.get("file_key") == current_key
    )

    start = st.button(
        "重新检查" if already_checked else "开始检查",
        type="primary",
        disabled=uploaded_file is None,
    )
    steps_slot = st.empty()

    if start and uploaded_file is not None:
        st.session_state["analysis"] = None
        st.session_state["notice"] = None
        render_steps(steps_slot, ["active", "pending", "pending"])

        try:
            started = time.perf_counter()
            paragraphs, page_text, total_chars, is_long_pdf = read_uploaded_file(uploaded_file)
            parsed = time.perf_counter()
            render_steps(steps_slot, ["done", "active", "pending"])

            blocks = split_clauses(paragraphs)
            checks = [
                check_amount(blocks),
                check_party_names(blocks),
                check_tax(blocks),
            ]
            checked = time.perf_counter()
            render_steps(steps_slot, ["done", "done", "active"])

            reviews, reviewed_blocks, extra_reviews = run_clause_reviews(blocks, party)
            finished = time.perf_counter()

            timings = {
                "parse": round(parsed - started, 2),
                "checks": round(checked - parsed, 2),
                "review": round(finished - checked, 2),
                "total": round(finished - started, 2),
            }

            st.session_state["analysis"] = {
                "file_key": current_key,
                "filename": uploaded_file.name,
                "party": party,
                "page_text": page_text,
                "total_chars": total_chars,
                "blocks_count": len(blocks),
                "checks": checks,
                "clause_reviews": reviews,
                "unreviewed_blocks": collect_unreviewed(blocks, reviewed_blocks),
                "pdf_warning": is_long_pdf,
                "extra_reviews": extra_reviews,
                "timings": timings,
            }
            st.session_state["checked_key"] = current_key
            st.rerun()
        except ScanPDFError:
            render_steps(steps_slot, ["failed", "pending", "pending"], title="解析失败")
            st.session_state["notice"] = {"kind": "scan_pdf", "text": SCAN_PDF_MESSAGE}
        except Exception as exc:  # 解析失败必须明确报错，不能给出结论
            render_steps(steps_slot, ["failed", "pending", "pending"], title="解析失败")
            st.session_state["notice"] = {"kind": "error", "text": f"解析失败：{exc}"}
    elif already_checked:
        render_steps(steps_slot, ["done", "done", "done"], title="检查完成")

    result = st.session_state.get("analysis")
    if result and result.get("file_key") != current_key:
        st.session_state["analysis"] = None
        st.session_state["checked_key"] = None
        result = None
    if uploaded_file is None:
        st.session_state["notice"] = None

    render_notice(st.session_state.get("notice"))

    if not result:
        return

    if result.get("pdf_warning"):
        st.warning("这份 PDF 超过 20 页，本次仍会审查三类条款，但结果仅供人工复核参考；建议优先使用 20 页以内合同。")

    render_exception_status(result)
    render_summary(result)
    render_timings(result)
    render_checks(result.get("checks", []))
    render_clause_reviews(result.get("clause_reviews", []))

    extra_reviews = result.get("extra_reviews") or {}
    for clause_type in TYPE_ORDER:
        count = int(extra_reviews.get(clause_type, 0) or 0)
        if count > 0:
            st.warning(
                f"另有 {count} 条{TYPE_LABELS[clause_type]}超出本轮上限，未审查，需人工复核。"
            )

    render_unreviewed(result.get("unreviewed_blocks", []))


if __name__ == "__main__":
    main()
