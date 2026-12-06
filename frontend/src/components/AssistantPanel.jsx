import React, { useState, useEffect, useRef } from "react";

/* =============================================
   SKELETON LOADER
   ============================================= */
const SkeletonCard = () => (
  <div
    className="rounded-xl p-4"
    style={{
      background: "rgba(255,255,255,0.02)",
      border: "1px solid rgba(255,255,255,0.05)",
    }}
  >
    <div className="flex items-center gap-3 mb-3">
      <div className="shimmer rounded" style={{ width: "16px", height: "16px", background: "rgba(255,255,255,0.05)" }} />
      <div className="shimmer rounded" style={{ width: "120px", height: "12px", background: "rgba(255,255,255,0.05)" }} />
      <div className="shimmer rounded ml-auto" style={{ width: "60px", height: "18px", background: "rgba(255,255,255,0.04)", borderRadius: "999px" }} />
    </div>
    <div className="space-y-2">
      <div className="shimmer rounded" style={{ width: "100%", height: "10px", background: "rgba(255,255,255,0.03)" }} />
      <div className="shimmer rounded" style={{ width: "85%", height: "10px", background: "rgba(255,255,255,0.03)" }} />
      <div className="shimmer rounded" style={{ width: "70%", height: "10px", background: "rgba(255,255,255,0.03)" }} />
    </div>
  </div>
);

/* =============================================
   CODE SNIPPET BLOCK
   ============================================= */
const CodeBlock = ({ code, language = "sql" }) => {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    navigator.clipboard.writeText(code).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };
  return (
    <div
      className="rounded-lg overflow-hidden mt-2"
      style={{
        border: "1px solid rgba(255,255,255,0.07)",
        background: "#08080D",
      }}
    >
      <div
        className="flex items-center justify-between px-3 py-1.5"
        style={{ borderBottom: "1px solid rgba(255,255,255,0.06)" }}
      >
        <span
          style={{
            fontSize: "10px",
            fontFamily: "var(--font-mono)",
            color: "var(--text-ghost)",
            letterSpacing: "0.06em",
            textTransform: "uppercase",
          }}
        >
          {language}
        </span>
        <button
          onClick={copy}
          className="flex items-center gap-1.5 transition-colors"
          style={{ fontSize: "10px", color: copied ? "#4CAF7D" : "var(--text-ghost)" }}
        >
          {copied ? (
            <>
              <svg width="10" height="10" viewBox="0 0 10 10" fill="none">
                <path d="M1.5 5l2.5 2.5 4.5-5" stroke="#4CAF7D" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              Copied
            </>
          ) : (
            <>
              <svg width="10" height="10" viewBox="0 0 10 10" fill="none">
                <rect x="3" y="3" width="6" height="6" rx="1" stroke="currentColor" strokeWidth="1" />
                <path d="M1 7V1.5A.5.5 0 011.5 1H7" stroke="currentColor" strokeWidth="1" strokeLinecap="round" />
              </svg>
              Copy
            </>
          )}
        </button>
      </div>
      <pre
        style={{
          padding: "12px 14px",
          fontFamily: "var(--font-mono)",
          fontSize: "12px",
          lineHeight: "1.7",
          color: "var(--text-secondary)",
          overflowX: "auto",
          margin: 0,
          whiteSpace: "pre-wrap",
          wordBreak: "break-word",
        }}
      >
        {code}
      </pre>
    </div>
  );
};

/* =============================================
   INSIGHT ITEM
   ============================================= */
