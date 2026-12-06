"""批量跑付款条款测试集，输出真实模型结果与预期等级对照。

运行前必须在当前 PowerShell 会话设置任一模型 Key：
    $env:SILICONFLOW_API_KEY="你的Key"    # 硅基流动 Qwen2.5-7B（默认）
    $env:ZHIPUAI_API_KEY="你的Key"        # 或智谱 GLM-4-Flash

运行：
    python evaluate_batch.py

输出：
    tests/evaluation_results.json  完整审查结果（含原文、依据、替换文本）
    tests/evaluation_summary.csv   一行一份合同的等级对照表
"""

import csv
import json
import os
import time
from pathlib import Path

from parse import load_docx, split_clauses
from payment_review import CLAUSE_PAYMENT, classify_clause_types, review_clause


ROOT = Path(__file__).resolve().parent.parent
CONTRACT_DIR = ROOT / "tests" / "contracts"
JSON_PATH = ROOT / "tests" / "evaluation_results.json"
CSV_PATH = ROOT / "tests" / "evaluation_summary.csv"
LABELS_PATH = ROOT / "tests" / "labels.json"
METRICS_PATH = ROOT / "tests" / "evaluation_metrics.json"


def load_labels() -> dict[str, dict]:
    """读取人工标注；任何一条未确认都拒绝计算指标，避免拿候选答案冒充参考答案。"""
    if not LABELS_PATH.exists():
        raise FileNotFoundError(f"缺少人工标注文件：{LABELS_PATH}")
    data = json.loads(LABELS_PATH.read_text(encoding="utf-8"))
    labels = {item["file"]: item for item in data.get("labels", [])}
    unconfirmed = [name for name, item in labels.items() if not item.get("confirmed")]
    if unconfirmed:
        raise ValueError(
            "以下合同的人工标注尚未确认，不能计算指标：" + "、".join(unconfirmed)
        )
    return labels


def expected_level(filename: str, labels: dict[str, dict]) -> str:
    """预期等级只从人工标注读取，不再从文件名推断。"""
    item = labels.get(filename)
    if item is None:
        raise KeyError(f"人工标注里没有这份合同：{filename}")
    return str(item.get("expected_level", "")).strip()


def pick_payment_blocks(blocks: list[dict]) -> list[dict]:
    """与页面一致：按文档顺序取前 3 条付款条款，避免评估与产品口径不同。"""
    candidates = [
        block for block in blocks if CLAUSE_PAYMENT in classify_clause_types(block)
    ]
    return candidates[:3]


LEVEL_PRIORITY = {"高风险": 3, "可谈点": 2, "需人工确认": 1, "无风险": 0}


def aggregate_level(levels: list[str]) -> str:
    if not levels:
        return "需人工确认"
    return max(levels, key=lambda level: LEVEL_PRIORITY.get(level, -1))


