"""LexGuard AI 三项机械核对：金额大小写、主体名称、含税税率。

设计原则：
1. 只核对文字和数字的一致性，不判断法律风险，不判断税率是否适用。
2. 找不到信息时如实说明“缺什么”，不能笼统写“未确认”。
   例如合同只写了小写金额、没写大写金额，结论是“缺大写金额，无法互相校验”，
   而不是“金额未确认”。
3. 不做任何“可以签署”的暗示。

2026-11-25 修订：
- 金额：大写和小写不再要求出现在同一条款；支持没有 ¥ 符号的“123,000元”写法；
  大写支持拾佰仟万亿与元整，缺一侧时明确说缺哪一侧。
- 主体：签章处支持“甲方（盖章）”“甲方（公章）”“甲方（签章）”“甲方：”等写法，
  也能识别跨行的签章块。
- 税率：支持“开具13%增值税专用发票”这类没有“含税”二字的写法，
  按增值税专用发票口径推断为含税，并在结果里注明推断依据。
"""

from __future__ import annotations

import re
import sys

from parse import load_docx, split_clauses


CN_DIGITS = {
    "零": 0, "〇": 0,
    "壹": 1, "贰": 2, "貳": 2, "叁": 3, "叄": 3,
    "肆": 4, "伍": 5, "陆": 6, "陸": 6,
    "柒": 7, "捌": 8, "玖": 9,
}
CN_SMALL_UNITS = {"拾": 10, "佰": 100, "仟": 1000}
CN_BIG_UNITS = {"万": 10000, "亿": 100000000}
CN_AMOUNT_CHARS = "零〇壹贰貳叁叄肆伍陆陸柒捌玖拾佰仟万亿元圆整正角分"


def _chinese_integer_to_number(text: str) -> int:
    """把中文大写整数部分转成数字，例如：壹拾贰万叁仟 -> 123000。"""
    total = 0
    section = 0
    number = 0

    for char in text:
        if char in CN_DIGITS:
            number = CN_DIGITS[char]
        elif char in CN_SMALL_UNITS:
            if number == 0:
                number = 1
            section += number * CN_SMALL_UNITS[char]
            number = 0
        elif char in CN_BIG_UNITS:
            section += number
            if section == 0:
                section = 1
            total += section * CN_BIG_UNITS[char]
            section = 0
            number = 0
        else:
            raise ValueError(f"暂不支持的大写金额字符：{char}")

    return total + section + number


def _chinese_fraction_to_number(text: str) -> float:
    """把大写金额的角、分部分转成小数，例如：柒角捌分 -> 0.78。"""
    jiao = 0
    fen = 0
    number = 0

    for char in text:
        if char in CN_DIGITS:
            number = CN_DIGITS[char]
        elif char == "角":
            jiao = number
            number = 0
        elif char == "分":
            fen = number
            number = 0
        elif char in ("整", "正"):
            continue
        else:
            raise ValueError(f"暂不支持的大写金额字符：{char}")

    return jiao * 0.1 + fen * 0.01


def chinese_amount_to_number(text: str) -> float:
    """把中文大写金额转成数字，例如：壹拾贰万叁仟元整 -> 123000，伍元柒角捌分 -> 5.78。"""
    raw = re.sub(r"人民币|\s", "", str(text or ""))
    if any(char in raw for char in ("角", "分")) and not any(char in raw for char in ("元", "圆")):
        integer_text, fraction_text = "", raw
    elif "元" in raw or "圆" in raw:
        integer_text, fraction_text = re.split(r"[元圆]", raw, maxsplit=1)
    else:
        integer_text, fraction_text = raw, ""

    integer_text = integer_text.replace("整", "").replace("正", "")
    value = _chinese_integer_to_number(integer_text) if integer_text else 0
    if fraction_text:
        value += _chinese_fraction_to_number(fraction_text)
    return float(value)


