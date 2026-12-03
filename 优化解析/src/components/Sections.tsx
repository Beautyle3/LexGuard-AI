import React from "react";
import {
  Target,
  ShieldAlert,
  FileCheck2,
  Workflow,
  ListChecks,
  Rocket,
  Compass,
  CircleCheck,
} from "lucide-react";
import {
  competitors,
  diagnosis,
  gapAnalysis,
  opportunities,
  mvpItems,
  roadmap,
  topThreeCapabilities,
  reportMeta,
} from "../data/report";
import { Card, SectionHeader, EvidenceTag, StatusBadge } from "./ui";

export function Overview() {
  return (
    <div className="view-stack">
      <SectionHeader
        index="01"
        title="研究背景与目的"
        desc="以 8 个开源项目为镜，找到 LexGuard AI 的差距、差异化机会与可落地的 MVP 范围。"
      />
      <Card>
        <div className="notice-banner">
          <ShieldAlert size={18} />
          <p>{reportMeta.scopeNote}</p>
        </div>
        <div className="overview-grid">
          <div className="overview-block">
            <div className="ob-icon"><Target size={18} /></div>
            <h3>产品目标</h3>
            <p>
              帮助企业识别合同风险、解释风险原因、定位原文证据、提供修改建议，并逐步建立企业自己的合同审查规则与风险管理流程。
            </p>
          </div>
          <div className="overview-block">
            <div className="ob-icon"><FileCheck2 size={18} /></div>
            <h3>研究任务</h3>
            <p>
              覆盖产品功能、AI 技术、企业流程、技术架构四条研究线，所有重要结论标注证据级别，不把 README 宣传等同于已实现功能。
            </p>
          </div>
          <div className="overview-block">
            <div className="ob-icon"><Workflow size={18} /></div>
            <h3>交付标准</h3>
            <p>
              输出含竞品介绍、横向矩阵、自身诊断、差距机会、MVP 优先级与路线图的完整报告，并给出产品经理视角的三项首要能力建议。
            </p>
          </div>
        </div>
      </Card>
      <Card>
        <h3 className="card-title">证据与状态标注约定</h3>
        <div className="legend-grid">
          <div><EvidenceTag level="code" /><p>已在源码中找到对应实现</p></div>
          <div><EvidenceTag level="doc" /><p>来自 README 或工作区文档，未经源码核验</p></div>
          <div><EvidenceTag level="inference" /><p>基于已知信息的产品研判，需进一步验证</p></div>
          <div><EvidenceTag level="unverified" /><p>当前环境无法访问仓库，结论待核验</p></div>
        </div>
        <div className="legend-grid status-legend">
          <div><StatusBadge status="implemented" /><p>有明确实现证据</p></div>
          <div><StatusBadge status="partial" /><p>仅部分覆盖或仅有雏形</p></div>
          <div><StatusBadge status="none" /><p>在可得资料中未见相关能力</p></div>
          <div><StatusBadge status="unverified" /><p>缺少源码证据，不能下结论</p></div>
        </div>
      </Card>
    </div>
  );
}

export function FlowCompare() {
  return (
    <div className="view-stack">
      <SectionHeader index="04" title="产品业务流程对比" desc="对比八款竞品的端到端流程，识别流程断点与可借鉴的闭环设计。" />
      <Card>
        <div className="flow-compare">
          {competitors.map((c) => (
            <div className="flow-compare-row" key={c.id}>
              <div className="fcr-head">
                <strong>{c.name}</strong>
                <EvidenceTag level={c.verification} />
              </div>
              <ol className="flow-chips">
                {c.flow.map((step, i) => (
                  <li key={step}>
                    <span className="flow-chip">{step}</span>
                    {i < c.flow.length - 1 ? <span className="flow-arrow">→</span> : null}
                  </li>
                ))}
              </ol>
            </div>
          ))}
        </div>
        <div className="tip-box">
          <strong>核心观察：</strong>
          核心审查类项目流程普遍止步于“报告生成”，ContractGuardian 出现人工确认雏形；企业管理类项目（Prism、Aakd）才把状态流转与履约跟踪纳入流程。LexGuard 应在 MVP 阶段即内置风险条目状态机，避免重走“只出报告不管处置”的老路。
        </div>
      </Card>
    </div>
  );
}