const InsightItem = ({ icon, text, type = "info" }) => {
  const colors = {
    info: { border: "rgba(91,141,184,0.2)", icon: "#7AADD4" },
    warning: { border: "rgba(224,168,74,0.2)", icon: "#E0A84A" },
    success: { border: "rgba(76,175,125,0.2)", icon: "#4CAF7D" },
    error: { border: "rgba(224,107,107,0.2)", icon: "#E06B6B" },
  };
  const c = colors[type];

  return (
    <div
      className="flex items-start gap-3 rounded-lg px-3 py-2.5"
      style={{
        background: "rgba(255,255,255,0.02)",
        border: `1px solid ${c.border}`,
      }}
    >
      <span style={{ color: c.icon, marginTop: "1px", flexShrink: 0 }}>{icon}</span>
      <p style={{ fontSize: "12.5px", color: "var(--text-secondary)", lineHeight: "1.6" }}>
        {text}
      </p>
    </div>
  );
};

/* =============================================
   METRIC CHIP
   ============================================= */
const MetricChip = ({ label, before, after, improved }) => (
  <div
    className="flex flex-col gap-1 rounded-lg p-3"
    style={{
      background: "rgba(255,255,255,0.02)",
      border: "1px solid rgba(255,255,255,0.06)",
    }}
  >
    <span style={{ fontSize: "10px", color: "var(--text-muted)", letterSpacing: "0.06em", textTransform: "uppercase" }}>
      {label}
    </span>
    <div className="flex items-center gap-2">
      <span style={{ fontSize: "13px", color: "var(--text-ghost)", fontFamily: "var(--font-mono)", textDecoration: "line-through" }}>
        {before}
      </span>
      <svg width="12" height="8" viewBox="0 0 12 8" fill="none">
        <path d="M1 4h10M7 1l3 3-3 3" stroke={improved ? "#4CAF7D" : "#E06B6B"} strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <span style={{ fontSize: "13px", fontWeight: "600", color: improved ? "#4CAF7D" : "#E06B6B", fontFamily: "var(--font-mono)" }}>
        {after}
      </span>
    </div>
  </div>
);

/* =============================================
   ASSISTANT CARD
   ============================================= */
const AssistantCard = ({ title, icon, children, accentColor = "gold", badge, delay = 0, defaultOpen = true }) => {
  const [open, setOpen] = useState(defaultOpen);

  const accents = {
    gold: { border: "rgba(201,169,110,0.2)", icon: "var(--gold)", title: "var(--gold-light)" },
    sapphire: { border: "rgba(91,141,184,0.25)", icon: "var(--sapphire)", title: "var(--sapphire-light)" },
    violet: { border: "rgba(139,126,200,0.25)", icon: "var(--violet)", title: "var(--violet-light)" },
    error: { border: "rgba(224,107,107,0.25)", icon: "#E06B6B", title: "#E06B6B" },
    success: { border: "rgba(76,175,125,0.25)", icon: "#4CAF7D", title: "#4CAF7D" },
  };
  const accent = accents[accentColor] || accents.gold;

  return (
    <div
      className="rounded-xl overflow-hidden"
      style={{
        background: "rgba(14,14,22,0.9)",
        border: `1px solid ${accent.border}`,
        animation: `fadeUp 0.45s ease-out ${delay}ms both`,
        boxShadow: "0 4px 20px rgba(0,0,0,0.3)",
      }}
    >
      {/* Card Header */}
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between px-4 py-3"
        style={{ borderBottom: open ? `1px solid ${accent.border}` : "none" }}
      >
        <div className="flex items-center gap-2.5">
          <span style={{ color: accent.icon }}>{icon}</span>
          <h3
            style={{
              fontFamily: "var(--font-serif)",
              fontSize: "15px",
              fontWeight: "500",
              color: accent.title,
              letterSpacing: "0.01em",
            }}
          >
            {title}
          </h3>
          {badge && (
            <span className={`badge badge-${badge.type}`}>
              {badge.label}
            </span>
          )}
        </div>
        <svg
          width="14"
          height="14"
          viewBox="0 0 14 14"
          fill="none"
          style={{
            transition: "transform 0.2s",
            transform: open ? "rotate(180deg)" : "rotate(0deg)",
            color: "var(--text-ghost)",
          }}
        >
          <path d="M3 5l4 4 4-4" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>

      {/* Card Body */}
      {open && (
        <div className="px-4 py-4 space-y-3">
          {children}
        </div>
      )}
    </div>
  );
};

