export type EvidenceLevel = "code" | "doc" | "inference" | "unverified";
export type ImplStatus = "implemented" | "partial" | "none" | "unverified";

export const evidenceMeta: Record<EvidenceLevel, { label: string; cls: string; hint: string }> = {
  code: { label: "代码验证", cls: "ev-code", hint: "已在源码中找到对应实现" },
  doc: { label: "文档描述", cls: "ev-doc", hint: "来自 README / 工作区文档，未经源码核验" },
  inference: { label: "研判推测", cls: "ev-infer", hint: "基于已知信息的产品研判，需进一步验证" },
  unverified: { label: "未验证", cls: "ev-unver", hint: "当前环境无法访问仓库，结论待核验" },
};

export const statusMeta: Record<ImplStatus, { label: string; cls: string }> = {
  implemented: { label: "已实现", cls: "st-implemented" },
  partial: { label: "部分实现", cls: "st-partial" },
  none: { label: "未实现", cls: "st-none" },
  unverified: { label: "未验证", cls: "st-unverified" },
};

export interface SourceRef {
  path: string;
  note: string;
  level: EvidenceLevel;
}

export interface Competitor {
  id: string;
  name: string;
  group: "core" | "enterprise";
  groupLabel: string;
  url: string;
  focus: string;
  verification: EvidenceLevel;
  positioning: string;
  users: string;
  problem: string;
  coreFeatures: string[];
  auxFeatures: string[];
  flow: string[];
  modules: string[];
  enterprise: { level: ImplStatus; note: string };
  ai: { label: string; value: string; level: EvidenceLevel }[];
  architecture: string;
  refs: SourceRef[];
  borrow: string;
}

