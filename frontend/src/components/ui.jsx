import React from "react";

export const STATUS = {
  Weak: { label: "Weak", text: "text-weak", bg: "bg-weak-tint", dot: "bg-weak", ring: "border-weak/30" },
  Medium: { label: "Medium", text: "text-mid", bg: "bg-mid-tint", dot: "bg-mid", ring: "border-mid/30" },
  Strong: { label: "Strong", text: "text-strong", bg: "bg-strong-tint", dot: "bg-strong", ring: "border-strong/30" },
  Unassessed: { label: "Not tested", text: "text-muted", bg: "bg-line/50", dot: "bg-muted", ring: "border-line" },
};

export function Logo({ className = "" }) {
  return (
    <span className={`inline-flex items-center gap-2 ${className}`}>
      <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true">
        <rect width="32" height="32" rx="7" fill="var(--color-brand)" />
        <path className="trace" d="M3 17h7l3-8 5 15 3-7h8" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <span className="text-[17px] font-semibold tracking-tight">GapFinder <span className="font-normal text-muted">AI</span></span>
    </span>
  );
}

export function Button({ variant = "primary", className = "", ...props }) {
  const styles = {
    primary: "bg-brand text-white hover:bg-brand-dark disabled:bg-brand/40",
    secondary: "bg-white text-ink border border-line hover:border-brand hover:text-brand-dark disabled:opacity-50",
    ghost: "text-brand-dark hover:bg-brand-tint disabled:opacity-50",
    danger: "text-weak hover:bg-weak-tint",
  }[variant];
  return (
    <button
      {...props}
      className={`inline-flex items-center justify-center gap-2 rounded-md px-4 py-2 text-sm font-medium transition-colors disabled:cursor-not-allowed ${styles} ${className}`}
    />
  );
}

export function StatusChip({ status, className = "" }) {
  const s = STATUS[status] || STATUS.Unassessed;
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ${s.bg} ${s.text} ${className}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${s.dot}`} aria-hidden="true" />
      {s.label}
    </span>
  );
}

/** A lab-result style reference range: zones at <50 / 50-79 / 80+, marker at the student's accuracy. */
export function RangeBar({ value, previous = null, label }) {
  const tested = value !== null && value !== undefined;
  return (
    <div
      role="img"
      aria-label={tested ? `${label || "Accuracy"}: ${Math.round(value)} percent` : `${label || "Topic"}: not tested yet`}
      className="relative w-full select-none pb-4 pt-2"
    >
      <div className="relative flex h-2.5 w-full overflow-hidden rounded-full">
        <div className="h-full bg-weak/25" style={{ width: "50%" }} />
        <div className="h-full bg-mid/30" style={{ width: "30%" }} />
        <div className="h-full bg-strong/30" style={{ width: "20%" }} />
      </div>
      {previous !== null && previous !== undefined && tested && (
        <span className="absolute top-[3px] h-4 w-px bg-muted/60" style={{ left: `${previous}%` }} title={`Previous attempt: ${Math.round(previous)}%`} />
      )}
      {tested && (
        <span
          className="absolute top-0.5 -ml-[7px] h-[18px] w-[14px] rounded-[4px] border-2 border-white bg-ink shadow-sm"
          style={{ left: `${Math.min(100, Math.max(0, value))}%` }}
        />
      )}
      <span className="absolute bottom-0 text-[10px] text-muted" style={{ left: "50%", transform: "translateX(-50%)" }}>50</span>
      <span className="absolute bottom-0 text-[10px] text-muted" style={{ left: "80%", transform: "translateX(-50%)" }}>80</span>
    </div>
  );
}

export function SourceTag({ citation, section }) {
  return (
    <span className="inline-flex max-w-full items-center gap-1.5 rounded border border-brand/25 bg-brand-tint px-2 py-0.5 text-xs text-brand-dark">
      <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true" className="shrink-0">
        <path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2V5Z" /><path d="M4 21a2 2 0 0 1 2-2h13" />
      </svg>
      <span className="truncate font-medium">{citation}</span>
      {section && <span className="truncate text-brand-dark/70">{section}</span>}
    </span>
  );
}

export function Notice({ tone = "info", children, className = "" }) {
  const tones = {
    info: "border-brand/25 bg-brand-tint text-brand-dark",
    error: "border-weak/30 bg-weak-tint text-weak",
    good: "border-strong/30 bg-strong-tint text-strong",
    warn: "border-mid/30 bg-mid-tint text-mid",
  }[tone];
  return <div role={tone === "error" ? "alert" : undefined} className={`rounded-md border px-3.5 py-2.5 text-sm ${tones} ${className}`}>{children}</div>;
}

export function PageHeader({ title, children, actions }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-3 border-b border-line pb-4">
      <div className="max-w-2xl">
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {children && <p className="mt-1 text-[15px] leading-relaxed text-muted">{children}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  );
}

export function Spinner({ label = "Loading" }) {
  return (
    <div className="flex items-center gap-2 py-10 text-sm text-muted" role="status">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-line border-t-brand" />
      {label}
    </div>
  );
}

/** Flat ECG line: the empty state ("no signal yet"). */
export function EmptyState({ title, children, action }) {
  return (
    <div className="rounded-lg border border-dashed border-line bg-white/60 px-6 py-12 text-center">
      <svg width="120" height="28" viewBox="0 0 120 28" className="mx-auto mb-4" aria-hidden="true">
        <path d="M0 14h46l5-9 6 18 5-9h58" fill="none" stroke="var(--color-line)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <h2 className="text-lg font-semibold">{title}</h2>
      <p className="mx-auto mt-1 max-w-md text-[15px] text-muted">{children}</p>
      {action && <div className="mt-5 flex justify-center gap-2">{action}</div>}
    </div>
  );
}

export const fmtDate = (iso) => (iso ? new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short" }) : "");
