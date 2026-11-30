import React from "react";

export const StatusDot: React.FC<{ tone?: "cyan" | "success" | "warning" | "danger" | "muted" }> = ({
  tone = "cyan",
}) => <span className={`status-dot status-dot-${tone}`} aria-hidden="true" />;

export const KpiCard: React.FC<{
  label: string;
  value: string | number;
  sublabel?: string;
  tone?: "cyan" | "success" | "warning" | "danger" | "muted";
}> = ({ label, value, sublabel, tone = "cyan" }) => (
  <div className="kpi-card">
    <div className="kpi-card-top">
      <span className="kpi-card-label">{label}</span>
      <StatusDot tone={tone} />
    </div>
    <div className="kpi-card-value">{value}</div>
    {sublabel && <div className="kpi-card-sub">{sublabel}</div>}
  </div>
);

export const InspectorSection: React.FC<{
  title: string;
  right?: React.ReactNode;
  children: React.ReactNode;
}> = ({ title, right, children }) => (
  <section className="inspector-section">
    <div className="inspector-section-head">
      <h4 className="inspector-section-title">{title}</h4>
      {right}
    </div>
    {children}
  </section>
);

export const KeyValueRow: React.FC<{
  label: string;
  value: React.ReactNode;
  mono?: boolean;
}> = ({ label, value, mono = true }) => (
  <div className="kv-row">
    <span className="kv-label">{label}</span>
    <span className={`kv-value ${mono ? "mono" : ""}`}>{value}</span>
  </div>
);

export const EmptyState: React.FC<{
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ title, description, action }) => (
  <div className="empty-state">
    <div className="empty-state-title">{title}</div>
    <p className="empty-state-desc">{description}</p>
    {action && <div style={{ marginTop: 10 }}>{action}</div>}
  </div>
);

export const SkeletonBlock: React.FC<{ height?: number }> = ({ height = 36 }) => (
  <div className="skeleton-block" style={{ height }} aria-hidden="true" />
);