export const competitors: Competitor[] = [
  {
    id: "legalRag",
    name: "Legal RAG",
    group: "core",
    groupLabel: "核心合同审查与 AI",
    url: "https://github.com/Drew-Z/legal-rag",
    focus: "法律知识库、RAG、合同审查",
    verification: "unverified",
    positioning: "面向法律科技开发者的 RAG 演示型项目，用检索增强方式为法律问答与合同审查提供知识支撑。",
    users: "法律科技开发者、小型技术团队、AI 应用学习者",
    problem: "通用大模型缺乏法律领域知识，回答无依据、易编造，无法直接用于合同场景。",
    coreFeatures: [
      "法律文档入库与分块（chunk）管理",
      "向量检索 + 知识库问答",
      "基于 Prompt 链的合同审查流程",
    ],
    auxFeatures: ["对话式交互界面", "示例知识数据集"],
    flow: ["上传/挂载法律文档", "文本分块与向量化", "用户提问或提交合同", "检索相关知识片段", "LLM 生成审查意见"],
    modules: ["文档入库模块", "向量检索模块", "问答/审查 Prompt 模块", "对话界面"],
    enterprise: { level: "none", note: "未见权限、租户、审批、审计等企业能力（待源码核验）。" },
    ai: [
      { label: "文档解析", value: "以文本类输入为主，PDF/OCR 能力未见明确实现", level: "unverified" },
      { label: "RAG 检索", value: "向量嵌入 + 相似度检索，为回答提供知识片段", level: "doc" },
      { label: "风险识别", value: "依赖 Prompt 约束，无独立规则引擎与评分机制", level: "inference" },
      { label: "防幻觉", value: "未见引用校验或强制溯源机制", level: "unverified" },
    ],
    architecture: "典型 Python 单体演示架构：应用层 + 向量库 + LLM API，缺少服务化分层与持久化设计（待核验）。",
    refs: [
      { path: "README.md", note: "项目定位、RAG 流程与功能宣称", level: "doc" },
      { path: "src/（目录结构待核验）", note: "入库、检索、Prompt 调用的实际实现路径", level: "unverified" },
    ],
    borrow: "知识库分块与检索的基础思路可参考，但不能直接满足企业级证据可信要求。",
  },
  {
    id: "clauseLens",
    name: "ClauseLens",
    group: "core",
    groupLabel: "核心合同审查与 AI",
    url: "https://github.com/Volodymyr4K/clauselens",
    focus: "条款识别、风险判断、效果评估",
    verification: "unverified",
    positioning: "聚焦合同条款级分析的工具型项目，强调条款抽取、风险标签与模型效果评估闭环。",
    users: "法务运营人员、AI 模型评测人员、合同分析团队",
    problem: "AI 审查结果好坏无法量化，条款级风险缺少准确率、召回率等可度量指标。",
    coreFeatures: [
      "条款抽取与分类标注",
      "条款级风险判断与标签",
      "评测集与准确率/召回率评估",
    ],
    auxFeatures: ["评估结果展示", "样本对比视图"],
    flow: ["导入合同文本", "条款切分与分类", "模型输出风险标签", "对照标注集评测", "输出指标报告"],
    modules: ["条款识别模块", "风险判断模块", "评测指标模块", "样本管理"],
    enterprise: { level: "none", note: "偏工具属性，企业流程与多用户能力未见体现（待核验）。" },
    ai: [
      { label: "条款提取", value: "以条款为单位切分并分类，是其核心主线", level: "doc" },
      { label: "风险判断", value: "条款级标签判定，分级机制细节待核验", level: "unverified" },
      { label: "效果评估", value: "宣称支持准确率、召回率等指标，最值得借鉴的方向", level: "doc" },
      { label: "评分机制", value: "未见量化评分模型的完整实现证据", level: "unverified" },
    ],
    architecture: "以推理流水线 + 评测脚本为核心的轻量结构，工程化与数据库设计较弱（待核验）。",
    refs: [
      { path: "README.md", note: "条款识别与效果评估的功能描述", level: "doc" },
      { path: "eval/ 或评测脚本（待核验）", note: "指标计算逻辑与标注集格式", level: "unverified" },
    ],
    borrow: "把“评估指标体系”作为产品能力而非内部脚本，是 LexGuard 建立可信度的重要借鉴点。",
  },
  {
    id: "contractGuardian",
    name: "ContractGuardian",
    group: "core",
    groupLabel: "核心合同审查与 AI",
    url: "https://github.com/Tigierre/contractguardian",
    focus: "风险报告、法律依据、用户确认",
    verification: "unverified",
    positioning: "以风险报告为中心的合同审查项目，强调法律依据引用与用户对 AI 结果的确认动作。",
    users: "企业法务、合同管理员、中小企业经营者",
    problem: "AI 给出的风险结论缺少依据，且法务无法对结果负责，机器结论与人工决策断裂。",
    coreFeatures: [
      "结构化风险报告生成",
      "风险条目关联法律依据",
      "用户确认/驳回的人机协同动作",
    ],
    auxFeatures: ["合同列表页", "报告导出（待核验）"],
    flow: ["上传合同", "AI 生成风险条目", "条目挂载法律依据", "用户逐条确认或驳回", "形成最终报告"],
    modules: ["报告生成模块", "依据引用模块", "用户确认模块", "合同管理列表"],
    enterprise: { level: "partial", note: "出现人工确认闭环雏形，但审批流、角色权限未见证据。" },
    ai: [
      { label: "风险解释", value: "报告体强调风险原因与法律依据并列呈现", level: "doc" },
      { label: "防幻觉", value: "通过“用户确认”兜底，但未见引用自动校验", level: "inference" },
      { label: "模型调用", value: "LLM API 调用方式与 Prompt 细节待核验", level: "unverified" },
      { label: "证据定位", value: "法律依据引用存在，合同原文定位粒度未知", level: "unverified" },
    ],
    architecture: "前后端分离的小型应用结构，报告数据模型是核心，测试与部署完善度未知。",
    refs: [
      { path: "README.md", note: "风险报告与用户确认流程描述", level: "doc" },
      { path: "报告相关模型/接口（待核验）", note: "确认状态字段与依据关联方式", level: "unverified" },
    ],
    borrow: "“AI 提议—人工确认”的状态流转应直接进入 LexGuard 的 MVP 工作流设计。",
  },
  {
    id: "lexReviewer",
    name: "LexReviewer",
    group: "core",
    groupLabel: "核心合同审查与 AI",
    url: "https://github.com/LexStack-AI/LexReviewer",
    focus: "原文证据溯源、混合检索",
    verification: "unverified",
    positioning: "强调可溯源审查的合同 AI 项目，通过混合检索提升证据召回与定位能力。",
    users: "对合规要求较高的企业法务、法律科技产品团队",
    problem: "纯向量检索召回不稳定，AI 意见无法回到合同原文，难以审计与追责。",
    coreFeatures: [
      "合同原文证据定位与引用",
      "BM25/关键词 + 向量的混合检索",
      "审查意见与证据片段关联",
    ],
    auxFeatures: ["检索结果调试视图（推测）", "知识库管理"],
    flow: ["合同解析入库", "构建关键词与向量双索引", "审查时混合召回证据", "意见绑定原文片段", "输出带引用结果"],
    modules: ["混合检索模块", "证据溯源模块", "审查编排模块", "知识库模块"],
    enterprise: { level: "partial", note: "溯源能力具备企业化潜力，但组织/流程类能力未见证据。" },
    ai: [
      { label: "混合检索", value: "关键词与向量双通道召回，是其宣称的核心差异点", level: "doc" },
      { label: "原文定位", value: "意见与原文片段绑定，定位精度与坐标体系待核验", level: "unverified" },
      { label: "防幻觉", value: "强制引用机制方向正确，是否有引用一致性校验未知", level: "inference" },
      { label: "RAG", value: "检索链路相对完整，知识库构建细节待核验", level: "unverified" },
    ],
    architecture: "检索服务化倾向明显，索引层与推理层分离；具体数据库与 API 设计待源码核验。",
    refs: [
      { path: "README.md", note: "混合检索与证据溯源的产品宣称", level: "doc" },
      { path: "retrieval/ 相关目录（待核验）", note: "BM25 与向量融合策略、引用数据结构", level: "unverified" },
    ],
    borrow: "混合检索 + 强制原文引用，是 LexGuard“证据可靠性”主线最直接的技术参照。",
  },
  {
    id: "prism",
    name: "Prism Legal OS",
    group: "enterprise",
    groupLabel: "企业级合同管理与工作流",
    url: "https://github.com/FuturixAI-and-Quantum-Works/Prism-Legal-OS",
    focus: "B 端产品架构、合同审查工作流",
    verification: "unverified",
    positioning: "以“Legal OS”为概念的平台型项目，试图用操作系统式架构整合法律工作流与多个功能模块。",
    users: "中大型企业法务部、法律运营团队",
    problem: "单点 AI 工具无法嵌入企业真实合同流程，工具越多数据越割裂。",
    coreFeatures: [
      "多模块平台化架构",
      "合同审查工作流编排",
      "案件/合同等多对象管理（宣称）",
    ],
    auxFeatures: ["仪表盘与工作台", "集成与扩展接口（待核验）"],
    flow: ["工作台接收任务", "进入审查工作流", "多模块协同处理", "状态流转与归档", "管理层视图汇总"],
    modules: ["工作台", "工作流引擎", "审查模块", "对象管理模块", "集成层"],
    enterprise: { level: "partial", note: "架构叙事最企业化，但模块完成度与真实可用性高度存疑，须逐模块核验。" },
    ai: [
      { label: "AI 能力", value: "AI 更像平台中的一个模块，而非独立审查内核", level: "inference" },
      { label: "模型调用", value: "是否统一模型网关、有无降级策略未知", level: "unverified" },
      { label: "RAG/知识库", value: "文档宣称覆盖，实际实现深度待核验", level: "unverified" },
    ],
    architecture: "平台化分层 + 工作流编排是主要参考点；需警惕“大而全但空壳”的风险。",
    refs: [
      { path: "README.md / docs/", note: "平台架构与工作流的蓝图描述", level: "doc" },
      { path: "各模块目录（待核验）", note: "区分真实实现与规划中的空模块", level: "unverified" },
    ],
    borrow: "借鉴工作流状态机与模块边界设计，不复制其大而全的平台叙事。",
  },
  {
    id: "aakd",
    name: "Aakd",
    group: "enterprise",
    groupLabel: "企业级合同管理与工作流",
    url: "https://github.com/aaked-app/aakd",
    focus: "合同义务管理、责任人、到期提醒",
    verification: "unverified",
    positioning: "聚焦合同签署后管理（post-contract）的项目，把合同义务变成可分派、可追踪的任务。",
    users: "合同履约经理、采购/销售运营、法务合规团队",
    problem: "多数产品止于“审查 + 签署”，付款、交付、续约等义务无人跟踪，企业实际损失发生在履约期。",
    coreFeatures: [
      "合同义务条目化管理",
      "责任人分派",
      "到期/续约提醒",
    ],
    auxFeatures: ["合同台账", "通知集成（待核验）"],
    flow: ["合同录入/义务提取", "生成义务任务", "分派责任人与截止日", "到期提醒与催办", "履约状态关闭"],
    modules: ["义务台账", "责任人管理", "提醒/日历模块", "合同档案"],
    enterprise: { level: "partial", note: "命中真实企业场景，但多角色权限与审计能力未见证据。" },
    ai: [
      { label: "义务提取", value: "是否由 AI 自动抽取义务条款待核验，可能以人工录入为主", level: "unverified" },
      { label: "提醒机制", value: "基于截止日期的规则化通知，业务逻辑重于模型能力", level: "inference" },
    ],
    architecture: "数据模型围绕义务/任务/日期设计，是履约管理类产品的典型结构；具体技术栈待核验。",
    refs: [
      { path: "README.md", note: "义务管理与提醒的场景描述", level: "doc" },
      { path: "数据模型/任务表（待核验）", note: "义务、责任人、截止日的字段设计", level: "unverified" },
    ],
    borrow: "LexGuard 二期可把“风险义务化”——高风险条款自动生成跟踪任务，形成审查到履约的闭环。",
  },
  {
    id: "openContracts",
    name: "OpenContracts",
    group: "enterprise",
    groupLabel: "企业级合同管理与工作流",
    url: "https://github.com/Open-Source-Legal/OpenContracts",
    focus: "法律文档管理、标注、结构化提取",
    verification: "unverified",
    positioning: "开源法律文档管理平台，强调文档库、人工标注与结构化数据提取，偏“数据底座”。",
    users: "法律数据团队、企业文档管理部门、法律 AI 训练团队",
    problem: "非结构化法律文档无法沉淀为可检索、可训练、可审计的数据资产。",
    coreFeatures: [
      "法律文档集中管理与索引",
      "文档/条款级人工标注",
      "结构化字段提取 pipeline",
    ],
    auxFeatures: ["标注协作", "数据集导出", "权限管理（宣称）"],
    flow: ["文档批量导入", "解析与结构化提取", "人工标注校正", "入库检索与复用", "导出数据集"],
    modules: ["文档库", "标注工作台", "提取管道", "检索与导出", "用户与权限"],
    enterprise: { level: "partial", note: "文档管理与标注体系最接近企业级，审查智能与流程编排非其重点。" },
    ai: [
      { label: "结构化提取", value: "文档级/字段级提取是主线，模型与规则的组合方式待核验", level: "doc" },
      { label: "标注体系", value: "人工标注可直接转化为评测集与微调数据，价值高", level: "inference" },
      { label: "OCR", value: "扫描件处理能力未见明确证据", level: "unverified" },
    ],
    architecture: "相对完整的前后端 + 数据库平台形态，数据模型设计值得专门研读（待核验）。",
    refs: [
      { path: "README.md / docs", note: "文档管理、标注与提取的能力说明", level: "doc" },
      { path: "backend 模型层（待核验）", note: "文档、标注、提取结果的表结构", level: "unverified" },
    ],
    borrow: "标注—校正—回流的数据闭环思路，可用于 LexGuard 规则库与评测集的持续建设。",
  },
  {
    id: "hermes",
    name: "Hermes Legal",
    group: "enterprise",
    groupLabel: "企业级合同管理与工作流",
    url: "https://github.com/Lethe044/hermes-legal",
    focus: "风险评分、修改建议、版本比较",
    verification: "unverified",
    positioning: "面向合同谈判场景的审查辅助项目，覆盖评分、改写建议与版本 diff。",
    users: "法务谈判人员、合同审核岗、商务团队",
    problem: "审查意见停留在“有风险”，业务方不知道怎么改；多版本谈判稿之间差异难以核对。",
    coreFeatures: [
      "合同/条款风险评分",
      "条款级修改建议",
      "合同版本比较",
    ],
    auxFeatures: ["风险摘要", "建议话术库（推测）"],
    flow: ["导入合同版本", "AI 评分并给出修改建议", "谈判产生新版本", "版本 diff 核对变更", "确认风险是否消除"],
    modules: ["评分模块", "建议生成模块", "版本对比模块", "合同档案"],
    enterprise: { level: "partial", note: "覆盖谈判环节关键动作，企业规则与流程能力未见证据。" },
    ai: [
      { label: "风险评分", value: "宣称具备量化评分，权重与校准方法待核验", level: "doc" },
      { label: "修改建议", value: "条款改写是核心交互，建议是否绑定原文与依据未知", level: "unverified" },
      { label: "版本比较", value: "文本 diff 工程可行性高，是差异化体验的重要参考", level: "inference" },
    ],
    architecture: "评分服务 + 文本 diff 服务的组合结构；与文档管理的耦合方式待核验。",
    refs: [
      { path: "README.md", note: "评分、建议与版本比较的功能宣称", level: "doc" },
      { path: "score/diff 相关模块（待核验）", note: "评分算法与 diff 实现", level: "unverified" },
    ],
    borrow: "“风险评分 + 可直接采纳的修改话术 + 版本 diff”是结果可执行性的完整样板，建议分期吸收。",
  },
];

