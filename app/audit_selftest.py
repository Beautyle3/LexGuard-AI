"""审计函数自测：直接调用页面同一套 payment_review 代码，验证审计是否会标红。

用途：页面截图只能证明“模型这次没写坏比例”，不能证明“写了坏比例会被抓”。
这个小脚本用真实测试合同原文 + 典型坏文案，跑完整 _complete_model_text + _audit_model_text 链路，
在终端打印是否有警告，作为审计能力的确定性证据。

用法（在本目录）：
    python audit_selftest.py
"""

from __future__ import annotations

import sys

from parse import load_docx, split_clauses

import payment_review as p


CONTRACT = "测试合同.docx"


def load_blocks(path: str) -> list[dict[str, str]]:
    """使用与页面相同的切块逻辑，避免自测只取每条的下一段而漏掉正文。"""
    return split_clauses(load_docx(path))


def find_main(blocks: list[dict[str, str]]) -> dict[str, str]:
    for block in blocks:
        if "第七条" in block["title"]:
            return block
    raise SystemExit("没找到第七条付款方式，请确认测试合同")


CASES: list[tuple[str, str, bool]] = [
    (
        "05 坏比例：退让方案写“明确为每日万分之五”",
        "若甲方坚持较长验收期，我方同意验收期限延长至送达后10日，并将逾期付款违约金明确为每日万分之五。",
        True,
    ),
    (
        "01 正常引用：保留原文已有的每日 0.1%",
        "若甲方坚持90日账期，我方同意，但保留第六条甲方逾期付款按逾期金额每日0.1%支付违约金的约定。",
        False,
    ),
    (
        "10 错误引用：按第九条执行违约金（第九条并无违约金标准）",
        "若甲方坚持60日账期，我方同意保留，但要求甲方额外提供银行保函，逾期付款除按第九条执行违约金外，另提高预付款至合同总价的40%。",
        True,
    ),
    (
        "10 正常退让：保函或提高预付比例",
        "若甲方坚持60日账期，我方同意保留，但要求甲方提供银行保函，或将预付款比例提高至合同总价的40%。",
        False,
    ),
    (
        "04 编造原有比例：违约金由30%提高至40%",
        "将第十条修改为：乙方逾期交货的违约金由合同总额30%提高至40%。",
        True,
    ),
]


def main() -> int:
    blocks = load_blocks(CONTRACT)
    main_block = find_main(blocks)
    context = p.select_context_blocks(main_block, blocks)
    rules = p.apply_payment_rules(main_block, blocks)

    print(f"主条款：{main_block['title']}")
    print(f"规则复核：{rules['rule_note']}")
    print(f"参考条款：{[b['title'] for b in context]}")
    print()

    failed = 0
    for name, fallback, expect_warning in CASES:
        model_data = {
            "clause_type": "付款",
            "risk_level": rules["risk_level"],
            "risk_title": "验收起算点模糊导致尾款支付时间不确定",
            "reason": "主条款验收起算点不明确。",
            "suggestion": "明确验收期限与逾期视为验收合格。",
            "replacement_text": "将第七条修改为：验收合格后30日内支付合同总价的70%作为尾款。",
            "fallback_plan": fallback,
        }
        completed, _notes = p._complete_model_text(model_data, main_block, context, rules)
        warnings = p._audit_model_text(completed, main_block, context)
        got = bool(warnings)
        ok = got == expect_warning
        if not ok:
            failed += 1
        print(f"[{'通过' if ok else '不符合预期'}] {name}")
        print(f"  预期{'有' if expect_warning else '无'}警告，实际{'有' if got else '无'}警告")
        for warning in warnings:
            print(f"    - {warning}")
        print()

    print(f"结论：{len(CASES) - failed}/{len(CASES)} 组符合预期。")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
#（注：内容由AI生成）
