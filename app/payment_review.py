"""LexGuard AI 付款条款审查库。

设计原则：
1. 程序规则负责“定级”，模型负责“解释、建议、替换文本、退让方案”。
2. 模型失败时不允许直接放行；规则判高风险仍保留高风险，其余转人工确认。
3. 不假设原合同已有任何具体比例、金额或条款。
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from typing import Any

MODEL = "qwen3.8-27b"
API_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
MAX_CONTEXT_BLOCKS = 5
MAX_CONTEXT_CHARS = 3000
REQUEST_TIMEOUT = 90

RISK_LEVELS = ("高风险", "可谈点", "无风险", "需人工确认")

CLAUSE_PAYMENT = "付款"
CLAUSE_ACCEPTANCE = "验收"
CLAUSE_BREACH = "违约"
CLAUSE_TYPES = (CLAUSE_PAYMENT, CLAUSE_ACCEPTANCE, CLAUSE_BREACH)


class NonRetryableModelError(RuntimeError):
    """鉴权或配置错误，重试不会成功，应直接转人工确认。"""

CONTEXT_KEYWORDS = (
    "付款", "预付款", "尾款", "质保金", "发票",
    "验收", "交付", "签收", "违约", "逾期", "责任",
)

PARTY_SELLER = "seller"
PARTY_BUYER = "buyer"
PARTY_OPTIONS = {
    PARTY_SELLER: "乙方（供方/卖方）",
    PARTY_BUYER: "甲方（采购方/买方）",
}


def normalize_party(party: str | None) -> str:
    return PARTY_BUYER if party == PARTY_BUYER else PARTY_SELLER


def party_label(party: str | None) -> str:
    return PARTY_OPTIONS[normalize_party(party)]


def _party_stance(party: str) -> str:
    if normalize_party(party) == PARTY_BUYER:
        return (
            "合同角色：我方是甲方（采购方/买方），乙方是供方/收款方。"
            "所有建议、替换文本、退让方案都必须站在甲方立场："
            "重点防止预付款过多或过早、付款早于交付验收、验收标准被乙方单方解释、我方违约责任过重。"
        )
    return (
        "合同角色：我方是乙方（供方/卖方），甲方是采购方/付款方。"
        "所有建议、替换文本、退让方案都必须站在乙方立场："
        "重点防止尾款回收慢、验收被拖延、甲方逾期付款无责任。"
    )


_PAYMENT_RULES = {
    PARTY_SELLER: {
        "STANCE": _party_stance(PARTY_SELLER),
        "RULE5": "5. 预付款没有写具体天数或日期，判高风险。若只写“合同签订后”但没有天数，risk_title 写“预付款未约定支付期限”，不要写“起算点模糊”，因为合同签订后是明确事件，缺的是期限。risk_title 必须具体说明风险类型，禁止只写“付款条款风险”；多处风险可以合并，但必须点到具体问题。",
        "RULE6": "6. 尾款账期：30日以内无风险；31至60日可谈点；超过60日高风险。尾款超过60日判高风险时，suggestion 必须建议缩至30日内，不能写30-45日、60日以内这类更宽目标。",
        "RULE9": "9. 如果验收期限模糊或缺失，replacement_text 和 fallback_plan 必须同时处理验收起算点：写清“货物送达/交付后 X 日内完成验收；逾期未提出书面异议，视为验收合格”，或写出实际验收条款的条号（如“将第X条修改为……”），不得写死“第六条”。只改付款天数不算修复，因为验收仍可被无限拖延。",
        "RULE10": "10. fallback_plan 必须是真实交换：写清对方得到什么、我方得到什么；不能重复主条款已经有的保护。退让方案里不得要求我方支付尾款。不得无条件接受90日账期；若接受，必须同时要求预付款提高、银行保函/担保或把绝对上限压到60日内等对价。",
    },
    PARTY_BUYER: {
        "STANCE": _party_stance(PARTY_BUYER),
        "RULE5": "5. 预付款比例过高、或付款节点早于交付/验收，判高风险；若只写“合同签订后支付”但没有天数，risk_title 写“预付款支付时间与交付节点不明确”，不要写“起算点模糊”，因为合同签订后是明确事件。risk_title 必须具体说明风险类型，禁止只写“付款条款风险”。",
        "RULE6": "6. 尾款账期：60日以上对我方资金占用有利，不因账期长判高风险；验收后15日内即付清可列为可谈点，提示保留足够的验收与异议时间。",
        "RULE9": "9. 如果验收期限或验收标准模糊、缺失，replacement_text 和 fallback_plan 必须同时写清验收标准与验收期限：例如“货物送达后 X 日内完成验收；逾期未提出书面异议，视为验收合格”，避免乙方单方解释。只改付款天数不算修复。",
        "RULE10": "10. fallback_plan 必须是真实交换：写清对方得到什么、我方得到什么；不得要求我方提高预付款比例或把付款节点提前到验收之前。可以接受较短账期时，必须同时要求延长质保、增加履约担保或分批验收等对价。",
    },
}

_PAYMENT_PROMPT_TEMPLATE = """你是企业合同付款条款审查助手，服务对象是没有专职法务的中小企业。

[[STANCE]]

你只判断“付款条款”这一条主条款。参考条款只能作为理解背景，不能替代主条款，也不能把参考条款的内容说成主条款已经约定。

必须遵守：
1. 只输出合法 JSON，不要输出 JSON 以外的任何文字。
2. 判断“未约定”只能针对主条款；不能因为参考条款有约定，就说主条款已约定。
3. 引用参考条款时必须写明“参考条款”，不得写成主条款原文。
4. “及时、尽快、合理期限、合理时间”不算明确期限。
[[RULE5]]
[[RULE6]]
7. 验收起算点：有具体天数或客观事件为“明确”；只有“及时”等模糊词为“模糊”；完全没有可用于确定起算点的约定为“缺失”。
8. replacement_text 必须是完整的一整条条款，不能只写修改片段；修改现有条款时必须写“将第X条修改为”。涉及交货或验收地点时，只能写“甲方指定地点”“甲方仓库”或“甲方收货地址”，不得写“乙方指定地点”。
[[RULE9]]
[[RULE10]]
11. 所有百分比必须写明基数。优先逐处写成“合同总价的X%”或“未付金额的X%”；尾款优先写成“合同总价的70%作为尾款”；禁止写“剩余X%的尾款”“剩余合同总价的70%”“预付款30%”这类没有基数或语序绕的写法。如果同一条款已经明确写“上述百分比均以合同总价为基数”，可以视为已写明基数。
12. 不得声称原合同已经存在某个具体比例、金额或条款。原文没有写明的，必须写“增加”或“明确为”，不得写“从X提高至Y”。MVP 口径：任何字段都不得主动拟定具体的逾期违约金比例或赔偿金额（包括“明确为每日万分之X”“增加百分之X违约金”）。原文已有违约金标准的，只能引用原文；原文没有的，只能写“建议增加逾期付款违约金条款，具体比例由双方协商确定”，或改谈账期、预付款、保函/担保、验收期限。不能写“保留/沿用原有万分之几”。引用现有条款内容时，必须能在参考条款或主条款原文中找到；找不到就不得假设。引用“第X条”时，必须确认原文确有该条，且该条确实约定了所引用的内容。
13. 无风险时，suggestion、replacement_text、fallback_plan 可以为空字符串。
14. 不要给出“可以签署”“审核通过”的结论。

