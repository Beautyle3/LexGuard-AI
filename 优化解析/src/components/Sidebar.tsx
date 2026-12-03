import React from "react";
import { ShieldCheck, FileSearch, Wrench } from "lucide-react";
import { navSections } from "../data/report";

interface SidebarProps {
  active: string;
  onNavigate: (id: string) => void;
}

const groupIcons: Record<string, React.ReactNode> = {
  总览: <ShieldCheck size={15} />,
  竞品研究: <FileSearch size={15} />,
  产品优化: <Wrench size={15} />,
};

export default function Sidebar({ active, onNavigate }: SidebarProps) {
  const groups = Array.from(new Set(navSections.map((s) => s.group)));
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark">LG</div>
        <div className="brand-text">
          <strong>LexGuard AI</strong>
          <span>竞品研究与产品优化</span>
        </div>
      </div>
      <nav className="side-nav">
        {groups.map((g) => (
          <div className="nav-group" key={g}>
            <div className="nav-group-title">
              {groupIcons[g]}
              {g}
            </div>
            {navSections
              .filter((s) => s.group === g)
              .map((s) => (
                <button
                  key={s.id}
                  className={`nav-item ${active === s.id ? "active" : ""}`}
                  onClick={() => onNavigate(s.id)}
                >
                  {s.label}
                </button>
              ))}
          </div>
        ))}
      </nav>
      <div className="sidebar-foot">报告版本 v1.0 · 2026-11-23</div>
    </aside>
  );
}