def _full_text(blocks: list[dict]) -> str:
    return "\n".join(
        f"{block.get('title', '')}\n{block.get('text', '')}" for block in blocks
    )


# 合同总价常见的表述；取金额时优先看含这些词的条款，避免先取到违约金、质保金等分项金额。
TOTAL_AMOUNT_WORDS = ("总价", "总金额", "合同金额", "合同价款", "价税合计")


def _amount_text(blocks: list[dict]) -> str:
    """优先返回写明合同总价/总金额的条款文本；都没有时才回退到全文。"""
    preferred = []
    for block in blocks:
        haystack = f"{block.get('title', '')}\n{block.get('text', '')}"
        if any(word in haystack for word in TOTAL_AMOUNT_WORDS):
            preferred.append(haystack)
    return "\n".join(preferred) if preferred else _full_text(blocks)


def _find_all_upper_amounts(text: str) -> list[tuple[str, float | None, str, int]]:
    """返回全部大写金额（原文、数值、错误说明、位置），供大小写配对使用。"""
    patterns = (
        re.compile(rf"人民币\s*(?:[（(]?\s*大写\s*[）)]?\s*[：:]?)?\s*([{CN_AMOUNT_CHARS}]+)"),
        re.compile(rf"[（(]?\s*大写\s*[）)]?\s*[：:]?\s*([{CN_AMOUNT_CHARS}]+)"),
    )
    found: list[tuple[str, float | None, str, int]] = []
    seen: set[tuple[int, str]] = set()
    for pattern in patterns:
        for match in pattern.finditer(text):
            raw = re.sub(r"\s", "", match.group(1))
            if not re.search(r"万|仟|佰|拾|元|圆", raw):
                continue
            key = (match.start(1), raw)
            if key in seen:
                continue
            seen.add(key)
            try:
                value, error = chinese_amount_to_number(raw), ""
            except ValueError as exc:
                value, error = None, str(exc)
            found.append((raw, value, error, match.start(1)))
    found.sort(key=lambda item: item[3])
    return found


def _find_upper_amount(text: str) -> tuple[str, float | None, str]:
    """返回 (大写原文, 转成的数字, 错误说明)。"""
    found = _find_all_upper_amounts(text)
    if not found:
        return "", None, ""
    raw, value, error, _position = found[0]
    return raw, value, error


def _find_all_lower_amounts(text: str) -> list[tuple[str, float, int]]:
    """返回全部小写金额（原文、数值、位置）。"""
    symbol_pattern = re.compile(r"[¥￥]\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)")
    plain_pattern = re.compile(
        r"(?<![0-9,.])([0-9][0-9,]{2,}(?:\.[0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?)\s*元"
    )

    found: list[tuple[str, float, int]] = []
    seen: set[tuple[int, str]] = set()
    for pattern in (symbol_pattern, plain_pattern):
        for match in pattern.finditer(text):
            raw = match.group(1)
            try:
                value = float(raw.replace(",", ""))
            except ValueError:
                continue
            key = (match.start(1), raw)
            if key in seen:
                continue
            seen.add(key)
            found.append((match.group(0).strip(), value, match.start(0)))
    found.sort(key=lambda item: item[2])
    return found


def _find_lower_amount(text: str) -> tuple[str, float | None, str]:
    """优先找带 ¥/￥ 的小写金额；找不到再找“123,000元”这类无货币符号写法。"""
    found = _find_all_lower_amounts(text)
    if not found:
        return "", None, ""
    raw, value, _position = found[0]
    return raw, value, ""


def _amount_has_currency_symbol(raw: str) -> bool:
    return bool(re.search(r"[¥￥]", raw))


TOTAL_CONTEXT_RE = re.compile(r"总价|总金额|合同金额|合同价款|价税合计|总价款")


def _amount_context(text: str, position: int) -> str:
    """取金额前面最近的标签，而不是整段窗口；否则“定金”前面的“合同总价”会污染判断。"""
    return text[max(0, position - 16): position + 4]