def main() -> int:
    try:
        labels = load_labels()
    except (FileNotFoundError, ValueError, KeyError) as exc:
        print(f"人工标注不可用：{exc}")
        return 1

    files = sorted(CONTRACT_DIR.glob("*.docx"))
    if not files:
        print(f"测试集为空：{CONTRACT_DIR}")
        return 1

    missing = [path.name for path in files if path.name not in labels]
    if missing:
        print("以下合同缺少人工标注：" + "、".join(missing))
        return 1

    if not (
        os.environ.get("ZHIPUAI_API_KEY", "").strip()
        or os.environ.get("SILICONFLOW_API_KEY", "").strip()
    ):
        print("未设置模型 API Key（ZHIPUAI_API_KEY 或 SILICONFLOW_API_KEY），无法跑真实模型。请先设置后重试。")
        return 1

    rows: list[dict] = []
    details: list[dict] = []

    for index, path in enumerate(files, 1):
        blocks = split_clauses(load_docx(str(path)))
        payment_blocks = pick_payment_blocks(blocks)
        if not payment_blocks:
            rows.append({
                "file": path.name,
                "expected": expected_level(path.name, labels),
                "actual": "未分类",
                "match": "否",
                "risk_title": "没有识别到付款条款",
                "warning_count": 0,
                "replacement_chars": 0,
            })
            print(f"[{index}/{len(files)}] {path.name} -> 未分类")
            continue

        print(f"[{index}/{len(files)}] 正在审查 {path.name} ...", flush=True)
        results: list[dict] = []
        for block in payment_blocks:
            try:
                results.append(review_clause(block, blocks, CLAUSE_PAYMENT))
            except Exception as exc:  # 单条失败不中断整份合同
                results.append({
                    "risk_level": "需人工确认",
                    "risk_title": "付款条款审查异常",
                    "location": block.get("title", ""),
                    "ai_error": str(exc),
                    "text_warnings": [],
                    "replacement_text": "",
                })
            time.sleep(1)
        actual = aggregate_level([result.get("risk_level", "需人工确认") for result in results])
        worst = max(
            results,
            key=lambda result: LEVEL_PRIORITY.get(result.get("risk_level", ""), -1),
        )
        expected = expected_level(path.name, labels)
        warnings = [warning for result in results for warning in result.get("text_warnings", [])]
        rows.append({
            "file": path.name,
            "expected": expected,
            "actual": actual,
            "match": "是" if actual == expected else "否",
            "risk_title": worst.get("risk_title", ""),
            "warning_count": len(warnings),
            "replacement_chars": max(
                len(str(result.get("replacement_text", "") or "")) for result in results
            ),
        })
        details.append({
            "file": path.name,
            "expected": expected,
            **worst,
            "reviews": results,
        })
        print(
            f"[{index}/{len(files)}] {path.name} -> {actual}"
            f"（预期 {expected}，审查 {len(results)} 条，警告 {len(warnings)} 条）"
        )

    JSON_PATH.write_text(
        json.dumps(details, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    with CSV_PATH.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "file",
                "expected",
                "actual",
                "match",
                "risk_title",
                "warning_count",
                "replacement_chars",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)

    total = len(rows)
    matched = sum(1 for row in rows if row["match"] == "是")
    tp = sum(1 for row in rows if row["expected"] == "高风险" and row["actual"] == "高风险")
    fn = sum(1 for row in rows if row["expected"] == "高风险" and row["actual"] != "高风险")
    fp = sum(1 for row in rows if row["expected"] != "高风险" and row["actual"] == "高风险")
    tn = sum(1 for row in rows if row["expected"] != "高风险" and row["actual"] != "高风险")
    clean_fp = sum(
        1
        for row in rows
        if row["expected"] == "无风险" and row["actual"] == "高风险"
    )

    def ratio(numerator: int, denominator: int) -> float | None:
        return round(numerator / denominator, 4) if denominator else None

    metrics = {
        "total": total,
        "accuracy": ratio(matched, total),
        "high_risk": {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "tn": tn,
            "precision": ratio(tp, tp + fp),
            "recall": ratio(tp, tp + fn),
            "false_positive_rate": ratio(fp, fp + tn),
        },
        "clean_contract_false_positive": clean_fp,
        "labels_path": LABELS_PATH.relative_to(ROOT).as_posix(),
    }
    METRICS_PATH.write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    def show(name: str, value: float | None) -> str:
        return f"{value:.1%}" if value is not None else "无法计算"

    print("")
    print("=" * 56)
    print(f"合同数：{total}")
    print(f"三分类准确率：{matched}/{total}（{matched / total:.0%}）")
    print(f"高风险精确率：{show('precision', metrics['high_risk']['precision'])}（TP={tp}，FP={fp}）")
    print(f"高风险召回率：{show('recall', metrics['high_risk']['recall'])}（TP={tp}，FN={fn}）")
    print(f"高风险误报率：{show('fpr', metrics['high_risk']['false_positive_rate'])}（FP={fp}，TN={tn}）")
    print(f"其中干净合同误报高风险：{clean_fp}")
    print(f"完整结果：{JSON_PATH}")
    print(f"对照表：{CSV_PATH}")
    print(f"指标文件：{METRICS_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
