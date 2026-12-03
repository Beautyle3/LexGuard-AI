import React, { useRef, useState } from "react";
import { Download, Copy, CheckCircle2, AlertCircle, Menu, X } from "lucide-react";
import Sidebar from "./components/Sidebar";
import CompetitorView, { type CompTab } from "./components/CompetitorView";
import MatrixView from "./components/MatrixView";
import {
  Overview,
  FlowCompare,
  AiCompare,
  ArchitectureView,
  DiagnosisView,
  GapsView,
  OpportunitiesView,
  MvpView,
  RoadmapView,
  ConclusionView,
} from "./components/Sections";
import { reportMeta } from "./data/report";
import { copyMarkdown, downloadMarkdown } from "./utils/markdown";

interface Toast {
  type: "success" | "error";
  text: string;
}

export default function App() {
  const [active, setActive] = useState("overview");
  const [compTab, setCompTab] = useState<CompTab>("features");
  const [toast, setToast] = useState<Toast | null>(null);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const contentRef = useRef<HTMLDivElement>(null);
  const toastTimer = useRef<number | null>(null);

  const showToast = (t: Toast) => {
    setToast(t);
    if (toastTimer.current) window.clearTimeout(toastTimer.current);
    toastTimer.current = window.setTimeout(() => setToast(null), 2600);
  };

  const navigate = (id: string) => {
    setActive(id);
    if (id === "features") setCompTab("features");
    setMobileNavOpen(false);
    if (contentRef.current) contentRef.current.scrollTo({ top: 0, behavior: "smooth" });
  };

  const handleCopy = async () => {
    const ok = await copyMarkdown();
    showToast(
      ok
        ? { type: "success", text: "报告 Markdown 已复制到剪贴板" }
        : { type: "error", text: "复制失败，请使用导出按钮下载文件" }
    );
  };

  const handleDownload = () => {
    downloadMarkdown();
    showToast({ type: "success", text: "已导出：竞品研究与产品优化报告.md" });
  };

  const renderView = () => {
    switch (active) {
      case "overview":
        return <Overview />;
      case "competitors":
        return (
          <CompetitorView
            tab="features"
            onTabChange={setCompTab}
            showTabs={false}
            index="02"
            title="竞品产品介绍"
            desc="八款开源竞品的产品定位、目标用户、核心问题与功能概览，结论按证据级别标注。"
          />
        );
      case "features":
        return (
          <CompetitorView
            tab={compTab}
            onTabChange={setCompTab}
            index="03"
            title="各竞品核心功能分析"
            desc="逐个竞品查看功能与定位、使用流程、AI 技术与架构依据，重点判断核心功能的实现深度。"
          />
        );
      case "flow":
        return <FlowCompare />;
      case "ai":
        return <AiCompare />;
      case "architecture":
        return <ArchitectureView />;
      case "matrix":
        return <MatrixView />;
      case "diagnosis":
        return <DiagnosisView />;
      case "gaps":
        return <GapsView />;
      case "opportunities":
        return <OpportunitiesView />;
      case "mvp":
        return <MvpView />;
      case "roadmap":
        return <RoadmapView />;
      case "conclusion":
        return <ConclusionView />;
      default:
        return <Overview />;
    }
  };

  return (
    <div className="app-shell">
      <div className={`sidebar-mask ${mobileNavOpen ? "show" : ""}`} onClick={() => setMobileNavOpen(false)} />
      <div className={`sidebar-wrap ${mobileNavOpen ? "open" : ""}`}>
        <button className="mobile-close" onClick={() => setMobileNavOpen(false)} aria-label="关闭导航">
          <X size={18} />
        </button>
        <Sidebar active={active} onNavigate={navigate} />
      </div>

      <main className="main-col">
        <header className="topbar">
          <button className="mobile-menu" onClick={() => setMobileNavOpen(true)} aria-label="打开导航">
            <Menu size={20} />
          </button>
          <div className="topbar-title">
            <strong>{reportMeta.title}</strong>
            <span>{reportMeta.version} · {reportMeta.date} · {reportMeta.owner}</span>
          </div>
          <div className="topbar-actions">
            <button className="ghost-btn" onClick={handleCopy}>
              <Copy size={15} /> 复制 Markdown
            </button>
            <button className="primary-btn" onClick={handleDownload}>
              <Download size={15} /> 导出报告
            </button>
          </div>
        </header>
        <div className="content" ref={contentRef}>
          <div className="page-content">{renderView()}</div>
        </div>
      </main>

      {toast ? (
        <div className={`toast ${toast.type}`}>
          {toast.type === "success" ? <CheckCircle2 size={17} /> : <AlertCircle size={17} />}
          {toast.text}
        </div>
      ) : null}
    </div>
  );
}