输出字段：
{
  "clause_type": "付款",
  "risk_level": "高风险|可谈点|无风险|需人工确认",
  "risk_title": "简短标题",
  "reason": "必须引用主条款原文并说明判断依据",
  "suggestion": "一句话建议",
  "replacement_text": "完整替换条款；无风险时可为空",
  "fallback_plan": "真实交换方案；无风险时可为空"
}"""


def _render_prompt(template: str, values: dict[str, str]) -> str:
    for key, value in values.items():
        template = template.replace(f"[[{key}]]", value)
    return template


def _payment_system_prompt(party: str) -> str:
    return _render_prompt(_PAYMENT_PROMPT_TEMPLATE, _PAYMENT_RULES[normalize_party(party)])


_ACCEPTANCE_RULES = {
    PARTY_SELLER: {
        "STANCE": _party_stance(PARTY_SELLER),
        "RULE7": "7. 验收结果完全以甲方单方书面意见为最终依据、没有异议期限、没有“逾期未提出异议视为验收合格”，属于高风险，因为验收和付款起算点可被无限拖延。",
        "RULE8": "8. 甲方可以无理由拒收、或拒收没有客观标准和补救程序，属于风险点。",
        "RULE9": "9. 风险等级：高风险＝可能导致货款长期无法结算或我方明显被动；可谈点＝可优化但不致命；无风险＝验收标准、期限、异议机制都明确；信息不足无法判断＝需人工确认。没有明确风险时不要硬凑。",
        "RULE14": "14. fallback_plan 必须是真实交换：写清对方得到什么、我方得到什么，不能重复主条款已有的保护，也不能建议“以甲方意见为准”或无限期验收。",
    },
    PARTY_BUYER: {
        "STANCE": _party_stance(PARTY_BUYER),
        "RULE7": "7. 验收标准完全由乙方单方解释、没有客观标准或异议程序，属于高风险；验收期限过短、未给我方留出合理检验期，也属于风险点。",
        "RULE8": "8. 乙方可以拒绝承认验收结论、或验收后不承担质量责任，属于风险点。",
        "RULE9": "9. 风险等级：高风险＝可能导致我方无法按期收到合格货物、验收标准被乙方单方解释，或付款后缺乏救济；可谈点＝可优化但不致命；无风险＝验收标准、期限、异议机制都明确；信息不足无法判断＝需人工确认。没有明确风险时不要硬凑。",
        "RULE14": "14. fallback_plan 必须是真实交换：写清对方得到什么、我方得到什么，不能重复主条款已有的保护，也不能建议“以乙方意见为准”或无限期拖延验收。",
    },
}

_ACCEPTANCE_PROMPT_TEMPLATE = """你是企业合同交付验收条款审查助手，服务对象是没有专职法务的中小企业。

[[STANCE]]

你只判断“交付验收条款”这一条主条款。参考条款只能作为理解背景，不能替代主条款，也不能把参考条款的内容说成主条款已经约定。

必须遵守：
1. 只输出合法 JSON，不要输出 JSON 以外的任何文字。
2. 判断“未约定”只能针对主条款；不能因为参考条款有约定，就说主条款已约定。
3. 引用参考条款时必须写明“参考条款”，不得写成主条款原文。
4. “及时、尽快、合理期限、合理时间”不算明确期限。
5. 验收期限必须有具体天数或可客观确定的事件（如“货物送达后5个工作日内”）。只有“及时组织验收”“甲方另行通知”这类表述，判验收期限模糊。
6. 验收标准只写“符合国家标准”“符合甲方要求”，但没有任何可执行标准或附件，属于风险点；验收完全由一方单方解释时风险更高。
[[RULE7]]
[[RULE8]]
[[RULE9]]
10. replacement_text 必须是完整的一整条条款（含条款标题和全部关键要素），不能只写修改片段；修改现有条款时必须写“将第X条修改为”。涉及交货或验收地点时，只能写“甲方指定地点”“甲方仓库”或“甲方收货地址”，不得写“乙方指定地点”。
11. 替换文本里可以给出建议的验收天数（例如“货物送达后5个工作日内”），但必须写成建议条款，不得声称原文已有该天数。
12. 不得编造原文没有的比例、金额、期限或条款号；引用“第X条”时，必须确认原文确有该条，且该条确实约定了所引用的内容。
13. MVP 不允许拟定具体违约金比例或赔偿金额。需要违约责任时，只能写“具体比例由双方协商确定”。
[[RULE14]]
15. 无风险时，suggestion、replacement_text、fallback_plan 可以为空字符串。
16. 不要给出“可以签署”“审核通过”的结论。

输出字段：
{
  "clause_type": "验收",
  "risk_level": "高风险|可谈点|无风险|需人工确认",
  "risk_title": "简短标题，必须具体说明风险类型，禁止只写“验收条款风险”",
  "reason": "必须引用主条款原文并说明判断依据",
  "suggestion": "一句话建议",
  "replacement_text": "完整替换条款；无风险时可为空",
  "fallback_plan": "真实交换方案；无风险时可为空"
}"""


def _acceptance_system_prompt(party: str) -> str:
    return _render_prompt(_ACCEPTANCE_PROMPT_TEMPLATE, _ACCEPTANCE_RULES[normalize_party(party)])


_BREACH_RULES = {
    PARTY_SELLER: {
        "STANCE": _party_stance(PARTY_SELLER),
        "RULE4": "4. 违约责任应当双向对等：只约定我方（乙方）违约责任、不约定甲方违约责任，或甲方违约责任只写“承担相应责任”“双方另行协商”而没有可执行后果，属于风险点。",
        "RULE6": "6. 甲方逾期付款没有任何违约责任或救济手段，属于风险点；从乙方立场看，这直接影响到期收款。",
    },
    PARTY_BUYER: {
        "STANCE": _party_stance(PARTY_BUYER),
        "RULE4": "4. 违约责任应当双向对等：只约定我方（甲方）违约责任、不约定乙方违约责任，或乙方违约责任只写“承担相应责任”“双方另行协商”而没有可执行后果，属于风险点。",
        "RULE6": "6. 乙方逾期交货、交付不合格没有任何违约责任或救济手段，属于风险点；从甲方立场看，这直接影响我方能否按期收到合格货物。",
    },
}

_BREACH_PROMPT_TEMPLATE = """你是企业合同违约责任条款审查助手，服务对象是没有专职法务的中小企业。

[[STANCE]]

你只判断“违约责任条款”这一条主条款。参考条款只能作为理解背景，不能替代主条款，也不能把参考条款的内容说成主条款已经约定。

必须遵守：
1. 只输出合法 JSON，不要输出 JSON 以外的任何文字。
2. 判断“未约定”只能针对主条款；不能因为参考条款有约定，就说主条款已约定。
3. 引用参考条款时必须写明“参考条款”，不得写成主条款原文。
[[RULE4]]
5. 我方违约金明显过高（例如按合同总额的较大比例、按日累计且没有上限、明显超过可预见损失），属于高风险。
[[RULE6]]
7. 主条款完全没有约定违约后果时，结合原文判断是“高风险”还是“需人工确认”，并说明依据；不得假设其他条款已经约定。
8. 原文已有具体违约金比例的，只能引用原文并说明问题，不得替双方拟定新的比例或金额（包括“每日万分之X”“按合同总额X%”“赔偿X元”）。即使目的是替代原文过高的比例，也不得提出任何新的数字比例、百分比或上限（例如“按日0.05%”“累计不超过5%”“每日万分之五”）。需要新约定时，只能写“具体比例由双方协商确定”，或改为付款节点、担保、解除权、以实际损失为限等不含具体数字的约定。
9. 不得声称原合同已经存在某个具体比例、金额或条款。原文没有写明的，必须写“增加”或“明确为”，不得写“从X提高至Y”，也不得写“保留/沿用原有万分之几”。引用“第X条”时，必须确认原文确有该条且确实约定了所引用的内容。
10. replacement_text 必须是完整的一整条条款（含条款标题和全部关键要素），不能只写修改片段；修改现有条款时必须写“将第X条修改为”。
11. fallback_plan 必须是真实交换：写清对方得到什么、我方得到什么；不得无条件接受我方单方承担高额违约金，也不得在退让方案里提出新的数字比例或上限。
12. 无风险时，suggestion、replacement_text、fallback_plan 可以为空字符串。
13. 不要给出“可以签署”“审核通过”的结论。

