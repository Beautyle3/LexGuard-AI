"""批量评估验收、违约、甲方视角测试集。

用法（在 app 目录下）：
    python evaluate_sets.py --set acceptance
    python evaluate_sets.py --set breach
    python evaluate_sets.py --set buyer
    python evaluate_sets.py --set all

要求：
- 对应目录下必须有已确认的 labels.json；
- 环境变量 SILICONFLOW_API_KEY（优先）或 ZHIPUAI_API_KEY 任一可用；
- 未确认标注、缺 Key 时直接退出，不生成假指标。
"""

import argparse
import csv
import json
import os
import time
from pathlib import Path
from typing import Any

from parse import load_docx, split_clauses
from payment_review import (
    CLAUSE_ACCEPTANCE,
    CLAUSE_BREACH,
    CLAUSE_PAYMENT,
    CLAUSE_TYPES,
    classify_clause_types,
    review_clause,
)

ROOT = Path(__file__).resolve().parent.parent
REVIEW_LIMITS = {
    CLAUSE_PAYMENT: 3,
    CLAUSE_ACCEPTANCE: 2,
    CLAUSE_BREACH: 2,
}
LEVEL_PRIORITY = {
    "高风险": 3,
    "可谈点": 2,
    "需人工确认": 1,
    "无风险": 0,
}

SETS = {
    "acceptance": {"dir": ROOT / "tests" / "acceptance", "clause_type": CLAUSE_ACCEPTANCE},
    "breach": {"dir": ROOT / "tests" / "breach", "clause_type": CLAUSE_BREACH},
    "buyer": {"dir": ROOT / "tests" / "buyer", "clause_type": None},
}