export interface MatrixDimension {
  key: string;
  name: string;
  desc: string;
  cells: Record<string, ImplStatus>;
}

const P: ImplStatus = "partial";
const U: ImplStatus = "unverified";
const N: ImplStatus = "none";
const I: ImplStatus = "implemented";

export const productIds = [
  "legalRag",
  "clauseLens",
  "contractGuardian",
  "lexReviewer",
  "prism",
  "aakd",
  "openContracts",
  "hermes",
  "lexguard",
];

export const productShortNames: Record<string, string> = {
  legalRag: "Legal RAG",
  clauseLens: "ClauseLens",
  contractGuardian: "ContractGuardian",
  lexReviewer: "LexReviewer",
  prism: "Prism Legal OS",
  aakd: "Aakd",
  openContracts: "OpenContracts",
  hermes: "Hermes Legal",
  lexguard: "LexGuard AI",
};

export const matrixDimensions: MatrixDimension[] = [
  {
    key: "document",
    name: "文档处理",
    desc: "合同上传、PDF 解析、OCR",
    cells: { legalRag: U, clauseLens: U, contractGuardian: P, lexReviewer: P, prism: U, aakd: U, openContracts: P, hermes: U, lexguard: P },
  },
  {
    key: "clause",
    name: "条款识别",
    desc: "条款提取、分类、结构化",
    cells: { legalRag: P, clauseLens: P, contractGuardian: P, lexReviewer: P, prism: U, aakd: U, openContracts: P, hermes: P, lexguard: P },
  },
  {
    key: "risk",
    name: "风险识别",
    desc: "风险发现、风险分级、评分",
    cells: { legalRag: P, clauseLens: P, contractGuardian: P, lexReviewer: U, prism: U, aakd: N, openContracts: N, hermes: P, lexguard: P },
  },
  {
    key: "explain",
    name: "风险解释",
    desc: "风险原因、影响分析",
    cells: { legalRag: U, clauseLens: U, contractGuardian: P, lexReviewer: U, prism: U, aakd: N, openContracts: N, hermes: P, lexguard: P },
  },
  {
    key: "evidence",
    name: "证据溯源",
    desc: "原文定位、法律依据引用",
    cells: { legalRag: U, clauseLens: N, contractGuardian: P, lexReviewer: P, prism: U, aakd: N, openContracts: U, hermes: U, lexguard: P },
  },
  {
    key: "suggestion",
    name: "修改建议",
    desc: "条款修改、风险缓解建议",
    cells: { legalRag: U, clauseLens: U, contractGuardian: U, lexReviewer: U, prism: U, aakd: N, openContracts: N, hermes: P, lexguard: P },
  },
  {
    key: "rules",
    name: "企业规则",
    desc: "自定义审查标准、规则库",
    cells: { legalRag: N, clauseLens: N, contractGuardian: N, lexReviewer: U, prism: U, aakd: P, openContracts: U, hermes: U, lexguard: P },
  },
  {
    key: "knowledge",
    name: "知识管理",
    desc: "法律知识库、RAG",
    cells: { legalRag: P, clauseLens: N, contractGuardian: U, lexReviewer: P, prism: U, aakd: N, openContracts: U, hermes: N, lexguard: U },
  },
  {
    key: "contractMgmt",
    name: "合同管理",
    desc: "历史合同、版本比较",
    cells: { legalRag: N, clauseLens: N, contractGuardian: P, lexReviewer: N, prism: P, aakd: P, openContracts: P, hermes: P, lexguard: P },
  },
  {
    key: "workflow",
    name: "业务流程",
    desc: "人工复核、审批、处理记录",
    cells: { legalRag: N, clauseLens: N, contractGuardian: P, lexReviewer: N, prism: P, aakd: P, openContracts: U, hermes: U, lexguard: P },
  },
  {
    key: "postMgmt",
    name: "后续管理",
    desc: "合同义务、责任人、到期提醒",
    cells: { legalRag: N, clauseLens: N, contractGuardian: N, lexReviewer: N, prism: U, aakd: P, openContracts: N, hermes: N, lexguard: N },
  },
  {
    key: "eval",
    name: "AI 效果评估",
    desc: "准确率、召回率、误报率、漏报率",
    cells: { legalRag: N, clauseLens: P, contractGuardian: N, lexReviewer: N, prism: N, aakd: N, openContracts: U, hermes: U, lexguard: N },
  },
  {
    key: "arch",
    name: "企业级架构",
    desc: "权限、租户、审计、服务化",
    cells: { legalRag: N, clauseLens: N, contractGuardian: U, lexReviewer: U, prism: P, aakd: U, openContracts: P, hermes: U, lexguard: P },
  },
];

