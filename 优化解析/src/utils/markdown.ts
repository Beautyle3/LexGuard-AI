import {
  competitors,
  matrixDimensions,
  productIds,
  productShortNames,
  statusMeta,
  evidenceMeta,
  diagnosis,
  gapAnalysis,
  opportunities,
  mvpItems,
  roadmap,
  topThreeCapabilities,
  reportMeta,
} from "../data/report";

export function buildMarkdown(): string {
  const lines: string[] = [];
  const push = (s: string) => lines.push(s);

  push(`# ${reportMeta.title}`);
  push("");
  push(`- 版本：${reportMeta.version}`);
  push(`- 日期：${reportMeta.date}`);
  push(`- 负责人：${reportMeta.owner}`);
  push("");
  push(`> 核验说明：${reportMeta.scopeNote}`);
  push("");
  push("---");
  push("");

  push("## 1. 研究背景与目的");
  push("");
  push("LexGuard AI 定位为企业合同智能审阅与风险管理平台，目标是帮助企业识别合同风险、解释风险原因、定位原文证据、提供修改建议，并逐步建立企业自己的合同审查规则与风险管理流程。");
  push("");
  push("本次研究的目的不是收集竞品清单，而是通过对 8 个开源项目的功能、业务流程与技术实现分析，找到 LexGuard AI 的产品差距、差异化机会与合理的 MVP 范围。");
  push("");
  push("证据级别约定：代码验证 / 文档描述 / 研判推测 / 未验证；功能状态约定：已实现 / 部分实现 / 未实现 / 未验证。");
  push("");

  push("## 2. 八款竞品产品介绍");
  push("");
  competitors.forEach((c, idx) => {
    push(`### 2.${idx + 1} ${c.name}（${c.groupLabel}）`);
    push("");
    push(`- 仓库：${c.url}`);
    push(`- 重点方向：${c.focus}`);
    push(`- 核验状态：${evidenceMeta[c.verification].label}`);
    push(`- 产品定位：${c.positioning}`);
    push(`- 目标用户：${c.users}`);
    push(`- 核心问题：${c.problem}`);
    push("");
  });

  push("## 3. 各竞品核心功能分析");
  push("");
  competitors.forEach((c, idx) => {
    push(`### 3.${idx + 1} ${c.name}`);
    push("");
    push(`**核心功能**：${c.coreFeatures.join("；")}`);
    push("");
    push(`**辅助功能**：${c.auxFeatures.join("；")}`);
    push("");
    push(`**页面/模块**：${c.modules.join("、")}`);
    push("");
    push(`**企业级场景**：${statusMeta[c.enterprise.level].label}——${c.enterprise.note}`);
    push("");
    push(`**借鉴价值**：${c.borrow}`);
    push("");
    push("依据来源：");
    c.refs.forEach((r) => push(`- \`${r.path}\`（${evidenceMeta[r.level].label}）：${r.note}`));
    push("");
  });

  push("## 4. 产品业务流程对比");
  push("");
  push("| 产品 | 端到端流程 |");
  push("| --- | --- |");
  competitors.forEach((c) => push(`| ${c.name} | ${c.flow.join(" → ")} |`));
  push("");
  push("观察：核心审查类项目普遍止步于“报告生成”；ContractGuardian 出现人工确认雏形；企业管理类项目（Prism、Aakd）才把状态流转与履约跟踪纳入流程。LexGuard 应在 MVP 阶段即内置风险条目状态机，避免重走“只出报告不管处置”的老路。");
  push("");

  push("## 5. AI 技术实现对比");
  push("");
  competitors.forEach((c) => {
    push(`### ${c.name}`);
    push("");
    push("| 技术维度 | 研判结论 | 证据级别 |");
    push("| --- | --- | --- |");
    c.ai.forEach((a) => push(`| ${a.label} | ${a.value} | ${evidenceMeta[a.level].label} |`));
    push("");
  });
  push("共性结论：RAG 与条款抽取已被普遍覆盖；证据强制引用、引用一致性校验、量化效果评估是行业共同短板；风险评分多为宣称，缺少校准方法的公开证据。");
  push("");

  push("## 6. 技术架构分析");
  push("");
  push("| 产品 | 架构研判 |");
  push("| --- | --- |");
  competitors.forEach((c) => push(`| ${c.name} | ${c.architecture} |`));
  push("");
  push("LexGuard 推荐架构：文档解析服务 → 条款结构化层 → 规则引擎 / 模型推理双通道 → 融合与证据校验层 → 报告与工作流服务 → 规则库与评测集数据层。关键原则：证据校验作为独立中间层，任何未通过校验的模型输出不得进入报告。");
  push("");

  push("## 7. 竞品功能对比矩阵");
  push("");
  push("| 维度 | 说明 | " + productIds.map((p) => productShortNames[p]).join(" | ") + " |");
  push("| --- | --- | " + productIds.map(() => "---").join(" | ") + " |");
  matrixDimensions.forEach((d) => {
    push(`| ${d.name} | ${d.desc} | ${productIds.map((p) => statusMeta[d.cells[p]].label).join(" | ")} |`);
  });
  push("");
  push("注：标注为“未验证”的单元格表示当前环境缺少源码证据，须在联网环境核验后更新，不得作为功能不存在的结论。");
  push("");

  push("## 8. LexGuard AI 当前产品诊断");
  push("");
  diagnosis.forEach((d, i) => {
    push(`### 8.${i + 1} ${d.question}`);
    push("");
    push(`- 结论：${d.conclusion}`);
    push(`- 状态：${statusMeta[d.level].label}｜证据：${evidenceMeta[d.evidence].label}`);
    push(`- 建议：${d.advice}`);
    push("");
  });

  push("## 9. LexGuard AI 与竞品的差距");
  push("");
  gapAnalysis.forEach((g) => {
    push(`### ${g.title}`);
    push("");
    g.items.forEach((it) => push(`- ${it}`));
    push("");
  });
  push("最大竞争短板：证据链可信度与处置闭环不足，导致 AI 结论无法被法务直接采用，产品停留在“辅助参考”而非“业务系统”。");
  push("");

  push("## 10. 产品差异化机会");
  push("");
  opportunities.forEach((o) => {
    push(`### ${o.direction}`);
    push("");
    push(o.statement);
    push("");
    o.moves.forEach((m) => push(`- ${m}`));
    push("");
  });
  push("切入场景建议：以高风险条款专项审查（付款、违约、责任限制、知识产权、争议解决）为单点切入，做深证据与建议，再向规则库与履约闭环扩展，避免一开始就做大而全平台。");
  push("");

  push("## 11. MVP 功能优先级");
  push("");
  push("| 优先级 | 功能 | 说明 | 进入依据 |");
  push("| --- | --- | --- | --- |");
  mvpItems.forEach((m) => push(`| ${m.priority} | ${m.name} | ${m.desc} | ${m.basis} |`));
  push("");
  push("暂缓原则：深度 RAG 知识库、多级审批、效果看板、多组织权限列入 P2，待可信闭环与规则库跑通后再投入，避免分散主线资源。");
  push("");

  push("## 12. 下一阶段产品优化路线图");
  push("");
  roadmap.forEach((r) => {
    push(`### ${r.phase}（${r.period}）`);
    push("");
    push(`- 目标：${r.goal}`);
    push(`- 交付物：${r.deliverables.join("；")}`);
    push(`- 退出标准：${r.exitCriteria}`);
    push("");
  });

  push("## 13. 最终产品方向建议");
  push("");
  push("LexGuard AI 不应做“又一个合同问答工具”，而应定位为**以可核验证据为核心的企业合同风险闭环系统**：前端用高风险条款专项建立信任，中端用规则 + 模型双通道保证准确，后端用状态机与义务跟踪沉淀管理价值。");
  push("");
  push("### 最应该优先做好的三个能力");
  push("");
  topThreeCapabilities.forEach((t) => {
    push(`#### ${t.rank} ${t.title}`);
    push("");
    push(t.reason);
    push("");
  });
  push("---");
  push("");
  push("本报告为研究分析交付物，未修改任何现有代码与文件；下一步任务待确认后执行。");

  return lines.join("\n");
}

export function downloadMarkdown() {
  const blob = new Blob([buildMarkdown()], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "竞品研究与产品优化报告.md";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export async function copyMarkdown(): Promise<boolean> {
  const text = buildMarkdown();
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    try {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
      return true;
    } catch {
      return false;
    }
  }
}