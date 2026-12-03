import React, { useMemo, useState } from "react";
import { ExternalLink, Layers, GitBranch, Cpu, Building2, RotateCcw } from "lucide-react";
import { competitors, type Competitor } from "../data/report";
import { Card, EvidenceTag, StatusBadge, EmptyState, SectionHeader } from "./ui";

export type CompTab = "features" | "flow" | "ai" | "arch";

interface Props {
  tab: CompTab;
  onTabChange: (t: CompTab) => void;
  index: string;
  title: string;
  desc?: string;
  showTabs?: boolean;
}

const tabs: { id: CompTab; label: string; icon: React.ReactNode }[] = [
  { id: "features", label: "功能与定位", icon: <Layers size={14} /> },
  { id: "flow", label: "使用流程", icon: <GitBranch size={14} /> },
  { id: "ai", label: "AI 技术", icon: <Cpu size={14} /> },
  { id: "arch", label: "架构与依据", icon: <Building2 size={14} /> },
];

export default function CompetitorView({
  tab,
  onTabChange,
  index,
  title,
  desc,
  showTabs = true,
}: Props) {
  const [groupFilter, setGroupFilter] = useState<"all" | "core" | "enterprise">("all");
  const [selectedId, setSelectedId] = useState<string>(competitors[0].id);

  const filtered = useMemo(
    () => (groupFilter === "all" ? competitors : competitors.filter((c) => c.group === groupFilter)),
    [groupFilter]
  );

  const selected: Competitor =
    filtered.find((c) => c.id === selectedId) ?? filtered[0] ?? competitors[0];

  return (
    <div className="view-stack">
      <SectionHeader index={index} title={title} desc={desc} />
      <div className="toolbar">
        <div className="segmented">
          <button
            className={groupFilter === "all" ? "on" : ""}
            onClick={() => setGroupFilter("all")}
          >
            全部 8 款
          </button>
          <button
            className={groupFilter === "core" ? "on" : ""}
            onClick={() => setGroupFilter("core")}
          >
            核心审查与 AI
          </button>
          <button
            className={groupFilter === "enterprise" ? "on" : ""}
            onClick={() => setGroupFilter("enterprise")}
          >
            企业管理与工作流
          </button>
        </div>
        <button
          className="ghost-btn"
          onClick={() => {
            setGroupFilter("all");
            setSelectedId(competitors[0].id);
          }}
        >
          <RotateCcw size={14} /> 重置
        </button>
      </div>

      <div className="comp-grid">
        <div className="comp-list">
          {filtered.length === 0 ? (
            <EmptyState text="当前筛选条件下没有竞品，请重置筛选。" />
          ) : (
            filtered.map((c) => (
              <button
                key={c.id}
                className={`comp-card ${selected.id === c.id ? "on" : ""}`}
                onClick={() => setSelectedId(c.id)}
              >
                <div className="comp-card-top">
                  <strong>{c.name}</strong>
                  <EvidenceTag level={c.verification} />
                </div>
                <span className="comp-focus">{c.focus}</span>
                <span className="comp-group">{c.groupLabel}</span>
              </button>
            ))
          )}
        </div>

        <Card className="comp-detail">
          <div className="comp-detail-head">
            <div>
              <h3>{selected.name}</h3>
              <a className="repo-link" href={selected.url} target="_blank" rel="noreferrer">
                <ExternalLink size={13} /> {selected.url.replace("https://github.com/", "")}
              </a>
            </div>
            <EvidenceTag level={selected.verification} />
          </div>

          {showTabs ? (
            <div className="tab-bar">
              {tabs.map((t) => (
                <button key={t.id} className={tab === t.id ? "on" : ""} onClick={() => onTabChange(t.id)}>
                  {t.icon} {t.label}
                </button>
              ))}
            </div>
          ) : null}

          {tab === "features" ? (
            <div className="tab-panel">
              <div className="kv-row">
                <span className="kv-label">产品定位</span>
                <p>{selected.positioning}</p>
              </div>
              <div className="kv-row">
                <span className="kv-label">目标用户</span>
                <p>{selected.users}</p>
              </div>
              <div className="kv-row">
                <span className="kv-label">核心问题</span>
                <p>{selected.problem}</p>
              </div>
              <div className="two-col">
                <div className="mini-panel">
                  <h4>核心功能</h4>
                  <ul>
                    {selected.coreFeatures.map((f) => (
                      <li key={f}>{f}</li>
                    ))}
                  </ul>
                </div>
                <div className="mini-panel muted-panel">
                  <h4>辅助功能</h4>
                  <ul>
                    {selected.auxFeatures.map((f) => (
                      <li key={f}>{f}</li>
                    ))}
                  </ul>
                </div>
              </div>
              <div className="kv-row">
                <span className="kv-label">模块设计</span>
                <p>{selected.modules.join("、")}</p>
              </div>
              <div className="kv-row">
                <span className="kv-label">企业级适用性</span>
                <p className="with-badge">
                  <StatusBadge status={selected.enterprise.level} />
                  {selected.enterprise.note}
                </p>
              </div>
              <div className="tip-box">
                <strong>借鉴价值：</strong>
                {selected.borrow}
              </div>
            </div>
          ) : null}

          {tab === "flow" ? (
            <div className="tab-panel">
              <h4 className="panel-title">用户使用流程</h4>
              <ol className="flow-steps">
                {selected.flow.map((step, i) => (
                  <li key={step}>
                    <span className="flow-num">{i + 1}</span>
                    <span>{step}</span>
                  </li>
                ))}
              </ol>
              <div className="tip-box">
                <strong>流程研判：</strong>
                {selected.group === "core"
                  ? "核心审查类项目的流程普遍终止于报告产出，处置与履约环节薄弱，正是 LexGuard 建立闭环差异的机会。"
                  : "企业管理类项目已把状态流转、责任分派纳入流程，但 AI 审查内核相对薄弱，可借鉴其流程骨架。"}
              </div>
            </div>
          ) : null}

          {tab === "ai" ? (
            <div className="tab-panel">
              <h4 className="panel-title">AI 技术实现研判</h4>
              <div className="ai-table">
                <div className="ai-row ai-head">
                  <span>技术维度</span>
                  <span>研判结论</span>
                  <span>证据级别</span>
                </div>
                {selected.ai.map((a) => (
                  <div className="ai-row" key={a.label}>
                    <span className="ai-label">{a.label}</span>
                    <span>{a.value}</span>
                    <EvidenceTag level={a.level} />
                  </div>
                ))}
              </div>
            </div>
          ) : null}

          {tab === "arch" ? (
            <div className="tab-panel">
              <h4 className="panel-title">技术架构研判</h4>
              <p className="arch-text">{selected.architecture}</p>
              <h4 className="panel-title">依据来源</h4>
              <div className="ref-list">
                {selected.refs.map((r) => (
                  <div className="ref-item" key={r.path}>
                    <code>{r.path}</code>
                    <span>{r.note}</span>
                    <EvidenceTag level={r.level} />
                  </div>
                ))}
              </div>
            </div>
          ) : null}
        </Card>
      </div>
    </div>
  );
}