export interface DiagnosisItem {
  question: string;
  conclusion: string;
  level: ImplStatus;
  evidence: EvidenceLevel;
  advice: string;
}

export const diagnosis: DiagnosisItem[] = [
  {
    question: "当前实际实现了哪些功能？",
    conclusion: "依据 PRD v1.0、原型说明与需求池，已规划并部分落地：合同上传与解析、条款抽取、AI 风险识别、风险报告、规则引擎雏形与人工确认入口；完整度以代码核验为准。",
    level: "partial",
    evidence: "doc",
    advice: "建立“文档宣称—代码实现—线上可用”三栏功能台账，逐项消歧。",
  },
  {
    question: "产品业务流程是否完整？",
    conclusion: "主链路“上传→审查→报告”已成型，但报告之后的确认、分派、整改、关闭、归档缺乏完整状态机，流程在最关键的处置环节断裂。",
    level: "partial",
    evidence: "doc",
    advice: "以风险条目为中心设计状态机：待确认→已确认/已忽略→整改中→已关闭。",
  },
  {
    question: "模块划分是否合理？",
    conclusion: "文档、审查、报告、规则四大模块边界基本清晰，但规则引擎与 AI 审查存在职责交叉，知识管理模块定位偏模糊。",
    level: "partial",
    evidence: "doc",
    advice: "明确“规则管确定性、模型管语义理解”的边界，知识管理服务于证据与依据，不做泛化问答。",
  },
  {
    question: "是否存在功能重复？",
    conclusion: "风险识别在规则引擎与大模型两条路径上存在重复输出，缺少融合与去重策略，可能导致同一风险被重复提示。",
    level: "partial",
    evidence: "inference",
    advice: "设计双通道融合层：规则命中优先且必须出证，模型结果补充语义类风险并强制引用。",
  },
  {
    question: "规则引擎和大模型的职责是否清晰？",
    conclusion: "当前以文档描述看职责边界尚未制度化：哪些风险必须规则判定、哪些交给模型、冲突时谁优先，缺少明确规范。",
    level: "partial",
    evidence: "doc",
    advice: "输出《规则与模型分工规范》，高风险合规项（如管辖、违约金上限）规则优先，缺失类/语义类风险模型优先。",
  },
  {
    question: "AI 风险识别是否有可靠的判断依据？",
    conclusion: "报告已要求解释风险原因，但“依据”是否结构化、是否可回溯到企业规则或法律条文，证据不足，存在模型自由发挥空间。",
    level: "partial",
    evidence: "doc",
    advice: "每条风险强制绑定三要素：合同原文片段 + 命中规则/法律依据 + 置信度，缺一不展示。",
  },
  {
    question: "是否能定位合同原文证据？",
    conclusion: "原型说明中出现原文定位设计，但定位粒度（页/段/字符偏移）、引用一致性校验、扫描件场景均待代码核验。",
    level: "partial",
    evidence: "doc",
    advice: "统一证据坐标模型（文档 ID + 页码 + 字符区间），并增加引用片段与原文的自动比对校验。",
  },
  {
    question: "风险报告是否具有实际业务价值？",
    conclusion: "报告结构完整，但偏“展示导向”：缺少风险等级排序、业务影响量化、可直接采纳的修改话术与处置动作，业务方拿到后仍需二次加工。",
    level: "partial",
    evidence: "doc",
    advice: "报告按风险等级排序，每条提供“影响—依据—建议话术—处置按钮”四件套。",
  },
  {
    question: "是否有人工确认和审核机制？",
    conclusion: "存在人工确认入口设计，但未见多级审核、驳回原因留痕、确认结果反哺模型/规则的闭环证据。",
    level: "partial",
    evidence: "doc",
    advice: "MVP 先做单级确认与驳回留痕，二期再引入多级审批；确认数据回流为评测集与规则优化输入。",
  },
  {
    question: "当前最需要解决的产品问题是什么？",
    conclusion: "不是功能数量，而是可信度：证据链不完整、规则与模型职责不清、处置闭环缺失，导致法务不敢直接采用 AI 结论。",
    level: "partial",
    evidence: "inference",
    advice: "把“可核验的证据 + 清晰的人机分工 + 可追踪的处置闭环”作为下一阶段的唯一主线。",
  },
];