输出字段：
{
  "clause_type": "违约",
  "risk_level": "高风险|可谈点|无风险|需人工确认",
  "risk_title": "简短标题，必须具体说明风险类型，禁止只写“违约条款风险”",
  "reason": "必须引用主条款原文并说明判断依据",
  "suggestion": "一句话建议",
  "replacement_text": "完整替换条款；无风险时可为空",
  "fallback_plan": "真实交换方案；无风险时可为空"
}"""


def _breach_system_prompt(party: str) -> str:
    return _render_prompt(_BREACH_PROMPT_TEMPLATE, _BREACH_RULES[normalize_party(party)])


def _system_prompt(clause_type: str, party: str) -> str:
    if clause_type == CLAUSE_PAYMENT:
        return _payment_system_prompt(party)
    if clause_type == CLAUSE_ACCEPTANCE:
        return _acceptance_system_prompt(party)
    if clause_type == CLAUSE_BREACH:
        return _breach_system_prompt(party)
    raise ValueError(f"不支持的条款类型：{clause_type}")


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def is_payment_clause(block: dict[str, Any]) -> bool:
    """判断一个条款块是不是“付款方式”主条款，排除逾期付款、违约责任。"""
    title = _norm(block.get("title", ""))
    if "逾期" in title or "违约" in title:
        return False
    if any(word in title for word in ("付款", "支付", "价款", "货款")):
        return True

    text = _norm(block.get("text", ""))
    first_line = text.split("。")[0]
    if any(word in first_line for word in ("付款方式", "支付方式", "价款支付")):
        return True
    return False


BREACH_TITLE_WORDS = ("违约", "逾期", "赔偿", "罚则")
# “交付地点”“交货时间”属于交付安排，不是验收条款，所以不把“交付/交货”单独算验收。
ACCEPTANCE_TITLE_WORDS = ("验收", "签收")


def classify_clause(block: dict[str, Any]) -> str | None:
    """把条款块归入付款/验收/违约三类；三类以外的返回 None，不送模型。

    顺序很重要：付款条款先判，避免“验收合格后付款”被当成验收条款；
    “逾期付款”“违约责任”由 is_payment_clause 排除后再归入违约。
    """
    if is_payment_clause(block):
        return CLAUSE_PAYMENT

    title = _norm(block.get("title", ""))
    # BUG-15：不可抗力条款首句常含“不承担违约责任”，但它不是违约责任条款，直接排除，不送模型。
    if "不可抗力" in title:
        return None
    if any(word in title for word in BREACH_TITLE_WORDS):
        return CLAUSE_BREACH
    if any(word in title for word in ACCEPTANCE_TITLE_WORDS):
        return CLAUSE_ACCEPTANCE

    first_line = _norm(block.get("text", "")).split("。")[0]
    if any(word in first_line for word in ("违约金", "违约责任", "逾期交货", "逾期付款")):
        return CLAUSE_BREACH
    if any(word in first_line for word in ("交货验收", "验收期限", "验收标准")):
        return CLAUSE_ACCEPTANCE
    return None


# 组合条款中的小标题，例如「（一）验收」「1. 付款方式」「一、违约责任」。
_SUB_HEADING_RE = re.compile(
    r"^(?:[（(][一二三四五六七八九十百0-9]+[）)]"
    r"|[0-9]+(?:\.[0-9]+)*[、.．]?"
    r"|[一二三四五六七八九十百]+、)"
)


def _sub_heading_types(text: str) -> set[str]:
    """只在明确的小标题行里识别条款类型，避免正文提一句“验收后付款”就误判。"""
    found: set[str] = set()
    for raw_line in str(text or "").splitlines():
        line = _norm(raw_line)
        match = _SUB_HEADING_RE.match(line)
        if not match:
            continue
        rest = line[match.end():].lstrip(" ：:、.．")
        head = rest[:20]
        if not head:
            continue
        if any(word in head for word in ("付款", "支付", "价款", "货款")) and "违约" not in head:
            found.add(CLAUSE_PAYMENT)
        if any(word in head for word in ACCEPTANCE_TITLE_WORDS):
            found.add(CLAUSE_ACCEPTANCE)
        if any(word in head for word in BREACH_TITLE_WORDS):
            found.add(CLAUSE_BREACH)
    return found


def classify_clause_types(block: dict[str, Any]) -> list[str]:
    """返回一个条款块包含的全部审查类型，供组合条款分别送审。

    classify_clause 仍返回单一主类型；这里额外识别标题中的并列主题和正文小标题，
    避免「交付、验收与付款」这类组合条款只审到其中一类。
    """
    types: list[str] = []
    primary = classify_clause(block)
    if primary:
        types.append(primary)

    title = _norm(block.get("title", ""))
    if re.search(r"[、与及和]", title):
        if any(word in title for word in ("付款", "支付", "价款", "货款")) and not any(
            word in title for word in ("逾期", "违约")
        ):
            types.append(CLAUSE_PAYMENT)
        if any(word in title for word in ACCEPTANCE_TITLE_WORDS):
            types.append(CLAUSE_ACCEPTANCE)
        if any(word in title for word in BREACH_TITLE_WORDS):
            types.append(CLAUSE_BREACH)

    for clause_type in _sub_heading_types(block.get("text", "")):
        types.append(clause_type)

    ordered: list[str] = []
    for clause_type in CLAUSE_TYPES:
        if clause_type in types and clause_type not in ordered:
            ordered.append(clause_type)
    return ordered


def _norm_unit(unit: str) -> str:
    """单位统一为“工作日”或“日”；原文写“天”按“日”处理。"""
    return "日" if unit == "天" else unit


# 修改 1：预付款否定表述，命中且未识别到天数时，不判“预付款未约定期限”高风险。
NO_PREPAY_RE = re.compile(
    r"不含[预付首款]+款?|无[预付首款]+款?|不设[预付首款]+款?|不支付[预付首款]+款?"
)

# 修改 2：预付款起算表述扩容（生效/成立/签订/签约/签字盖章/盖章），两条分支取首个非空数字分组。
PREPAY_START_RE = re.compile(
    r"(?:合同)?(?:生效|成立|签订|签约|签字盖章|盖章)(?:之日)?起?后\s*(\d+)\s*个?\s*(?:工作日|日|天)内?"
    r"|(?:合同)?(?:生效|成立|签订|签约|签字盖章|盖章)(?:之日)?起?后\s*(\d+)\s*个?\s*(?:工作日|日|天)"
)

# 修改 3：尾款起算点允许条件隔断（验收合格后到数字之间可隔最多30字），但不得跨越句号或分号。
TAIL_RE = re.compile(
    r"验收(?:合格|通过)(?:[^。；]{0,30}?)(\d+)\s*个?\s*(?:工作日|日|天)内"
    r"|验收(?:合格|通过)后\s*(\d+)\s*个?\s*(?:工作日|日|天)内"
)


def _unit_from_match(matched: str) -> str:
    """从匹配到的原文片段里取单位，优先“工作日”，其次“天”，其余按“日”。"""
    if "工作日" in matched:
        return "工作日"
    if "天" in matched:
        return "天"
    return "日"


def _find_prepay_raw(text: str) -> tuple[int | None, str | None]:
    """返回预付款（天数, 单位），保留原文单位，避免“工作日”被误当自然日。"""
    text = _norm(text)
    prepay_part = re.split(r"尾款|验收合格后|验收后", text, maxsplit=1)[0]
    # 放宽：不再强制要求出现“预付/首付”字样；只要预付款段里有“签订/生效/盖章后 X 日”
    # 的起算表述即视为预付款期限，兼容“合同签订后5日内支付30%”这类写法。
    match = PREPAY_START_RE.search(prepay_part)
    if match:
        number = next((group for group in (match.group(1), match.group(2)) if group is not None), None)
        if number is not None:
            return int(number), _norm_unit(_unit_from_match(match.group(0)))
    return None, None


def _find_tail_raw(text: str) -> tuple[int | None, str | None]:
    """返回尾款（天数, 单位），保留原文单位；取最靠前匹配。"""
    text = _norm(text)
    match = TAIL_RE.search(text)
    if match:
        number = next((group for group in (match.group(1), match.group(2)) if group is not None), None)
        if number is not None:
            return int(number), _norm_unit(_unit_from_match(match.group(0)))
    return None, None


def _find_prepay_days(text: str) -> int | None:
    """兼容旧调用：只返回天数，单位见 _find_prepay_raw。"""
    return _find_prepay_raw(text)[0]


def _find_tail_days(text: str) -> int | None:
    """兼容旧调用：只返回天数，单位见 _find_tail_raw。"""
    return _find_tail_raw(text)[0]


def _to_calendar_days(days: int | None, unit: str | None) -> int | None:
    """把工作日折算成自然日（按每周 5 个工作日、周末 2 天折算）；单位是日时原样返回。"""
    if days is None:
        return None
    if unit == "工作日":
        return days + 2 * ((days + 4) // 5)
    return days


def _format_days(days: int | None, unit: str | None) -> str | None:
    """按原文单位拼展示文本；单位是工作日时补注折算后的自然日，便于理解阈值。"""
    if days is None:
        return None
    if unit == "工作日":
        calendar = _to_calendar_days(days, unit)
        return f"{days}个工作日（折合约{calendar}自然日）"
    return f"{days}日"


def _is_acceptance_block(block: dict[str, Any]) -> bool:
    title = _norm(block.get("title", ""))
    text = _norm(block.get("text", ""))
    return "验收" in title or "验收" in text


def _operative_acceptance_status(blocks: list[dict[str, Any]]) -> str:
    """扫描所有验收条款，按“明确 > 模糊 > 缺失”取最好结果。

    同一份合同可能有多条标题含“验收”的条款：例如“交货验收”只写标准、
    “验收期限”才写天数。不能取第一条就下结论。
    """
    titled = [
        block
        for block in blocks
        if "验收" in _norm(block.get("title", "")) and not is_payment_clause(block)
    ]
    candidates = titled or [
        block
        for block in blocks
        if not is_payment_clause(block) and "验收" in _norm(block.get("text", ""))
    ]
    statuses = [_one_acceptance_status(block) for block in candidates]
    if "明确" in statuses:
        return "明确"
    if "模糊" in statuses:
        return "模糊"
    return "缺失"


def _one_acceptance_status(block: dict[str, Any]) -> str:
    """只看一条条款，判断验收期限是 明确 / 模糊 / 缺失。

    必须把“验收期限”和“开发/交付期限”分开：像“120 日内完成开发并提交验收”
    是开发期限，不能当成验收期限明确。标题里的“验收”也要先剥掉，
    否则会从标题跨到正文第一句的数字。
    """
    title = _norm(block.get("title", ""))
    text = _norm(block.get("text", ""))
    if title and text.startswith(title):
        text = text[len(title):].strip()
    explicit = bool(
        re.search(r"验收[^。；]{0,20}?\d+\s*个?\s*(?:工作日|日|天)", text)
        or re.search(
            r"\d+\s*个?\s*(?:工作日|日|天)[^。；]{0,6}(?:内)?(?:组织|完成)?验收",
            text,
        )
    )
    ambiguous = bool(
        re.search(
            r"及时|尽快|合理期限|合理时间|另行通知|书面确认满意|以甲方.{0,20}(?:意见|满意)为准",
            text,
        )
    )
    if explicit:
        return "明确"
    if ambiguous:
        return "模糊"
    return "缺失"


def _acceptance_status(
    blocks: list[dict[str, Any]],
    main_block: dict[str, Any] | None = None,
) -> str:
    """返回验收期限状态。

    审查验收条款时传 main_block，只看被审条款；
    付款规则不传时，找全合同真正规定验收的那一条，避免被开发期限或付款条款带偏。
    """
    if main_block is not None and _is_acceptance_block(main_block):
        return _one_acceptance_status(main_block)
    return _operative_acceptance_status(blocks)


def apply_payment_rules(
    main_block: dict[str, Any],
    all_blocks: list[dict[str, Any]],
    party: str = PARTY_SELLER,
) -> dict[str, Any]:
    """提取付款事实并定级。

    乙方视角：沿用已验证的账期阈值（预付款缺期限、尾款 30/60 日）定级。
    甲方视角：程序只提取事实，不套用乙方阈值，等级交给模型判断；
    没有模型结果时保守落到“需人工确认”，不冒充已判断。
    """
    party = normalize_party(party)
    text = _norm(main_block.get("text", ""))
    prepay_days_raw, prepay_unit = _find_prepay_raw(text)
    tail_days_raw, tail_unit = _find_tail_raw(text)
    prepay_display = _format_days(prepay_days_raw, prepay_unit)
    tail_display = _format_days(tail_days_raw, tail_unit)
    prepay_days = _to_calendar_days(prepay_days_raw, prepay_unit)
    tail_days = _to_calendar_days(tail_days_raw, tail_unit)
    acceptance = _acceptance_status(all_blocks)
    # 修改 1：原文明确“不含/无/不设/不支付 预付款”且未识别到天数时，不单独判预付款高风险；
    # 等级改由验收状态与尾款期限决定，若其余也无问题则落到“无风险”，不计入风险计数。
    prepay_not_applicable = bool(NO_PREPAY_RE.search(text)) and prepay_days is None

    if party == PARTY_BUYER:
        risk_level = "需人工确认"
    elif prepay_days is None and not prepay_not_applicable:
        risk_level = "高风险"
    elif acceptance == "模糊":
        risk_level = "高风险"
    elif acceptance == "缺失":
        risk_level = "需人工确认"
    elif tail_days is None:
        risk_level = "需人工确认"
    elif tail_days <= 30:
        risk_level = "无风险"
    elif tail_days <= 60:
        risk_level = "可谈点"
    else:
        risk_level = "高风险"

    parts = []
    if prepay_not_applicable:
        parts.append("原文明确不含预付款，未设置预付款")
    elif prepay_display is None:
        parts.append("预付款未识别到具体付款期限")
    else:
        parts.append(f"预付款{prepay_display}")
    parts.append(f"验收期限{acceptance}")
    parts.append("尾款未识别到具体付款期限" if tail_display is None else f"尾款{tail_display}")
    if party == PARTY_BUYER:
        parts.append("甲方视角：程序只提取事实，不套用乙方账期阈值，等级由模型判断")
    else:
        parts.append(f"规则判定{risk_level}")

    return {
        "risk_level": risk_level,
        "party": party,
        "rule_note": "，".join(parts) + "。",
        "prepay_applicable": not prepay_not_applicable,
        "prepay_days": prepay_days,
        "tail_days": tail_days,
        "prepay_display": prepay_display,
        "tail_display": tail_display,
        "acceptance_status": acceptance,
    }


def _context_priority(block: dict[str, Any]) -> int:
    text = _norm(block.get("title", "")) + _norm(block.get("text", ""))
    if any(word in text for word in ("验收", "交付", "签收")):
        return 0
    if any(word in text for word in ("违约", "逾期", "责任")):
        return 1
    if any(word in text for word in ("付款", "预付款", "尾款", "质保金", "发票")):
        return 2
    return 3


def select_context_blocks(main_block: dict[str, Any], all_blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    candidates = []
    for block in all_blocks:
        if id(block) == id(main_block):
            continue
        text = _norm(block.get("title", "")) + _norm(block.get("text", ""))
        if not any(word in text for word in CONTEXT_KEYWORDS):
            continue
        candidates.append(block)

    candidates.sort(key=_context_priority)

    selected = []
    total_chars = 0
    for block in candidates:
        content = _norm(block.get("title", "")) + "\n" + _norm(block.get("text", ""))
        if len(selected) >= MAX_CONTEXT_BLOCKS:
            break
        if total_chars + len(content) > MAX_CONTEXT_CHARS:
            continue
        selected.append(block)
        total_chars += len(content)
    return selected


def _build_user_prompt(
    main_block: dict[str, Any],
    context_blocks: list[dict[str, Any]],
    party: str = PARTY_SELLER,
) -> str:
    context_parts = []
    for block in context_blocks:
        context_parts.append(f"{_norm(block.get('title', ''))}\n{_norm(block.get('text', ''))}")

    context_text = "\n\n".join(context_parts) if context_parts else "（无）"
    return f"""【我方身份】{party_label(party)}