def check_amount(blocks: list[dict]) -> dict:
    """核对人民币大写金额与小写金额是否一致。

    合同里常同时出现“合同总价（小写）”和“定金（大写）”。不能拿第一个大写
    去配第一个小写；先找数值相同的配对，并优先选择“总价”语境的那一对。
    如果总价金额缺少对应大写/小写，也要转人工确认，不能拿分项金额冒充一致。
    """
    text = _amount_text(blocks)
    uppers = _find_all_upper_amounts(text)
    lowers = _find_all_lower_amounts(text)
    upper_raw = uppers[0][0] if uppers else ""
    upper_value = uppers[0][1] if uppers else None
    upper_error = uppers[0][2] if uppers else ""
    lower_raw = lowers[0][0] if lowers else ""
    lower_value = lowers[0][1] if lowers else None

    matched_pairs = []
    for upper in uppers:
        if upper[1] is None:
            continue
        for lower in lowers:
            if abs(upper[1] - lower[1]) < 0.001:
                upper_context = _amount_context(text, upper[3])
                lower_context = _amount_context(text, lower[2])
                score = int(bool(TOTAL_CONTEXT_RE.search(upper_context))) + int(
                    bool(TOTAL_CONTEXT_RE.search(lower_context))
                )
                matched_pairs.append((score, upper, lower))
    matched = max(matched_pairs, key=lambda item: item[0]) if matched_pairs else None

    if matched:
        score, upper, lower = matched
        total_lower_without_pair = any(
            TOTAL_CONTEXT_RE.search(_amount_context(text, lower_item[2]))
            and not any(
                abs(upper_item[1] - lower_item[1]) < 0.001
                and TOTAL_CONTEXT_RE.search(_amount_context(text, upper_item[3]))
                for upper_item in uppers
                if upper_item[1] is not None
            )
            for lower_item in lowers
        )
        total_upper_without_pair = any(
            TOTAL_CONTEXT_RE.search(_amount_context(text, upper_item[3]))
            and not any(
                abs(upper_item[1] - lower_item[1]) < 0.001
                and TOTAL_CONTEXT_RE.search(_amount_context(text, lower_item[2]))
                for lower_item in lowers
            )
            for upper_item in uppers
            if upper_item[1] is not None
        )
        if score == 0 and (total_lower_without_pair or total_upper_without_pair):
            return {
                "item": "金额大小写",
                "status": "需人工确认",
                "location": "合同金额条款",
                "detail": (
                    "找到的总价大小写无法互相配对；当前能配对的只有分项金额，"
                    "请人工核对合同总价是否同时写明了大写和小写"
                ),
            }
        return {
            "item": "金额大小写",
            "status": "一致",
            "location": "合同金额条款",
            "detail": (
                f"大写金额：{upper[1]:,.2f} 元；小写金额：{lower[1]:,.2f} 元"
                + ("" if _amount_has_currency_symbol(lower[0]) else "（小写未带 ¥/￥ 符号）")
            ),
        }

    if uppers and lowers and all(upper[1] is not None for upper in uppers):
        if len(uppers) == 1 and len(lowers) == 1:
            return {
                "item": "金额大小写",
                "status": "不一致",
                "location": "合同金额条款",
                "detail": (
                    f"大写金额：{upper_value:,.2f} 元；小写金额：{lower_value:,.2f} 元"
                    + ("" if _amount_has_currency_symbol(lower_raw) else "（小写未带 ¥/￥ 符号）")
                ),
            }
        upper_list = "、".join(f"{item[1]:,.2f}" for item in uppers if item[1] is not None)
        lower_list = "、".join(f"{item[1]:,.2f}" for item in lowers)
        return {
            "item": "金额大小写",
            "status": "需人工确认",
            "location": "合同金额条款",
            "detail": (
                f"找到多组大写金额（{upper_list} 元）和小写金额（{lower_list} 元），"
                "无法确认哪一组是同一笔总价；请人工核对大小写是否对应"
            ),
        }

    if upper_raw and upper_value is None:
        return {
            "item": "金额大小写",
            "status": "需人工确认",
            "location": "合同金额条款",
            "detail": f"大写金额“{upper_raw}”{upper_error}",
        }

    if upper_value is not None and lower_value is None:
        return {
            "item": "金额大小写",
            "status": "需人工确认",
            "location": "合同金额条款",
            "detail": f"找到大写金额 {upper_value:,.2f} 元，但没找到小写金额（¥ 或“元”写法），无法互相校验",
        }

    if lower_value is not None and upper_value is None:
        return {
            "item": "金额大小写",
            "status": "需人工确认",
            "location": "合同金额条款",
            "detail": f"找到小写金额 {lower_value:,.2f} 元，但没找到人民币大写金额，无法互相校验",
        }

    return {
        "item": "金额大小写",
        "status": "信息不全",
        "location": "未定位",
        "detail": "合同里没有找到人民币大写金额，也没有找到小写金额",
    }