export interface GapGroup {
  title: string;
  items: string[];
}

export const gapAnalysis: GapGroup[] = [
  {
    title: "已被竞品覆盖的能力",
    items: [
      "RAG 知识库问答（Legal RAG、LexReviewer）",
      "条款抽取与分类（ClauseLens、OpenContracts）",
      "风险报告与法律依据呈现（ContractGuardian）",
      "风险评分与修改建议（Hermes Legal）",
      "文档管理与结构化提取（OpenContracts）",
      "工作流编排与平台架构（Prism Legal OS）",
      "履约义务与提醒（Aakd）",
    ],
  },
  {
    title: "值得借鉴的功能与设计",
    items: [
      "LexReviewer：关键词 + 向量混合检索，证据召回更稳",
      "ContractGuardian：AI 提议—人工确认的状态流转",
      "ClauseLens：把准确率/召回率评估做成产品化能力",
      "Hermes Legal：评分 + 修改话术 + 版本 diff 的谈判闭环",
      "OpenContracts：标注校正回流，持续喂养规则与评测集",
      "Aakd：高风险义务转化为带责任人和截止日的任务",
    ],
  },
  {
    title: "没有必要重复开发的方向",
    items: [
      "通用法律问答机器人：与合同审查主业无关，且同质化严重",
      "大而全的 Legal OS 平台外壳：空壳模块会拖垮交付节奏",
      "自研向量数据库/基础 OCR 引擎：采用成熟组件即可",
      "脱离合同场景的泛知识库：维护成本高、业务价值低",
    ],
  },
  {
    title: "仍未被很好解决的业务问题",
    items: [
      "AI 结论的证据可信度：引用是否真实、是否与原文一致，普遍缺少自动校验",
      "企业个性化审查标准：行业、公司、合同类型不同，通用规则无法直接用",
      "审查后的处置闭环：风险被发现后由谁处理、何时关闭、是否复发，缺乏追踪",
      "效果可度量：误报率/漏报率没有沉淀，法务无法建立对系统的信任曲线",
    ],
  },
];