【主条款】
{_norm(main_block.get('title', ''))}
{_norm(main_block.get('text', ''))}

【参考条款（仅背景，不得当主条款）】
{context_text}

请只判断主条款的付款风险，按系统要求输出 JSON。"""


def _build_judgement_prompt(
    main_block: dict[str, Any],
    context_blocks: list[dict[str, Any]],
    clause_type: str,
    party: str = PARTY_SELLER,
) -> str:
    """验收、违约两类共用的用户提示：只说审查对象，不预设结论。"""
    context_parts = []
    for block in context_blocks:
        context_parts.append(f"{_norm(block.get('title', ''))}\n{_norm(block.get('text', ''))}")

    context_text = "\n\n".join(context_parts) if context_parts else "（无）"
    return f"""【我方身份】{party_label(party)}

【主条款】
{_norm(main_block.get('title', ''))}
{_norm(main_block.get('text', ''))}

【参考条款（仅背景，不得当主条款）】
{context_text}

请只判断主条款的{clause_type}风险，按系统要求输出 JSON。"""


def _post_chat(payload: dict[str, Any]) -> str:
    api_key = os.environ.get("DASHSCOPE_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("未设置 DASHSCOPE_API_KEY 环境变量")

    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        API_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")[:300]
        message = f"模型接口 HTTP {exc.code}：{detail}"
        if exc.code in (401, 403, 404):
            raise NonRetryableModelError(message) from exc
        raise RuntimeError(message) from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"模型接口连接失败：{exc.reason}") from exc

    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("模型返回格式异常") from exc


def _call_model(messages: list[dict[str, str]]) -> str:
    payload = {
        "model": MODEL,
        "messages": messages,
        "temperature": 0,
        "max_tokens": 4096,
        "enable_thinking": False,
    }
    return _post_chat(payload)


def _parse_json_object(raw: str) -> dict[str, Any]:
    text = str(raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)

    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("模型没有返回 JSON 对象")

    data = json.loads(text[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("模型返回的不是 JSON 对象")
    return data


def _normalize_model_output(
    data: dict[str, Any],
    clause_type: str = CLAUSE_PAYMENT,
) -> dict[str, Any]:
    aliases = {
        "高": "高风险", "高风险": "高风险",
        "中": "可谈点", "中风险": "可谈点", "可谈点": "可谈点",
        "低": "无风险", "低风险": "无风险", "无风险": "无风险",
        "需人工确认": "需人工确认", "人工确认": "需人工确认",
    }
    level = aliases.get(_norm(data.get("risk_level", "")), "需人工确认")

    result = {
        "clause_type": clause_type,
        "risk_level": level,
        "risk_title": _norm(data.get("risk_title", "")) or f"{clause_type}条款风险",
        "reason": _norm(data.get("reason", "")),
        "suggestion": _norm(data.get("suggestion", "")),
        "replacement_text": str(data.get("replacement_text", "") or "").strip(),
        "fallback_plan": str(data.get("fallback_plan", "") or "").strip(),
    }
    if not result["reason"]:
        raise ValueError("模型没有给出判断依据 reason")
    return result


def _audit_model_text(
    model_data: dict[str, Any],
    main_block: dict[str, Any],
    context_blocks: list[dict[str, Any]],
    clause_type: str = CLAUSE_PAYMENT,
    party: str = PARTY_SELLER,
) -> list[str]:
    """检查模型文本里有没有编造原文比例，或把付款方/收款方写反。"""
    party = normalize_party(party)
    source = _norm(main_block.get("title", "")) + _norm(main_block.get("text", ""))
    for block in context_blocks:
        source += _norm(block.get("title", "")) + _norm(block.get("text", ""))
    source_compact = re.sub(r"\s+", "", source)

    warnings: list[str] = []
    seen: set[str] = set()

    def add(message: str) -> None:
        if message not in seen:
            seen.add(message)
            warnings.append(message)

    baseline_pattern = re.compile(
        r"(?:从|由)\s*(?:每日)?\s*"
        r"((?:万分之|百分之)[一二三四五六七八九十0-9]+|\d+(?:\.\d+)?%|\d+\s*个?\s*(?:工作日|日|天)|\d+\s*元)"
        r"\s*(?:提高|提升|调整|缩短|延长|改)至"
    )
    perspective_pattern = re.compile(
        r"我方\s*(?:同意|应|需|将|须|负责)?\s*(?:在[^。；]{0,20}?)?(?:支付|付清|付款)"
    )

    fields = (
        ("suggestion", "建议"),
        ("replacement_text", "替换文本"),
        ("fallback_plan", "退让方案"),
    )
    for field, label in fields:
        text = str(model_data.get(field, "") or "")
        if not text:
            continue

        for baseline in baseline_pattern.findall(text):
            if re.sub(r"\s+", "", baseline) not in source_compact:
                add(f"{label}写成“从{baseline}提高/调整至……”，但原文没有“{baseline}”，属于编造原有条款。")

        for original_term in re.findall(r"原为\s*(\d+\s*个?\s*(?:工作日|日|天))", text):
            if re.sub(r"\s+", "", original_term) not in source_compact:
                add(f"{label}声称“原为{original_term}”，但原文没有这个期限。")

        if clause_type == CLAUSE_PAYMENT and party == PARTY_SELLER and perspective_pattern.search(text):
            add(f"{label}把我方写成付款方；我方是乙方供方，尾款应由甲方支付给我方。")

        if clause_type == CLAUSE_PAYMENT and party == PARTY_BUYER and re.search(
            r"我方\s*(?:收取|收回|收到|应收|代收)[^。；]{0,12}(?:尾款|货款|价款|款项|金额)", text
        ):
            add(f"{label}把我方写成收款方；我方是甲方采购方，尾款应由我方支付给乙方。")

        if re.search(
            r"(?:送达|送至|交付至|运至)\s*乙方\s*(?:指定)?(?:地点|地址|仓库|工厂)",
            text,
        ):
            if party == PARTY_BUYER:
                add(f"{label}把交货地点写成“乙方指定地点”；我方是甲方采购方，货物应送达我方指定地点。")
            else:
                add(f"{label}把交货地点写成“乙方指定地点”；我方是乙方供方，货物应送达甲方指定地点。")

        for problem in _percent_base_problems(text):
            add(f"{label}{problem}")

        for problem in _penalty_ratio_problems(text, source_compact):
            add(f"{label}{problem}")

        for problem in _clause_ref_problems(text, source):
            add(f"{label}{problem}")

        for term in re.findall(
            r"(?:保留|沿用|维持|已有|原条款?|原合同)[^。；]{0,15}"
            r"((?:每日)?(?:万分之|百分之)[一二三四五六七八九十0-9]+|\d+(?:\.\d+)?%|\d+\s*元)",
            text,
        ):
            if re.sub(r"\s+", "", term) not in source_compact:
                add(f"{label}声称要“保留/沿用{term}”，但原文没有这个比例或金额，属于编造原有条款。")

    model_text = "".join(
        str(model_data.get(field, "") or "")
        for field in ("risk_title", "reason", "suggestion", "replacement_text", "fallback_plan")
    )
    for name in dict.fromkeys(re.findall(r"《([^》]{1,40})》", model_text)):
        if re.sub(r"\s+", "", name) not in source_compact:
            add(f"模型引用了原文不存在的文件名《{name}》，请确认是否为建议新增。")

    risk_title = str(model_data.get("risk_title", "") or "")
    if (
        clause_type == CLAUSE_PAYMENT
        and re.search(r"预付款.{0,8}起算点模糊", risk_title)
        and "合同签订后" in source
    ):
        if not re.search(r"签订后\s*\d+", source):
            add("风险标题把“预付款未约定支付期限”写成“起算点模糊”；合同签订后是明确事件，缺的是期限。")

    return warnings


def _has_acceptance_fix(text: str) -> bool:
    """判断文本是否真的处理了验收起算点，而不是只改付款天数。"""
    text = _norm(text)
    patterns = (
        r"(?:送达|交付|到货)[^。；]{0,20}后\s*\d+\s*个?\s*(?:工作日|日|天).{0,30}(?:验收|异议)",
        r"(?:送达|交付|到货)后\s*\d+\s*个?\s*(?:工作日|日|天).{0,30}(?:验收|异议)",
        r"验收(?:期限|期).{0,15}\d+\s*个?\s*(?:工作日|日|天)",
        r"逾期.{0,30}(?:未提出|未提出书面异议).{0,20}视为.{0,10}(?:验收)?合格",
        r"\d+\s*个?\s*(?:工作日|日|天)内.{0,30}(?:未提出|未提出书面异议).{0,20}视为.{0,10}(?:验收)?合格",
        r"未提出书面异议.{0,20}视为.{0,10}(?:验收)?合格",
    )
    return any(re.search(pattern, text) for pattern in patterns)


def _extract_acceptance_days(text: str, default: int = 10) -> int:
    text = _norm(text)
    patterns = (
        r"(?:送达|交付|到货)[^。；]{0,20}?(\d+)\s*个?\s*(?:工作日|日|天).{0,20}?验收",
        r"验收(?:期限|期)[^。；]{0,10}?(\d+)\s*个?\s*(?:工作日|日|天)",
        r"(\d+)\s*个?\s*(?:工作日|日|天)内.{0,20}?(?:完成)?验收",
    )
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return int(match.group(1))
    return default


def _percent_base_problems(text: str) -> list[str]:
    """逐个百分比检查基数，返回每一条有问题的写法。"""
    text = _norm(text)
    has_global_base = bool(
        re.search(
            r"(?:上述)?(?:百分比|比例).{0,12}(?:均|都)?以合同总价(?:为|作为)?基数",
            text,
        )
    )

    problems: list[str] = []
    for match in re.finditer(r"(\d+(?:\.\d+)?)%", text):
        pct = match.group(1)
        around = text[max(0, match.start() - 20): match.end() + 16]
        if re.search(r"增值税|税率|发票", around):
            continue

        ambiguous = text[max(0, match.start() - 4): match.end() + 6]
        if re.search(rf"剩余\s*{re.escape(pct)}%\s*的?尾款", ambiguous):
            problems.append(
                f"把尾款写成“剩余{pct}%的尾款”，基数不清；应写成“合同总价的{pct}%”。"
            )
            continue

        if has_global_base:
            continue

        if not re.search(
            r"合同总价|合同总额|总价|未付金额|未付|价款|尾款|逾期金额|逾期款项|未交付部分",
            around,
        ):
            problems.append(
                f"里的百分比“{pct}%”没有写明基数；必须写清是合同总价、未付金额还是剩余尾款。"
            )
    return problems


GENERIC_TITLES = {
    "付款条款风险",
    "付款风险",
    "合同风险",
    "付款条款问题",
    "付款风险条款",
}


def _rule_title(rules: dict[str, Any], main_text: str) -> str:
    """根据程序规则提取的事实生成确定性风险标题。"""
    parts: list[str] = []

    if rules.get("prepay_applicable", True) and rules["prepay_days"] is None and ("预付" in main_text or "首付" in main_text):
        parts.append("预付款未约定支付期限")

    acceptance = rules.get("acceptance_status")
    if acceptance == "模糊":
        parts.append("验收起算点模糊导致尾款支付时间不确定")
    elif acceptance == "缺失":
        parts.append("验收期限缺失")

    tail_days = rules.get("tail_days")
    if tail_days is not None and tail_days > 60:
        parts.append("尾款账期超过60日")
    elif tail_days is not None and 31 <= tail_days <= 60:
        parts.append("尾款账期超过30日")

    return "且".join(parts)


def _title_matches_rules(title: str, rules: dict[str, Any], main_text: str) -> bool:
    """检查模型标题是否覆盖规则事实对应的关键词。"""
    title = _norm(title)
    if not title or title in GENERIC_TITLES:
        return False

    expected_keywords: list[str] = []
    if rules.get("prepay_applicable", True) and rules["prepay_days"] is None and ("预付" in main_text or "首付" in main_text):
        expected_keywords.append("预付款")
    if rules.get("acceptance_status") in ("模糊", "缺失"):
        expected_keywords.append("验收")
    tail_days = rules.get("tail_days")
    if tail_days is not None and tail_days > 30:
        expected_keywords.append("尾款")

    return all(keyword in title for keyword in expected_keywords)


PENALTY_CONTEXT_RE = re.compile(r"违约金|逾期付款|逾期交货|逾期|违约|赔偿|罚息")
PENALTY_RATIO_RE = re.compile(
    r"(?:每日)?(?:万分之[一二三四五六七八九十0-9]+|百分之[一二三四五六七八九十0-9]+|\d+(?:\.\d+)?%)"
)
PENALTY_TERM_RE = re.compile(r"违约金|赔偿|罚息|逾期付款|逾期交货")
PENALTY_PAYMENT_WORD_RE = re.compile(r"预付款|预付比例|尾款|付款比例|收款比例|保函|担保|保证金")
CLAUSE_SPLIT_RE = re.compile(r"[，。；：,;:!！?？\n]")
CLAUSE_REF_RE = re.compile(r"第[一二三四五六七八九十百\d]+条")


def _penalty_ratio_problems(text: str, source_compact: str) -> list[str]:
    """按子句检查：只有“违约金/赔偿/罚息/逾期付款/逾期交货”所在子句里、
    原文没有的比例，才算“AI 新拟违约金比例”。预付款、尾款、保函等付款安排里的百分比不算。"""
    text = _norm(text)
    if not PENALTY_CONTEXT_RE.search(text):
        return []

    problems: list[str] = []
    flagged: set[str] = set()
    for clause in CLAUSE_SPLIT_RE.split(text):
        if not PENALTY_TERM_RE.search(clause):
            continue
        for match in PENALTY_RATIO_RE.finditer(clause):
            term = re.sub(r"\s+", "", match.group(0))
            # 「每日万分之三」与原文「按…万分之三」是同一比例，比对时去掉「每日」前缀。
            ratio = re.sub(r"^每日", "", term)
            if not term or ratio in source_compact or term in flagged:
                continue
            if "%" in term and PENALTY_PAYMENT_WORD_RE.search(clause):
                continue
            flagged.add(term)
            problems.append(
                f"提出了原文没有的违约金/赔偿比例“{term}”；MVP 不允许 AI 拟定具体违约金比例，需人工核对。"
            )
    return problems


def _clause_body(source: str, ref: str) -> str:
    """从原文里截取“第X条”到下一条之间的正文。"""
    start = source.find(ref)
    if start == -1:
        return ""
    rest = source[start + len(ref):]
    following = CLAUSE_REF_RE.search(rest)
    return rest[: following.start()] if following else rest


def _clause_ref_problems(text: str, source: str) -> list[str]:
    """检查“第X条”引用：条号必须存在；被当作违约金依据引用的条款，必须真的约定了违约金标准。"""
    problems: list[str] = []
    for ref in dict.fromkeys(CLAUSE_REF_RE.findall(text)):
        if ref not in source:
            problems.append(f"引用了原文不存在的“{ref}”，需人工核对。")
            continue
        if re.search(re.escape(ref) + r"[^。；]{0,12}(?:违约金|赔偿|罚息)", text):
            body = _clause_body(source, ref)
            if not re.search(r"违约金|万分之|百分之|赔偿|罚息|\d+%", body):
                problems.append(
                    f"把“{ref}”当作违约金依据引用，但该条没有约定具体违约金标准，需人工核对。"
                )
    return problems


def _acceptance_clause_ref(
    main_block: dict[str, Any],
    context_blocks: list[dict[str, Any]],
) -> str:
    """找出验收条款的真实条号，避免程序补全写死“第六条”。"""
    for block in [main_block, *context_blocks]:
        title = _norm(block.get("title", ""))
        if "验收" not in title:
            continue
        match = CLAUSE_REF_RE.search(title)
        if match:
            return match.group(0)
    return ""


def _complete_model_text(
    model_data: dict[str, Any],
    main_block: dict[str, Any],
    context_blocks: list[dict[str, Any]],
    rules: dict[str, Any],
    party: str = PARTY_SELLER,
) -> tuple[dict[str, Any], list[str]]:
    """对模型草稿做确定性的闭环补全，所有补全都在 program_notes 中说明。

    程序补全规则是按乙方视角验证的；甲方视角只兜底空标题，不套用乙方阈值。
    """
    party = normalize_party(party)
    result = dict(model_data)
    notes: list[str] = []
    main_text = _norm(main_block.get("text", ""))

    if party == PARTY_BUYER:
        title = str(result.get("risk_title", "") or "")
        if not title or title in GENERIC_TITLES:
            result["risk_title"] = "付款条款需结合甲方立场复核"
            notes.append("标题由程序兜底生成。")
        return result, notes

    rule_title = _rule_title(rules, main_text)
    if rule_title:
        title = str(result.get("risk_title", "") or "")
        if not _title_matches_rules(title, rules, main_text):
            result["risk_title"] = rule_title
            notes.append("风险标题由程序规则事实生成。")
    elif rules["risk_level"] == "无风险":
        title = str(result.get("risk_title", "") or "")
        if not title or title in GENERIC_TITLES:
            result["risk_title"] = "付款期限与验收起算点明确"
            notes.append("无风险时标题由程序规则事实生成。")

    if rules.get("prepay_applicable", True) and rules["prepay_days"] is None and ("预付" in main_text or "首付" in main_text):
        reason = str(result.get("reason", "") or "")
        if not re.search(r"(?:预付|首付).{0,40}(?:未|没有|缺少|缺|无)", reason):
            result["reason"] = (
                reason.rstrip("。")
                + "。另：主条款预付款仅约定在合同签订后支付，未明确具体天数或日期，预付款支付期限缺失。"
            )
            notes.append("原因中补充了“预付款未约定支付期限”这一高风险依据。")

    if rules["acceptance_status"] in ("模糊", "缺失"):
        days = _extract_acceptance_days(
            str(result.get("replacement_text", "") or "") + " " + str(result.get("suggestion", "") or ""),
            default=10,
        )
        replacement = str(result.get("replacement_text", "") or "")
        fallback = str(result.get("fallback_plan", "") or "")

        acceptance_ref = _acceptance_clause_ref(main_block, context_blocks)
        acceptance_target = (
            f"将{acceptance_ref}修改为：" if acceptance_ref else "补充验收期限条款："
        )
        if replacement and not _has_acceptance_fix(replacement):
            result["replacement_text"] = (
                replacement.rstrip()
                + f"\n\n【程序补充】{acceptance_target}甲方应在货物送达后{days}个工作日内完成验收；"
                "逾期未提出书面异议，视为验收合格。"
            )
            notes.append(f"替换文本中补充了验收截止{days}个工作日及逾期视为合格。")

        if fallback and not _has_acceptance_fix(fallback):
            result["fallback_plan"] = (
                fallback.rstrip()
                + f" 同时要求：验收期限最长不超过货物送达后{days}个工作日，"
                "逾期未提出书面异议，视为验收合格。"
            )
            notes.append(f"退让方案中补充了验收期限{days}个工作日及逾期视为合格。")

    return result, notes


def review_payment_clause(
    main_block: dict[str, Any],
    all_blocks: list[dict[str, Any]],
    max_retries: int = 3,
    party: str = PARTY_SELLER,
) -> dict[str, Any]:
    """审查一条付款条款，返回可直接展示的结果。"""
    party = normalize_party(party)
    rules = apply_payment_rules(main_block, all_blocks, party)
    context_blocks = select_context_blocks(main_block, all_blocks)

    model_data = None
    last_error = None
    if not os.environ.get("DASHSCOPE_API_KEY", "").strip():
        last_error = "未设置 DASHSCOPE_API_KEY 环境变量"
    else:
        for attempt in range(max_retries):
            try:
                raw = _call_model([
                    {"role": "system", "content": _payment_system_prompt(party)},
                    {
                        "role": "user",
                        "content": _build_user_prompt(main_block, context_blocks, party),
                    },
                ])
                model_data = _normalize_model_output(_parse_json_object(raw))
                break
            except NonRetryableModelError as exc:
                last_error = exc
                break
            except Exception as exc:  # noqa: BLE001 - 对外统一转人工确认
                last_error = exc
                if attempt < max_retries - 1:
                    time.sleep(2 * (attempt + 1))

    base = {
        "location": _norm(main_block.get("title", "")) or "付款条款",
        "original_text": str(main_block.get("text", "") or "").strip(),
        "clause_type": CLAUSE_PAYMENT,
        "party": party,
        "rule_note": rules["rule_note"],
        "prepay_applicable": rules.get("prepay_applicable", True),
        "prepay_days": rules["prepay_days"],
        "tail_days": rules["tail_days"],
        "acceptance_status": rules["acceptance_status"],
        "context_titles": [_norm(block.get("title", "")) for block in context_blocks],
    }

    if model_data is not None:
        model_data, program_notes = _complete_model_text(
            model_data,
            main_block,
            context_blocks,
            rules,
            party,
        )
        text_warnings = _audit_model_text(
            model_data, main_block, context_blocks, party=party
        )
        if party == PARTY_SELLER and rules["tail_days"] is not None and rules["tail_days"] > 60:
            tail_label = rules.get("tail_display") or f"{rules['tail_days']}日"
            suggestion = str(model_data.get("suggestion", "") or "")
            target_numbers = [
                int(number)
                for number in re.findall(r"(\d+)\s*个?\s*(?:工作日|日|天)", suggestion)
            ]
            if not target_numbers:
                text_warnings.append(
                    f"尾款账期{tail_label}已判高风险，建议里没有给出30日以内的目标。"
                )
            elif max(target_numbers) > 30:
                text_warnings.append(
                    f"建议里出现{max(target_numbers)}日，超过30日；尾款{tail_label}判高风险时，目标应缩到30日内。"
                )

            fallback = str(model_data.get("fallback_plan", "") or "")
            if re.search(r"(?:坚持|接受|同意|若对方坚持)[^。；]{0,12}90\s*个?\s*(?:日|天)", fallback):
                if not re.search(
                    r"预付.{0,30}(?:提高|提升|至|不低于)|保函|担保|保证金|抵押|上限.{0,10}60\s*个?\s*(?:日|天)",
                    fallback,
                ):
                    text_warnings.append(
                        "退让方案接受90日账期，但没有预付款提高、保函/担保或60日绝对上限等对价，交换不对等。"
                    )

        if party == PARTY_SELLER and rules["acceptance_status"] in ("模糊", "缺失"):
            replacement = str(model_data.get("replacement_text", "") or "")
            fallback = str(model_data.get("fallback_plan", "") or "")
            if replacement and not _has_acceptance_fix(replacement):
                text_warnings.append(
                    "替换文本只改了付款天数，没有处理验收期限模糊；必须加入验收截止天数或逾期视为验收合格，否则付款起算点仍可被拖延。"
                )
            if fallback and not _has_acceptance_fix(fallback):
                text_warnings.append(
                    "退让方案没有处理验收期限模糊；只谈尾款天数，验收仍可被无限拖延。"
                )

        main_text = _norm(main_block.get("text", ""))
        if party == PARTY_SELLER and rules.get("prepay_applicable", True) and rules["prepay_days"] is None and ("预付" in main_text or "首付" in main_text):
            reason = str(model_data.get("reason", "") or "")
            if not re.search(r"(?:预付|首付).{0,40}(?:未|没有|缺少|缺|无)", reason):
                text_warnings.append(
                    "主条款预付款没有支付期限，但原因没有说明这一点；高风险依据不完整。"
                )

        if text_warnings:
            base["text_warnings"] = text_warnings
        if program_notes:
            base["program_notes"] = program_notes

    if model_data is None:
        if party == PARTY_BUYER:
            level = "需人工确认"
            suggestion = "请人工复核预付款比例、付款节点与验收安排是否对我方（甲方）不利。"
        else:
            level = "高风险" if rules["risk_level"] == "高风险" else "需人工确认"
            suggestion = "请人工复核付款期限、验收起算点和尾款账期。"
        base.update({
            "risk_level": level,
            "risk_title": "AI 审查失败，需人工复核",
            "reason": "AI 服务暂时不可用，该条款已转人工确认。如反复出现，请联系管理员检查服务配置。",
            "suggestion": suggestion,
            "replacement_text": "",
            "fallback_plan": "",
            "ai_error": str(last_error),
        })
        return base

    if party == PARTY_BUYER:
        final_level = model_data["risk_level"]
        if final_level == "无风险" and rules["acceptance_status"] in ("模糊", "缺失"):
            final_level = "需人工确认"
            base["conflict_note"] = "模型判无风险，但验收期限模糊或缺失，按保守原则转人工确认。"
    else:
        final_level = rules["risk_level"]
        if final_level == "无风险" and model_data["risk_level"] == "高风险":
            final_level = "需人工确认"
            base["conflict_note"] = "模型提示高风险，程序规则判无风险，按保守原则转人工确认。"

    base.update(model_data)
    base["risk_level"] = final_level
    if final_level != model_data["risk_level"]:
        base["model_risk_level"] = model_data["risk_level"]
    return base


def _observation_note(
    clause_type: str,
    main_block: dict[str, Any],
    all_blocks: list[dict[str, Any]],
) -> str:
    """给验收、违约条款提供程序事实，只陈述观察结果，不定风险等级。"""
    if clause_type == CLAUSE_ACCEPTANCE:
        status = _acceptance_status(all_blocks, main_block)
        return f"程序观察：主条款验收期限{status}；本类型不由程序定级，风险等级来自模型判断。"

    text = _norm(main_block.get("text", ""))
    ratios = list(
        dict.fromkeys(
            re.findall(
                r"(?:每日)?(?:万分之[一二三四五六七八九十0-9]+|百分之[一二三四五六七八九十0-9]+|\d+(?:\.\d+)?%)",
                text,
            )
        )
    )
    if ratios:
        note = "程序观察：原文出现违约金比例" + "、".join(ratios)
    elif re.search(r"违约|赔偿|罚息|逾期|责任", text):
        note = "程序观察：原文提到违约/逾期/责任，但没有具体违约金比例或金额"
    else:
        note = "程序观察：主条款没有出现“违约/赔偿”等后果表述"
    return note + "；本类型不由程序定级，风险等级来自模型判断。"


def _review_judgement_clause(
    main_block: dict[str, Any],
    all_blocks: list[dict[str, Any]],
    clause_type: str,
    max_retries: int = 3,
    party: str = PARTY_SELLER,
) -> dict[str, Any]:
    """验收、违约：模型判断风险等级，失败或信息不足转人工确认。"""
    if clause_type not in (CLAUSE_ACCEPTANCE, CLAUSE_BREACH):
        raise ValueError(f"不支持由模型直接判断的条款类型：{clause_type}")
    party = normalize_party(party)

    context_blocks = select_context_blocks(main_block, all_blocks)
    model_data = None
    last_error = None

    if not os.environ.get("DASHSCOPE_API_KEY", "").strip():
        last_error = "未设置 DASHSCOPE_API_KEY 环境变量"
    else:
        for attempt in range(max_retries):
            try:
                raw = _call_model([
                    {"role": "system", "content": _system_prompt(clause_type, party)},
                    {
                        "role": "user",
                        "content": _build_judgement_prompt(
                            main_block, context_blocks, clause_type, party
                        ),
                    },
                ])
                model_data = _normalize_model_output(_parse_json_object(raw), clause_type)
                break
            except NonRetryableModelError as exc:
                last_error = exc
                break
            except Exception as exc:  # noqa: BLE001 - 对外统一转人工确认
                last_error = exc
                if attempt < max_retries - 1:
                    time.sleep(2 * (attempt + 1))

    acceptance_status = (
        _acceptance_status(all_blocks, main_block)
        if clause_type == CLAUSE_ACCEPTANCE
        else "未判断"
    )
    base = {
        "location": _norm(main_block.get("title", "")) or f"{clause_type}条款",
        "original_text": str(main_block.get("text", "") or "").strip(),
        "clause_type": clause_type,
        "party": party,
        "rule_note": _observation_note(clause_type, main_block, all_blocks),
        "acceptance_status": acceptance_status,
        "context_titles": [_norm(item.get("title", "")) for item in context_blocks],
    }

    if model_data is None:
        base.update({
            "risk_level": "需人工确认",
            "risk_title": "AI 审查失败，需人工复核",
            "reason": "AI 服务暂时不可用，该条款已转人工确认。如反复出现，请联系管理员检查服务配置。",
            "suggestion": f"请人工复核{clause_type}条款的原文和可执行性。",
            "replacement_text": "",
            "fallback_plan": "",
            "ai_error": str(last_error),
        })
        return base

    if (
        clause_type == CLAUSE_ACCEPTANCE
        and acceptance_status in ("模糊", "缺失")
        and model_data["risk_level"] == "无风险"
    ):
        base["model_risk_level"] = "无风险"
        base["conflict_note"] = (
            f"程序观察到验收期限{acceptance_status}，模型却判无风险，按保守原则转人工确认。"
        )
        model_data["risk_level"] = "需人工确认"

    text_warnings = _audit_model_text(
        model_data, main_block, context_blocks, clause_type, party
    )
    if text_warnings:
        base["text_warnings"] = text_warnings

    base.update(model_data)
    return base


def merge_clause_blocks(
    all_blocks: list[dict[str, Any]], clause_type: str
) -> dict[str, Any] | None:
    """把同一类型的多条条款合并成一个审查对象。

    验收常被拆成“交货验收”和“验收期限”两条，违约常被拆成“逾期付款”
    和“违约责任”两条。逐条送审会让模型把另一条已写的期限/责任当成缺失，
    因此验收、违约必须先合并，再交给模型做合同级判断。
    """
    typed = [
        block for block in all_blocks if clause_type in classify_clause_types(block)
    ]
    if not typed:
        return None
    if len(typed) == 1:
        return typed[0]

    titles: list[str] = []
    texts: list[str] = []
    for block in typed:
        title = _norm(block.get("title", ""))
        if title and title not in titles:
            titles.append(title)
        text = str(block.get("text", "") or "").strip()
        if text:
            texts.append(text)
    return {
        "title": "；".join(titles),
        "text": "\n".join(texts),
        "merged_from": titles,
    }


def review_clause(
    main_block: dict[str, Any],
    all_blocks: list[dict[str, Any]],
    clause_type: str | None = None,
    max_retries: int = 3,
    party: str = PARTY_SELLER,
) -> dict[str, Any]:
    """统一的条款审查入口：付款走程序规则优先，验收与违约走模型判断。"""
    if clause_type is None:
        clause_type = classify_clause(main_block)
    if clause_type == CLAUSE_PAYMENT:
        return review_payment_clause(main_block, all_blocks, max_retries, party)
    if clause_type in (CLAUSE_ACCEPTANCE, CLAUSE_BREACH):
        merged = merge_clause_blocks(all_blocks, clause_type)
        return _review_judgement_clause(
            merged or main_block, all_blocks, clause_type, max_retries, party
        )
    raise ValueError("只能审查付款、验收、违约三类条款")
