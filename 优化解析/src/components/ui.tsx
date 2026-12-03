import React from "react";
import { evidenceMeta, statusMeta, type EvidenceLevel, type ImplStatus } from "../data/report";

export function EvidenceTag({ level }: { level: EvidenceLevel }) {
  const meta = evidenceMeta[level];
  return (
    <span className={`evidence-tag ${meta.cls}`} title={meta.hint}>
      {meta.label}
    </span>
  );
}

export function StatusBadge({ status }: { status: ImplStatus }) {
  const meta = statusMeta[status];
  return (
    <span className={`status-badge ${meta.cls}`}>
      <span className="status-dot" />
      {meta.label}
    </span>
  );
}

export function Card({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <section className={`card ${className}`}>{children}</section>;
}

export function SectionHeader({
  index,
  title,
  desc,
}: {
  index: string;
  title: string;
  desc?: string;
}) {
  return (
    <header className="section-header">
      <div className="section-index">{index}</div>
      <div>
        <h2>{title}</h2>
        {desc ? <p className="section-desc">{desc}</p> : null}
      </div>
    </header>
  );
}

export function EmptyState({ text }: { text: string }) {
  return <div className="empty-state">{text}</div>;
}