/* =============================================
   SAMPLE AI RESPONSE DATA
   ============================================= */
const generateResponse = (type) => {
  if (type === "debug") {
    return {
      hasError: true,
      errorMessage: "Column reference ambiguity in JOIN condition",
      errorDetail: "Column 'customer_id' exists in both 'customers' and 'orders' tables. Specify table alias to resolve.",
      errorLine: 9,
      fix: `SELECT\n  c.customer_id,  -- ✓ Qualified with alias\n  c.name,\n  ...\nFROM customers c\nINNER JOIN orders o\n  ON c.customer_id = o.customer_id  -- ✓ Both sides qualified\nWHERE o.status != 'cancelled'`,
      performanceIssues: [
        { type: "warning", text: "Full table scan detected on orders table. Consider adding an index on (customer_id, status, created_at)." },
        { type: "info", text: "HAVING clause with COUNT(DISTINCT) may cause significant overhead for large datasets." },
        { type: "warning", text: "SUM with nested multiplication (oi.quantity * oi.price) is evaluated per-row. Pre-computing a total_price column would improve performance." },
      ],
    };
  }

  if (type === "optimize") {
    return {
      summary: "Found 3 optimization opportunities. Estimated 67% performance improvement after applying suggestions.",
      metrics: [
        { label: "Est. Cost", before: "48,200", after: "15,800", improved: true },
        { label: "Exec Time", before: "890ms", after: "142ms", improved: true },
        { label: "Rows Scanned", before: "1.2M", after: "85K", improved: true },
      ],
      suggestions: [
        { type: "success", icon: "①", text: "Add composite index: CREATE INDEX idx_orders_cust_status ON orders(customer_id, status, created_at DESC);  — Eliminates sequential scan, reduces cost by ~40%." },
        { type: "info", icon: "②", text: "Replace COUNT(DISTINCT order_id) with COUNT(*) if order_id is the primary key — functionally equivalent but significantly faster." },
        { type: "info", icon: "③", text: "Move the date filter into the JOIN condition using a CTE or subquery to reduce the working set before aggregation." },
      ],
      optimizedQuery: `WITH filtered_orders AS (\n  SELECT order_id, customer_id\n  FROM orders\n  WHERE status != 'cancelled'\n    AND created_at >= DATE_TRUNC('year', NOW())\n)\nSELECT\n  c.customer_id,\n  c.name,\n  c.segment,\n  COUNT(fo.order_id)              AS total_orders,\n  SUM(oi.quantity * oi.price)     AS total_revenue,\n  AVG(oi.quantity * oi.price)     AS avg_order_value,\n  MAX(o.created_at)               AS last_order_date\nFROM customers c\nINNER JOIN filtered_orders fo\n  ON c.customer_id = fo.customer_id\nINNER JOIN orders o\n  ON fo.order_id = o.order_id\nINNER JOIN order_items oi\n  ON o.order_id = oi.order_id\nGROUP BY c.customer_id, c.name, c.segment\nHAVING COUNT(fo.order_id) > 5\nORDER BY total_revenue DESC\nLIMIT 100;`,
    };
  }

  return null;
};

/* =============================================
   EMPTY STATE
   ============================================= */