# 只认「甲方（委托方）：名称」或「甲方：名称」两种写法；
# 不把「甲方法定代表人签字：张三」这类人名列当成主体名称。
PARTY_LINE_RE = re.compile(
    r"^(甲方|乙方)\s*(?:[（(]([^）)]*)[）)]\s*[：:]?|[：:])\s*(.*)$"
)
SIGNATURE_HINTS = ("盖章", "签章", "公章", "签章处", "代表签字", "签字")


def _clean_party_name(name: str) -> str:
    name = re.split(r"代表签字|签字|盖章|签章|[＿_]{2,}", name)[0]
    name = re.sub(r"（.*?）|\(.*?\)", "", name)
    # 去掉“（盖章）”被拆开后残留的半边括号，避免“公司名（”和“公司名”被判不一致。
    name = re.sub(r"[，,。；;、|＿_－\-\s（）()：:]", "", name)
    return name.strip()


def _party_segments(line: str) -> list[tuple[str, str, str]]:
    """把“甲方：A 乙方：B”这类同一行写双方拆成多段，避免把乙方名称并进甲方。"""
    pieces = re.split(r"(?=(?:甲方|乙方)\s*(?:[（(]|[：:]))", line)
    segments = []
    for piece in pieces:
        match = PARTY_LINE_RE.match(piece.strip())
        if not match:
            continue
        segments.append((match.group(1), match.group(2) or "", match.group(3) or ""))
    return segments


def _looks_like_party_name(line: str) -> bool:
    if not line or len(line) > 80:
        return False
    if PARTY_LINE_RE.match(line):
        return False
    if any(hint in line for hint in SIGNATURE_HINTS):
        return False
    if re.match(r"^第\s*[一二三四五六七八九十百零〇0-9]+\s*条", line):
        return False
    if re.search(r"合同|协议|日期|年\s*月\s*日|签订|盖章|签字", line):
        return False
    return bool(re.search(r"[\u4e00-\u9fffA-Za-z0-9]", line))