export function AiCompare() {
  const dims = ["文档解析", "RAG 检索", "风险识别", "防幻觉机制"];
  return (
    <div className="view-stack">
      <SectionHeader index="05" title="AI 技术实现对比" desc="按关键技术维度横向汇总，证据级别与结论并列展示。" />
      <Card>
        <div className="table-scroll">
          <table className="text-table">
            <thead>
              <tr>
                <th>产品</th>
                {dims.map((d) => <th key={d}>{d}</th>)}
              </tr>
            </thead>
            <tbody>
              {competitors.map((c) => (
                <tr key={c.id}>
                  <td className="strong-cell">{c.name}</td>
                  {dims.map((d) => {
                    const item = c.ai.find((a) => a.label === d);
                    return (
                      <td key={d}>
                        {item ? (
                          <div className="tt-cell">
                            <span>{item.value}</span>
                            <EvidenceTag level={item.level} />
                          </div>
                        ) : (
                          <span className="muted-text">未验证</span>
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="tip-box">
          <strong>共性结论：</strong>
          RAG 与条款抽取已被普遍覆盖；证据强制引用、引用一致性校验、量化效果评估是行业共同短板；风险评分多为宣称，缺少校准方法的公开证据。LexGuard 应把“防幻觉的工程机制”作为技术差异化核心。
        </div>
      </Card>
    </div>
  );
}

export function ArchitectureView() {
  return (
    <div className="view-stack">
      <SectionHeader index="06" title="技术架构分析" desc="区分演示型、工具型与平台型架构，推导 LexGuard 的目标架构分层。" />
      <Card>
        <div className="arch-list">
          {competitors.map((c) => (
            <div className="arch-row" key={c.id}>
              <div className="arch-name">
                <strong>{c.name}</strong>
                <EvidenceTag level={c.verification} />
              </div>
              <p>{c.architecture}</p>
            </div>
          ))}
        </div>
      </Card>
      <Card>
        <h3 className="card-title">LexGuard 目标架构建议（研判）</h3>
        <div className="target-arch">
          {[
            ["接入层", "合同上传、格式校验、任务编排与状态查询 API"],
            ["解析层", "PDF/Word 解析、OCR 兜底、页码与字符坐标体系"],
            ["理解层", "条款切分分类、结构化字段抽取、版本归一化"],
            ["决策层", "规则引擎 + 模型推理双通道，冲突优先级与融合去重"],
            ["校验层", "证据坐标校验、引用一致性校验，未通过不得出报告"],
            ["应用层", "风险报告、人工确认状态机、规则库、义务任务与台账"],
            ["数据层", "合同档案、规则库、评测集、审查记录与审计日志"],
          ].map(([name, desc], i) => (
            <div className="arch-layer" key={name}>
              <span className="layer-order">L{i + 1}</span>
              <div>
                <strong>{name}</strong>
                <p>{desc}</p>
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}

export function DiagnosisView() {
  return (
    <div className="view-stack">
      <SectionHeader index="08" title="LexGuard AI 当前产品诊断" desc="基于工作区 PRD、原型说明与需求池文档的十项诊断，代码级结论待联网核验。" />
      <div className="diagnosis-list">
        {diagnosis.map((d, i) => (
          <Card key={d.question} className="diag-card">
            <div className="diag-head">
              <span className="diag-num">{String(i + 1).padStart(2, "0")}</span>
              <h3>{d.question}</h3>
            </div>
            <p className="diag-conclusion">{d.conclusion}</p>
            <div className="diag-tags">
              <StatusBadge status={d.level} />
              <EvidenceTag level={d.evidence} />
            </div>
            <div className="diag-advice">
              <ListChecks size={15} />
              <span><strong>优化建议：</strong>{d.advice}</span>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}

export function GapsView() {
  return (
    <div className="view-stack">
      <SectionHeader index="09" title="差距分析与产品机会" desc="回答“哪些被覆盖、借鉴什么、不做什么、短板在哪”四个关键问题。" />
      <div className="gap-grid">
        {gapAnalysis.map((g, i) => (
          <Card key={g.title} className="gap-card">
            <div className="gap-head">
              <span className="gap-num">{i + 1}</span>
              <h3>{g.title}</h3>
            </div>
            <ul>
              {g.items.map((it) => <li key={it}>{it}</li>)}
            </ul>
          </Card>
        ))}
      </div>
      <Card>
        <div className="shortboard">
          <ShieldAlert size={20} />
          <div>
            <h3>最大竞争短板</h3>
            <p>
              证据链可信度与处置闭环不足，导致 AI 结论无法被法务直接采用，产品停留在“辅助参考”而非“业务系统”。这同时也是最值得投入的差异化突破口。
            </p>
          </div>
        </div>
      </Card>
    </div>
  );
}

export function OpportunitiesView() {
  return (
    <div className="view-stack">
      <SectionHeader index="10" title="产品差异化机会" desc="围绕准确性、证据可靠性、结果可执行性、企业管理能力四个方向展开。" />
      <div className="opp-grid">
        {opportunities.map((o) => (
          <Card key={o.direction} className="opp-card">
            <div className="opp-title">{o.direction}</div>
            <p className="opp-statement">{o.statement}</p>
            <ul>
              {o.moves.map((m) => <li key={m}>{m}</li>)}
            </ul>
          </Card>
        ))}
      </div>
      <Card>
        <div className="tip-box entry-tip">
          <Compass size={17} />
          <div>
            <strong>切入场景建议：</strong>
            以高风险条款专项审查（付款、违约、责任限制、知识产权、争议解决）为单点切入，做深证据与建议，再向规则库与履约闭环扩展，避免一开始就做大而全平台。
          </div>
        </div>
      </Card>
    </div>
  );
}

export function MvpView() {
  const groups: ("P0" | "P1" | "P2")[] = ["P0", "P1", "P2"];
  const groupDesc: Record<string, string> = {
    P0: "可信 MVP 必做，3 个月内交付",
    P1: "企业化增强，3–6 个月",
    P2: "规模化能力，6–12 个月",
  };
  return (
    <div className="view-stack">
      <SectionHeader index="11" title="MVP 功能优先级" desc="按 P0/P1/P2 分层，每项标注进入依据，防止功能膨胀稀释主线。" />
      <div className="mvp-board">
        {groups.map((g) => (
          <div className={`mvp-col mvp-${g.toLowerCase()}`} key={g}>
            <div className="mvp-col-head">
              <strong>{g}</strong>
              <span>{groupDesc[g]}</span>
            </div>
            {mvpItems
              .filter((m) => m.priority === g)
              .map((m) => (
                <div className="mvp-item" key={m.name}>
                  <strong>{m.name}</strong>
                  <p>{m.desc}</p>
                  <span className="mvp-basis">依据：{m.basis}</span>
                </div>
              ))}
          </div>
        ))}
      </div>
    </div>
  );
}

export function RoadmapView() {
  return (
    <div className="view-stack">
      <SectionHeader index="12" title="下一阶段产品优化路线图" desc="四个阶段、明确交付物与退出标准，先核验、再可信、后企业化。" />
      <div className="timeline">
        {roadmap.map((r, i) => (
          <div className="tl-item" key={r.phase}>
            <div className="tl-rail">
              <span className="tl-dot" />
              {i < roadmap.length - 1 ? <span className="tl-line" /> : null}
            </div>
            <Card className="tl-card">
              <div className="tl-head">
                <h3>{r.phase}</h3>
                <span className="tl-period">{r.period}</span>
              </div>
              <p className="tl-goal"><Rocket size={14} /> {r.goal}</p>
              <div className="tl-deliver">
                {r.deliverables.map((d) => (
                  <span className="deliver-pill" key={d}>{d}</span>
                ))}
              </div>
              <div className="tl-exit">
                <CircleCheck size={15} />
                <span><strong>退出标准：</strong>{r.exitCriteria}</span>
              </div>
            </Card>
          </div>
        ))}
      </div>
    </div>
  );
}

export function ConclusionView() {
  return (
    <div className="view-stack">
      <SectionHeader index="13" title="最终产品方向建议" desc="站在 AI 产品经理视角，给出方向定位与最优先的三项能力。" />
      <Card>
        <h3 className="card-title">产品方向一句话</h3>
        <p className="direction-text">
          LexGuard AI 不应做“又一个合同问答工具”，而应成为
          <strong> 以可核验证据为核心的企业合同风险闭环系统</strong>：
          前端用高风险条款专项建立信任，中端用规则 + 模型双通道保证准确，后端用状态机与义务跟踪沉淀管理价值。
        </p>
      </Card>
      <div className="top3">
        {topThreeCapabilities.map((t) => (
          <Card key={t.rank} className="top3-card">
            <span className="top3-rank">{t.rank}</span>
            <h3>{t.title}</h3>
            <p>{t.reason}</p>
          </Card>
        ))}
      </div>
      <Card>
        <div className="notice-banner calm">
          <FileCheck2 size={18} />
          <p>本报告为研究分析交付物，未修改任何现有代码与文件；下一步任务待确认后执行。</p>
        </div>
      </Card>
    </div>
  );
}