const EmptyState = () => (
  <div className="flex flex-col items-center justify-center h-full gap-6 px-8">
    <div
      className="flex items-center justify-center rounded-2xl"
      style={{
        width: "64px",
        height: "64px",
        background: "rgba(201,169,110,0.06)",
        border: "1px solid rgba(201,169,110,0.12)",
      }}
    >
      <svg width="28" height="28" viewBox="0 0 28 28" fill="none">
        <path d="M4 8h20M4 14h14M4 20h17" stroke="var(--gold)" strokeWidth="1.5" strokeLinecap="round" />
        <circle cx="22" cy="20" r="4" stroke="var(--sapphire)" strokeWidth="1.5" fill="none" />
        <path d="M20.5 20h3M22 18.5v3" stroke="var(--sapphire)" strokeWidth="1.2" strokeLinecap="round" />
      </svg>
    </div>
    <div className="text-center">
      <h3
        style={{
          fontFamily: "var(--font-serif)",
          fontSize: "20px",
          fontWeight: "500",
          color: "var(--text-secondary)",
          marginBottom: "8px",
        }}
      >
        AI Assistant Ready
      </h3>
      <p style={{ fontSize: "13px", color: "var(--text-muted)", lineHeight: "1.7", maxWidth: "280px" }}>
        Write a SQL query and click <strong style={{ color: "var(--text-secondary)" }}>Run</strong>,{" "}
        <strong style={{ color: "var(--text-secondary)" }}>Debug</strong>, or{" "}
        <strong style={{ color: "var(--text-secondary)" }}>Optimize</strong> to get AI-powered analysis.
      </p>
    </div>
    <div className="flex flex-col gap-2 w-full">
      {[
        { icon: "⚡", text: "Detect syntax and logical errors" },
        { icon: "🔍", text: "Analyze execution plan & cost" },
        { icon: "✨", text: "Suggest query optimizations" },
        { icon: "📖", text: "Explain complex query logic" },
      ].map((item, i) => (
        <div
          key={i}
          className="flex items-center gap-3 rounded-lg px-4 py-2.5"
          style={{
            background: "rgba(255,255,255,0.02)",
            border: "1px solid rgba(255,255,255,0.05)",
            animation: `fadeUp 0.4s ease-out ${i * 80}ms both`,
          }}
        >
          <span style={{ fontSize: "13px" }}>{item.icon}</span>
          <span style={{ fontSize: "12.5px", color: "var(--text-muted)" }}>{item.text}</span>
        </div>
      ))}
    </div>
  </div>
);

/* =============================================
   ASSISTANT PANEL
   ============================================= */