def check_party_names(blocks: list[dict]) -> dict:
    """核对合同开头甲乙方名称与签章处名称是否一致。"""
    headers: dict[str, str] = {}
    signatures: dict[str, str] = {}
    pending: dict[str, bool] = {}

    for block in blocks:
        is_sign_block = str(block.get("title", "")).strip() == "签署页"
        for raw_line in str(block.get("text", "") or "").split("\n"):
            line = raw_line.strip().strip("　")
            if not line:
                continue

            segments = _party_segments(line)
            if not segments:
                # “甲方：”独占一行时，名称常写在下一行；在签署页里则视为签章处名称。
                if pending and _looks_like_party_name(line):
                    name = _clean_party_name(line)
                    for party, as_signature in list(pending.items()):
                        if not name:
                            break
                        if as_signature:
                            signatures.setdefault(party, name)
                        else:
                            headers.setdefault(party, name)
                    pending.clear()
                continue

            for party, label, rest in segments:
                name = _clean_party_name(rest)
                label_text = label + rest
                as_signature = is_sign_block or any(
                    hint in label_text for hint in SIGNATURE_HINTS
                )
                if not name:
                    pending[party] = as_signature
                    continue
                pending.pop(party, None)
                if as_signature:
                    signatures.setdefault(party, name)
                elif party not in headers:
                    # 非签章行、首次出现即视为合同开头的甲乙方名称；兼容“甲方（委托方）”“乙方（服务方）”等写法。
                    headers[party] = name

    details = []
    all_same = True
    for party in ("甲方", "乙方"):
        header = headers.get(party)
        signature = signatures.get(party)
        if header and signature:
            same = header == signature
            all_same = all_same and same
            details.append(f"{party}：开头「{header}」；签章处「{signature}」→ {'一致' if same else '不一致'}")
        elif header and not signature:
            all_same = False
            details.append(f"{party}：找到开头名称「{header}」，但没找到签章处名称")
        elif signature and not header:
            all_same = False
            details.append(f"{party}：找到签章处名称「{signature}」，但没找到开头名称")
        else:
            all_same = False
            details.append(f"{party}：开头和签章处都没有找到名称")

    detail = "；".join(details)
    if not all_same:
        detail += "（名称不同也可能是简称或关联公司，请核对是否同一主体后再判断是否为错误）"

    return {
        "item": "主体名称",
        "status": "一致" if all_same else "需人工确认",
        "location": "合同开头及签章处",
        "detail": detail,
    }


TAX_BLOCK_WORDS = ("发票", "税率", "增值税", "含税", "不含税", "价税")
SPECIAL_INVOICE_RE = re.compile(r"增值税\s*专用\s*发票")
INCLUSIVE_RE = re.compile(r"含税|价税合计")
EXCLUSIVE_RE = re.compile(r"不含税|未含税|税额另计|另计税额")


def _find_tax_rate(text: str) -> str | None:
    """只提取明确作为增值税税率的百分比，避免把付款比例（如“合同总价的100%”）误当税率。

    只认两类写法：① 紧邻“税率”二字（税率 6% / 6% 税率 / 税率为 6%）；
    ② 税率直接修饰发票（13%增值税专用发票）。其余百分比一律忽略。
    """
    adjacent = re.search(
        r"税率[^%\d]{0,8}?(\d+(?:\.\d+)?)\s*%|(\d+(?:\.\d+)?)\s*%[^%\d]{0,4}?税率", text
    )
    if adjacent:
        return next(group for group in adjacent.groups() if group is not None) + "%"
    invoice = re.search(r"(\d+(?:\.\d+)?)\s*%\s*(?:的)?\s*增值税(?:专用|普通)?\s*发票", text)
    if invoice:
        return invoice.group(1) + "%"
    return None