export interface Opportunity {
  direction: string;
  statement: string;
  moves: string[];
}

export const opportunities: Opportunity[] = [
  {
    direction: "审查准确性",
    statement: "不追求“查出更多问题”，而追求“查出真正影响业务的风险”，用规则 + 模型双通道降低误报与漏报。",
    moves: [
      "高风险条款清单制：付款、违约、责任限制、知识产权、管辖、保密等优先做深",
      "规则命中类风险零漏报目标，模型类风险带置信度展示",
      "建立企业级评测集，按合同类型分别统计准确率/召回率",
    ],
  },
  {
    direction: "证据可靠性",
    statement: "每条风险必须可验证：定位得到原文、引用得到依据、校验通过才展示。",
    moves: [
      "统一证据坐标：文档 ID + 页码 + 字符区间 + 原文摘录",
      "引用一致性自动校验，检测模型编造或错引",
      "法律依据库与企业规则库双来源，标注依据级别",
    ],
  },
  {
    direction: "结果可执行性",
    statement: "让业务方看完报告就知道怎么做，而不是再开一份 Word 自己写意见。",
    moves: [
      "风险卡片四件套：业务影响、原文证据、修改话术、处置按钮",
      "一键采纳建议生成修订稿，版本 diff 可核对",
      "风险等级排序与处置 SLA，高风险项强制人工确认",
    ],
  },
  {
    direction: "企业管理能力",
    statement: "从“单次审查工具”升级为“企业风险记录系统”，规则、流程、记录持续沉淀。",
    moves: [
      "企业规则库可视化维护，规则变更留痕可回滚",
      "风险条目状态机与处理记录全留痕",
      "高风险条款义务化，自动生成责任人与截止日任务",
    ],
  },
];