const AssistantPanel = ({ result, isLoading, queryType }) => {
  const scrollRef = useRef(null);

  useEffect(() => {
    if (result && scrollRef.current) {
      scrollRef.current.scrollTo({ top: 0, behavior: "smooth" });
    }
  }, [result]);

  return (
    <div
      className="flex flex-col h-full"
      style={{ background: "#0C0C12" }}
    >
      {/* Panel Header */}
      <div
        className="flex items-center justify-between px-5 py-3"
        style={{
          borderBottom: "1px solid rgba(255,255,255,0.05)",
          background: "#09090E",
          flexShrink: 0,
        }}
      >
        <div className="flex items-center gap-3">
          <div
            className="flex items-center justify-center rounded-lg"
            style={{
              width: "28px",
              height: "28px",
              background: "rgba(139,126,200,0.1)",
              border: "1px solid rgba(139,126,200,0.2)",
            }}
          >
            <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
              <path d="M7 1C3.686 1 1 3.686 1 7s2.686 6 6 6 6-2.686 6-6-2.686-6-6-6z" stroke="var(--violet)" strokeWidth="1.2" fill="none" />
              <path d="M5 5.5C5 4.395 5.895 3.5 7 3.5s2 .895 2 2-1 1.5-2 2v1" stroke="var(--violet)" strokeWidth="1.2" strokeLinecap="round" />
              <circle cx="7" cy="10.5" r="0.6" fill="var(--violet)" />
            </svg>
          </div>
          <div>
            <h2
              style={{
                fontFamily: "var(--font-serif)",
                fontSize: "14px",
                fontWeight: "600",
                color: "var(--text-primary)",
              }}
            >
              AI Analysis
            </h2>
            <p style={{ fontSize: "10px", color: "var(--text-ghost)", letterSpacing: "0.04em" }}>
              {queryType === "debug" ? "Debug Mode" : queryType === "optimize" ? "Optimizer" : "Ready"}
            </p>
          </div>
        </div>

        {result && (
          <button
            className="btn-ghost px-3 py-1.5 rounded-lg text-xs flex items-center gap-1.5"
          >
            <svg width="11" height="11" viewBox="0 0 11 11" fill="none">
              <path d="M1 5.5h9M6 2l3.5 3.5L6 9" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            Apply Fix
          </button>
        )}
      </div>

      {/* Panel Body */}
      <div
        ref={scrollRef}
        className="flex-1 overflow-y-auto"
        style={{ padding: "16px" }}
      >
        {isLoading ? (
          <div className="space-y-3">
            <div
              className="flex items-center gap-3 rounded-xl px-4 py-3 mb-4"
              style={{
                background: "rgba(139,126,200,0.06)",
                border: "1px solid rgba(139,126,200,0.15)",
              }}
            >
              <svg
                width="16"
                height="16"
                viewBox="0 0 16 16"
                fill="none"
                className="animate-spin"
                style={{ flexShrink: 0 }}
              >
                <circle cx="8" cy="8" r="6" stroke="rgba(139,126,200,0.3)" strokeWidth="1.5" />
                <path d="M8 2a6 6 0 016 6" stroke="var(--violet)" strokeWidth="1.5" strokeLinecap="round" />
              </svg>
              <span style={{ fontSize: "13px", color: "var(--violet-light)" }}>
                Analyzing your query with AI…
              </span>
            </div>
            <SkeletonCard />
            <SkeletonCard />
            <SkeletonCard />
          </div>
        ) : !result ? (
          <EmptyState />
        ) : queryType === "debug" ? (
          <div className="space-y-3">
            {/* Error Detection */}
            <AssistantCard
              title="Error Detection"
              icon={
                <svg width="15" height="15" viewBox="0 0 15 15" fill="none">
                  <path d="M7.5 1l6 11.5H1.5L7.5 1z" stroke="currentColor" strokeWidth="1.3" strokeLinejoin="round" fill="none" />
                  <path d="M7.5 6v3M7.5 11h.01" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" />
                </svg>
              }
              accentColor="error"
              badge={{ label: "1 Error Found", type: "error" }}
              delay={0}
            >
              <div
                className="rounded-lg px-4 py-3 flex items-start gap-3"
                style={{
                  background: "rgba(224,107,107,0.06)",
                  border: "1px solid rgba(224,107,107,0.2)",
                }}
              >
                <svg width="14" height="14" viewBox="0 0 14 14" fill="none" style={{ marginTop: "1px", flexShrink: 0 }}>
                  <circle cx="7" cy="7" r="6" stroke="#E06B6B" strokeWidth="1.2" />
                  <path d="M4.5 4.5l5 5M9.5 4.5l-5 5" stroke="#E06B6B" strokeWidth="1.2" strokeLinecap="round" />
                </svg>
                <div>
                  <p style={{ fontSize: "13px", fontWeight: "500", color: "#E06B6B", marginBottom: "4px" }}>
                    {result.errorMessage}
                  </p>
                  <p style={{ fontSize: "12px", color: "var(--text-muted)", lineHeight: "1.6" }}>
                    {result.errorDetail}
                  </p>
                  <div
                    className="inline-flex items-center gap-1 mt-2 rounded px-2 py-0.5"
                    style={{
                      background: "rgba(224,107,107,0.1)",
                      border: "1px solid rgba(224,107,107,0.15)",
                      fontSize: "11px",
                      fontFamily: "var(--font-mono)",
                      color: "#E06B6B",
                    }}
                  >
                    Line {result.errorLine}
                  </div>
                </div>
              </div>
            </AssistantCard>

            {/* Suggested Fix */}
            <AssistantCard
              title="Suggested Fix"
              icon={
                <svg width="15" height="15" viewBox="0 0 15 15" fill="none">
                  <path d="M2 13L5 10M10 3l2 2-5 5-3-3 5-5zM5 10l-3 3" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              }
              accentColor="success"
              badge={{ label: "Auto-fix Available", type: "success" }}
              delay={80}
            >
              <p style={{ fontSize: "12.5px", color: "var(--text-muted)", lineHeight: "1.7", marginBottom: "4px" }}>
                Qualify ambiguous column references with their respective table aliases:
              </p>
              <CodeBlock code={result.fix} language="sql" />
            </AssistantCard>

            {/* Performance Issues */}
            <AssistantCard
              title="Performance Insights"
              icon={
                <svg width="15" height="15" viewBox="0 0 15 15" fill="none">
                  <path d="M1 12l3.5-4L8 10l5.5-7" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              }
              accentColor="sapphire"
              badge={{ label: `${result.performanceIssues.length} Issues`, type: "warning" }}
              delay={160}
            >
              <div className="space-y-2">
                {result.performanceIssues.map((issue, i) => (
                  <InsightItem key={i} icon={
                    <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
                      {issue.type === "warning" ? (
                        <path d="M7 1.5l5.5 11H1.5L7 1.5z" stroke="currentColor" strokeWidth="1.2" strokeLinejoin="round" />
                      ) : (
                        <circle cx="7" cy="7" r="5.5" stroke="currentColor" strokeWidth="1.2" />
                      )}
                      <path d="M7 5v3M7 10h.01" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" />
                    </svg>
                  } text={issue.text} type={issue.type} />
                ))}
              </div>
            </AssistantCard>
          </div>
        ) : queryType === "optimize" ? (
          <div className="space-y-3">
            {/* Summary */}
            <AssistantCard
              title="Optimization Summary"
              icon={
                <svg width="15" height="15" viewBox="0 0 15 15" fill="none">
                  <path d="M7.5 1l1.8 4.2L14 6l-3.25 3.17.77 4.49L7.5 11.47 3.48 13.66l.77-4.49L1 6l4.7-.8L7.5 1z" stroke="currentColor" strokeWidth="1.2" strokeLinejoin="round" />
                </svg>
              }
              accentColor="gold"
              delay={0}
            >
              <p style={{ fontSize: "13px", color: "var(--text-secondary)", lineHeight: "1.7" }}>
                {result.summary}
              </p>
              <div className="grid grid-cols-3 gap-2 mt-1">
                {result.metrics.map((m, i) => (
                  <MetricChip key={i} {...m} />
                ))}
              </div>
            </AssistantCard>

            {/* Optimization Suggestions */}
            <AssistantCard
              title="Optimization Strategies"
              icon={
                <svg width="15" height="15" viewBox="0 0 15 15" fill="none">
                  <path d="M2 4h11M2 8h7M2 12h9" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" />
                  <path d="M11 10l2 2-2 2" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              }
              accentColor="sapphire"
              badge={{ label: `${result.suggestions.length} Suggestions`, type: "info" }}
              delay={80}
            >
              <div className="space-y-2">
                {result.suggestions.map((s, i) => (
                  <InsightItem key={i} icon={
                    <span style={{ fontFamily: "var(--font-mono)", fontSize: "11px" }}>{s.icon}</span>
                  } text={s.text} type={s.type} />
                ))}
              </div>
            </AssistantCard>

            {/* Optimized Query */}
            <AssistantCard
              title="Optimized Query"
              icon={
                <svg width="15" height="15" viewBox="0 0 15 15" fill="none">
                  <path d="M1 13l3-3M8.5 3l3.5 3.5-6 6-3.5-3.5 6-6z" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
                  <path d="M11 1l3 3-1 1-3-3 1-1z" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" />
                </svg>
              }
              accentColor="violet"
              delay={160}
            >
              <p style={{ fontSize: "12px", color: "var(--text-muted)", marginBottom: "4px" }}>
                Click "Apply Fix" to replace your current query with the optimized version.
              </p>
              <CodeBlock code={result.optimizedQuery} language="sql" />
            </AssistantCard>
          </div>
        ) : null}
      </div>
    </div>
  );
};

export { generateResponse };
export default AssistantPanel;