def load_labels(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(f"缺少标注文件：{path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    labels = {item["file"]: item for item in data.get("labels", [])}
    unconfirmed = [name for name, item in labels.items() if not item.get("confirmed")]
    if unconfirmed:
        raise ValueError("以下合同标注未确认：" + "、".join(unconfirmed))
    return labels


def aggregate_level(levels: list[str]) -> str:
    if not levels:
        return "未识别"
    return max(levels, key=lambda level: LEVEL_PRIORITY.get(level, -1))


def review_one(path: Path, clause_type: str, party: str) -> tuple[str, list[dict], str]:
    blocks = split_clauses(load_docx(str(path)))
    typed = [block for block in blocks if clause_type in classify_clause_types(block)]
    # 验收、违约由 review_clause 合并同类条款后一次判断，避免把另一条的
    # 期限或责任当成缺失；付款仍按条审查。
    selected = (
        typed[:1]
        if clause_type in (CLAUSE_ACCEPTANCE, CLAUSE_BREACH)
        else typed[: REVIEW_LIMITS[clause_type]]
    )
    if not selected:
        return "未识别", [], "没有识别到目标类型条款"

    details: list[dict] = []
    levels: list[str] = []
    for block in selected:
        try:
            result = review_clause(block, blocks, clause_type, party=party)
        except Exception as exc:  # 单条失败不影响整份合同
            result = {
                "risk_level": "需人工确认",
                "risk_title": "审查调用失败",
                "location": block.get("title", ""),
                "ai_error": str(exc),
            }
        details.append({
            "location": result.get("location", block.get("title", "")),
            "risk_level": result.get("risk_level", "需人工确认"),
            "risk_title": result.get("risk_title", ""),
            "reason": result.get("reason", ""),
            "suggestion": result.get("suggestion", ""),
            "replacement_text": result.get("replacement_text", ""),
            "fallback_plan": result.get("fallback_plan", ""),
            "incomplete_fields": result.get("incomplete_fields", []),
            "conflict_note": result.get("conflict_note", ""),
            "text_warnings": result.get("text_warnings", []),
            "ai_error": result.get("ai_error", ""),
        })
        levels.append(result.get("risk_level", "需人工确认"))
    return aggregate_level(levels), details, ""


def metrics(rows: list[dict]) -> dict[str, Any]:
    total = len(rows)
    matched = sum(1 for row in rows if row["actual"] == row["expected"])
    tp = sum(1 for row in rows if row["expected"] == "高风险" and row["actual"] == "高风险")
    fn = sum(1 for row in rows if row["expected"] == "高风险" and row["actual"] != "高风险")
    fp = sum(1 for row in rows if row["expected"] != "高风险" and row["actual"] == "高风险")
    tn = sum(1 for row in rows if row["expected"] != "高风险" and row["actual"] != "高风险")

    def ratio(numerator: int, denominator: int) -> float | None:
        return round(numerator / denominator, 4) if denominator else None

    return {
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
    }


def run_set(name: str) -> dict[str, Any]:
    config = SETS[name]
    directory = config["dir"]
    fixed_type = config["clause_type"]
    labels = load_labels(directory / "labels.json")
    files = sorted(directory.glob("*.docx"))
    missing = [path.name for path in files if path.name not in labels]
    if missing:
        raise ValueError(f"{name} 缺少标注：" + "、".join(missing))

    rows: list[dict] = []
    details: list[dict] = []
    for index, path in enumerate(files, 1):
        label = labels[path.name]
        clause_type = fixed_type or str(label.get("clause_type", "")).strip()
        if clause_type not in CLAUSE_TYPES:
            raise ValueError(f"{path.name} 的 clause_type 无效：{clause_type}")
        party = str(label.get("party", "buyer" if name == "buyer" else "seller"))
        print(f"[{index}/{len(files)}] {name} {path.name} 类型={clause_type} 我方={party} ...")

        actual, item_details, error = review_one(path, clause_type, party)
        expected = str(label.get("expected_level", "")).strip()
        rows.append({
            "file": path.name,
            "clause_type": clause_type,
            "party": party,
            "expected": expected,
            "actual": actual,
            "match": "是" if expected == actual else "否",
            "error": error,
        })
        details.append({
            "file": path.name,
            "clause_type": clause_type,
            "party": party,
            "expected": expected,
            "actual": actual,
            "match": expected == actual,
            "reviews": item_details,
            "error": error,
        })
        print(f"  -> {actual}（预期 {expected}）")
        time.sleep(1)

    result = metrics(rows)
    result.update({
        "set": name,
        "labels_path": (directory / "labels.json").relative_to(ROOT).as_posix(),
        "contracts": len(rows),
    })
    (directory / "evaluation_results.json").write_text(
        json.dumps(details, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    with (directory / "evaluation_summary.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    (directory / "evaluation_metrics.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("")
    print("=" * 56)
    print(f"测试集：{name}　合同数：{len(rows)}")
    print(f"三分类准确率：{row_sum(rows, 'match')}/{len(rows)}")
    high = result["high_risk"]
    print(f"高风险精确率：{format_ratio(high['precision'])}（TP={high['tp']}，FP={high['fp']}）")
    print(f"高风险召回率：{format_ratio(high['recall'])}（TP={high['tp']}，FN={high['fn']}）")
    print(f"高风险误报率：{format_ratio(high['false_positive_rate'])}（FP={high['fp']}，TN={high['tn']}）")
    print(f"结果目录：{directory}")
    return result


def row_sum(rows: list[dict], key: str) -> int:
    return sum(1 for row in rows if str(row.get(key)) == "是")


def format_ratio(value: float | None) -> str:
    return f"{value:.1%}" if value is not None else "无法计算"


def main() -> int:
    parser = argparse.ArgumentParser(description="批量评估验收、违约、甲方测试集")
    parser.add_argument("--set", choices=[*SETS, "all"], required=True)
    options = parser.parse_args()

    if not (
        os.environ.get("ZHIPUAI_API_KEY", "").strip()
        or os.environ.get("SILICONFLOW_API_KEY", "").strip()
    ):
        print("未设置模型 API Key（ZHIPUAI_API_KEY 或 SILICONFLOW_API_KEY），无法跑真实模型。")
        return 1

    names = list(SETS) if options.set == "all" else [options.set]
    try:
        for name in names:
            run_set(name)
    except (FileNotFoundError, ValueError, KeyError) as exc:
        print(f"评估中止：{exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