export interface MvpItem {
  priority: "P0" | "P1" | "P2";
  name: string;
  desc: string;
  basis: string;
}

export const mvpItems: MvpItem[] = [
  { priority: "P0", name: "合同上传与解析（PDF/Word）", desc: "文本提取 + 页码/段落坐标，扫描件 OCR 可先标记限制", basis: "所有后续能力的地基" },
  { priority: "P0", name: "条款抽取与结构化", desc: "按条款切分、分类、建立条款级数据模型", basis: "风险定位与证据坐标的载体" },
  { priority: "P0", name: "规则 + AI 双通道风险识别", desc: "规则管确定性合规项，模型管语义类风险，融合去重", basis: "准确性的核心保障" },
  { priority: "P0", name: "原文证据定位与引用校验", desc: "字符级坐标 + 原文摘录 + 引用一致性校验", basis: "可信度生命线，差异化首选" },
  { priority: "P0", name: "风险报告 2.0", desc: "等级排序、原因影响、依据、修改话术四件套", basis: "结果可执行性的最小闭环" },
  { priority: "P0", name: "人工确认与状态流转", desc: "确认/驳回/留痕，风险条目状态机", basis: "法务担责与闭环的前提" },
  { priority: "P1", name: "企业规则库管理", desc: "规则可视化增删改、版本留痕、按合同类型生效", basis: "企业个性化与续费壁垒" },
  { priority: "P1", name: "历史合同与审查记录", desc: "合同台账、历史报告检索、风险趋势统计", basis: "管理视角与数据沉淀" },
  { priority: "P1", name: "版本比较", desc: "两版合同 diff，风险是否消除可核对", basis: "谈判场景高频刚需" },
  { priority: "P1", name: "义务/责任人/到期提醒", desc: "高风险条款生成履约任务与提醒", basis: "审查到履约的闭环延伸" },
  { priority: "P2", name: "深度 RAG 法律知识库", desc: "混合检索 + 依据库，服务于风险解释而非泛问答", basis: "在证据链路稳定后再加码" },
  { priority: "P2", name: "多级审批流", desc: "按金额/风险等级分派审批节点", basis: "单级确认跑通后再复杂化" },
  { priority: "P2", name: "AI 效果评估看板", desc: "准确率、召回率、误报/漏报按版本追踪", basis: "需要标注数据积累，延后建设" },
  { priority: "P2", name: "多组织权限与审计日志", desc: "角色、租户、操作审计", basis: "规模化销售阶段再完善" },
];

export interface RoadmapPhase {
  phase: string;
  period: string;
  goal: string;
  deliverables: string[];
  exitCriteria: string;
}

