import React, { useMemo, useState } from "react";
import { Search, RotateCcw } from "lucide-react";
import {
  matrixDimensions,
  productIds,
  productShortNames,
  statusMeta,
  type ImplStatus,
} from "../data/report";
import { Card, SectionHeader, StatusBadge, EmptyState } from "./ui";

const filterOptions: { key: ImplStatus; label: string }[] = [
  { key: "implemented", label: "已实现" },
  { key: "partial", label: "部分实现" },
  { key: "none", label: "未实现" },
  { key: "unverified", label: "未验证" },
];

export default function MatrixView() {
  const [activeFilters, setActiveFilters] = useState<ImplStatus[]>([]);
  const [keyword, setKeyword] = useState("");

  const toggle = (s: ImplStatus) =>
    setActiveFilters((prev) => (prev.includes(s) ? prev.filter((x) => x !== s) : [...prev, s]));

  const filtered = useMemo(
    () =>
      matrixDimensions.filter(
        (d) =>
          (keyword.trim() === "" ||
            d.name.includes(keyword.trim()) ||
            d.desc.includes(keyword.trim())) &&
          (activeFilters.length === 0 ||
            activeFilters.every((f) => Object.values(d.cells).includes(f)))
      ),
    [activeFilters, keyword]
  );

  const reset = () => {
    setActiveFilters([]);
    setKeyword("");
  };

  return (
    <div className="view-stack">
      <SectionHeader
        index="07"
        title="竞品功能对比矩阵"
        desc="统一 13 个维度 × 9 个产品（含 LexGuard AI），所有状态基于可得证据标注，未验证项须联网后核验。"
      />
      <Card>
        <div className="matrix-toolbar">
          <div className="search-box">
            <Search size={15} />
            <input
              value={keyword}
              placeholder="搜索维度，如“证据”“规则”"
              onChange={(e) => setKeyword(e.target.value)}
            />
          </div>
          <div className="filter-chips">
            {filterOptions.map((o) => (
              <button
                key={o.key}
                className={`chip ${activeFilters.includes(o.key) ? "on " + statusMeta[o.key].cls : ""}`}
                onClick={() => toggle(o.key)}
              >
                {o.label}
              </button>
            ))}
            <button className="ghost-btn" onClick={reset}>
              <RotateCcw size={14} /> 重置
            </button>
          </div>
        </div>

        <div className="legend-row">
          {filterOptions.map((o) => (
            <StatusBadge key={o.key} status={o.key} />
          ))}
          <span className="legend-note">筛选逻辑：选中多个状态时，仅显示同时包含这些状态的维度。</span>
        </div>

        {filtered.length === 0 ? (
          <EmptyState text="没有匹配的对比维度，请调整关键词或重置筛选。" />
        ) : (
          <div className="table-scroll">
            <table className="matrix-table">
              <thead>
                <tr>
                  <th className="sticky-col">对比维度</th>
                  {productIds.map((p) => (
                    <th key={p} className={p === "lexguard" ? "lex-col" : ""}>
                      {productShortNames[p]}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {filtered.map((d) => (
                  <tr key={d.key}>
                    <td className="sticky-col">
                      <strong>{d.name}</strong>
                      <span className="dim-desc">{d.desc}</span>
                    </td>
                    {productIds.map((p) => (
                      <td key={p} className={p === "lexguard" ? "lex-col" : ""}>
                        <span className={`cell-pill ${statusMeta[d.cells[p]].cls}`}>
                          {statusMeta[d.cells[p]].label}
                        </span>
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}