def _tax_candidate(block: dict) -> tuple[int, dict] | None:
    """评估单个条款的含税/税率证据，返回 (优先级分数, 结果)；不是候选条款时返回 None。

    分数越高证据越强：含税+税率 > 仅税率 > 仅含税 > 只写“不含税” > 只提到发票。
    """
    text = str(block.get("text", "") or "")
    if not any(word in text for word in TAX_BLOCK_WORDS):
        return None

    rate = _find_tax_rate(text)
    rate_match = rate is not None
    if rate is None:
        rate = "未找到"
    exclusive = bool(EXCLUSIVE_RE.search(text))
    special = bool(SPECIAL_INVOICE_RE.search(text))
    # 只有“含税/价税合计”这类表述才算价格已含税；
    # “含13%增值税专用发票”里的“含”修饰发票，不是价格，不能据此判“已明确”。
    explicit_inclusive = bool(re.search(r"含税|价税合计", text))
    inclusive = bool(INCLUSIVE_RE.search(text))

    def result(status: str, detail: str) -> dict:
        return {
            "item": "含税税率",
            "status": status,
            "location": block.get("title", ""),
            "detail": detail,
        }

    if exclusive:
        return 2, result(
            "需人工确认",
            f"税率 {rate}，但写明不含税或税额另计；是否含税与含税总价需人工确认",
        )

    if special and rate_match:
        if explicit_inclusive:
            return 6, result("已明确", f"已写明开具增值税专用发票且价格含税，税率 {rate}")
        return 5, result(
            "已推断",
            f"已写明开具增值税专用发票，税率 {rate}；"
            "按增值税专用发票口径推断为含税价，建议人工确认",
        )

    if inclusive and rate_match:
        return 6, result("已明确", f"已写明含税，增值税税率 {rate}")

    if rate_match:
        return 4, result(
            "需人工确认",
            f"找到税率信息（{rate}），但没有“含税”表述，是否含税需人工确认",
        )

    if inclusive:
        return 3, result(
            "需人工确认",
            "写明含税，但没有写具体增值税税率，含税金额无法校验",
        )

    return 1, result(
        "需人工确认",
        "只找到发票表述，没有写明是否含税或具体税率，含税情况需人工确认",
    )


def check_tax(blocks: list[dict]) -> dict:
    """核对是否明确含税以及增值税税率，不判断税率是否适用于该业务。

    扫描全部条款并取证据最强的一条，避免前面的条款只写到“发票”就提前给出结论。
    """
    best_score = -1
    best_result = None
    for block in blocks:
        candidate = _tax_candidate(block)
        if candidate is None:
            continue
        score, result = candidate
        if score > best_score:
            best_score = score
            best_result = result

    if best_result is not None:
        # 同一份合同可能在一条写“不含税”、另一条写“含税/税率”。不能只取证据最强的一条
        # 就判“已明确/已推断”，否则会掩盖互相矛盾的税务约定。
        exclusive_blocks = [
            block for block in blocks if EXCLUSIVE_RE.search(str(block.get("text", "") or ""))
        ]
        if exclusive_blocks:
            exclusive_ids = {id(item) for item in exclusive_blocks}
            has_contrary_evidence = any(
                id(block) not in exclusive_ids
                and (
                    _find_tax_rate(str(block.get("text", "") or "")) is not None
                    or bool(re.search(r"含税|价税合计", str(block.get("text", "") or "")))
                )
                for block in blocks
            )
            if has_contrary_evidence and best_result["status"] in ("已明确", "已推断"):
                locations = "、".join(
                    str(block.get("title", "") or "未命名条款") for block in exclusive_blocks
                )
                return {
                    "item": "含税税率",
                    "status": "需人工确认",
                    "location": locations,
                    "detail": (
                        "合同同时出现“不含税/税额另计”和含税或税率表述，"
                        f"当前最强证据为“{best_result['status']}”，但税务口径互相矛盾，需人工确认"
                    ),
                }
        return best_result

    return {
        "item": "含税税率",
        "status": "信息不全",
        "location": "未定位",
        "detail": "未找到发票、含税或税率表述",
    }


def run_checks(path: str) -> list[dict]:
    blocks = split_clauses(load_docx(path))
    return [
        check_amount(blocks),
        check_party_names(blocks),
        check_tax(blocks),
    ]


def main(path: str) -> None:
    print(f"文件：{path}")
    print("三项机械核对（只检查文字和数字一致性，不判断法律风险）")
    print("=" * 60)

    for result in run_checks(path):
        print(f"\n[{result['item']}] {result['status']}")
        print(f"位置：{result['location']}")
        print(result["detail"])

    print("\n" + "=" * 60)
    print("以上仅为机械核对结果，不代表合同可以签署。")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "测试合同.docx")