export const roadmap: RoadmapPhase[] = [
  {
    phase: "Phase 0 · 基线核验",
    period: "第 0–1 个月",
    goal: "摸清真实家底与竞品代码事实，停止基于文档幻觉的决策。",
    deliverables: ["8 个竞品源码核验清单", "LexGuard 功能实现台账（文档/代码/线上三栏）", "高风险条款清单与评测集 v0"],
    exitCriteria: "所有竞品结论去除“未验证”或明确保留标记，内部功能台账完成评审。",
  },
  {
    phase: "Phase 1 · 可信 MVP",
    period: "第 1–3 个月",
    goal: "打通“上传—审查—证据—报告—确认”最小可信闭环。",
    deliverables: ["解析与条款结构化", "双通道风险识别融合层", "证据坐标与引用校验", "风险报告 2.0", "人工确认状态机"],
    exitCriteria: "100% 展示中的风险带原文证据；高风险条款规则命中率达成预设阈值；3 家种子客户试用。",
  },
  {
    phase: "Phase 2 · 企业化增强",
    period: "第 3–6 个月",
    goal: "让系统进入企业真实管理流程，形成续费壁垒。",
    deliverables: ["企业规则库可视化", "历史台账与趋势统计", "版本比较", "义务任务与到期提醒", "处理记录全留痕"],
    exitCriteria: "客户可自主维护规则；风险处置闭环跑通至少一个完整合同周期。",
  },
  {
    phase: "Phase 3 · 知识资产与度量",
    period: "第 6–12 个月",
    goal: "把审查数据沉淀为企业资产，用指标证明业务价值。",
    deliverables: ["混合检索知识库", "效果评估看板", "标注数据回流管道", "多级审批与审计", "多组织权限"],
    exitCriteria: "按合同类型输出误报/漏报指标；客户留存与规则复用率达到商业化目标。",
  },
];

export const topThreeCapabilities = [
  {
    rank: "01",
    title: "可核验的证据溯源能力",
    reason:
      "企业法务不敢用 AI 的根本原因是“无法判断结论是否可信”。字符级原文定位、法律/规则依据引用与引用一致性校验，是把 AI 输出从“参考消息”变成“可审计结论”的前提，也是竞品普遍只做了一半、LexGuard 最有机会建立壁垒的方向。",
  },
  {
    rank: "02",
    title: "规则引擎与大模型协同的准确识别",
    reason:
      "纯模型方案在合规红线场景不稳定，纯规则方案又覆盖不了语义类风险。明确“规则管确定性、模型管语义、冲突有优先级”的双通道机制，并配套企业可维护的规则库，才能同时满足准确性与个性化，这是产品价值的内核。",
  },
  {
    rank: "03",
    title: "风险处置闭环工作流",
    reason:
      "查出风险只是成本，处理风险才产生价值。人工确认、状态流转、处理留痕、义务任务与到期跟踪，让每条风险都有责任人、有截止日、有结局。闭环数据同时反哺规则与评测集，使产品越用越准，形成数据驱动的竞争壁垒。",
  },
];

export const navSections = [
  { id: "overview", label: "研究背景与目的", group: "总览" },
  { id: "competitors", label: "竞品产品介绍", group: "竞品研究" },
  { id: "features", label: "核心功能分析", group: "竞品研究" },
  { id: "flow", label: "业务流程对比", group: "竞品研究" },
  { id: "ai", label: "AI 技术实现对比", group: "竞品研究" },
  { id: "architecture", label: "技术架构分析", group: "竞品研究" },
  { id: "matrix", label: "功能对比矩阵", group: "竞品研究" },
  { id: "diagnosis", label: "LexGuard 产品诊断", group: "产品优化" },
  { id: "gaps", label: "差距分析", group: "产品优化" },
  { id: "opportunities", label: "差异化机会", group: "产品优化" },
  { id: "mvp", label: "MVP 功能优先级", group: "产品优化" },
  { id: "roadmap", label: "优化路线图", group: "产品优化" },
  { id: "conclusion", label: "最终方向建议", group: "产品优化" },
];

export const reportMeta = {
  title: "LexGuard AI 竞品研究与产品优化分析报告",
  version: "v1.0",
  date: "2026-11-23",
  owner: "AI 产品经理 · 产品研究组",
  scopeNote:
    "本报告生成环境无法直连 GitHub 仓库与外部链接，竞品结论基于任务书、工作区文档（PRD v1.0、原型说明、需求池、行业研究笔记等）与公开可得信息整理。所有结论按“代码验证 / 文档描述 / 研判推测 / 未验证”四级标注；对比矩阵中的“未验证”表示尚无源码证据，不代表功能不存在。后续须在可联网环境中按源码路径逐项核验。",
};