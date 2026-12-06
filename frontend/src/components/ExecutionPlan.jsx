import React, { useState, useRef, useEffect } from "react";

/* =============================================
   PLAN TREE DATA
   ============================================= */
const PLAN_DATA = {
  id: "root",
  op: "Gather",
  detail: "workers: 2",
  cost: 48200,
  rows: 100,
  width: 480,
  time: "890ms",
  type: "parallel",
  children: [
    {
      id: "n1",
      op: "Limit",
      detail: "100 rows",
      cost: 48190,
      rows: 100,
      width: 480,
      time: "880ms",
      type: "utility",
      children: [
        {
          id: "n2",
          op: "Sort",
          detail: "total_revenue DESC",
          cost: 48180,
          rows: 620,
          width: 480,
          time: "870ms",
          type: "sort",
          children: [
            {
              id: "n3",
              op: "HashAggregate",
              detail: "GROUP BY customer_id",
              cost: 35000,
              rows: 620,
              width: 480,
              time: "720ms",
              type: "aggregate",
              children: [
                {
                  id: "n4",
                  op: "Hash Join",
                  detail: "c.customer_id = oi.customer_id",
                  cost: 12000,
                  rows: 48200,
                  width: 160,
                  time: "450ms",
                  type: "join",
                  children: [
                    {
                      id: "n5",
                      op: "Hash Join",
                      detail: "o.order_id = oi.order_id",
                      cost: 8200,
                      rows: 52100,
                      width: 120,
                      time: "380ms",
                      type: "join",
                      children: [
                        {
                          id: "n6",
                          op: "Seq Scan",
                          detail: "orders (Filter: status != 'cancelled')",
                          cost: 3500,
                          rows: 96400,
                          width: 80,
                          time: "180ms",
                          type: "scan-slow",
                        },
                        {
                          id: "n7",
                          op: "Hash",
                          detail: "order_items",
                          cost: 1800,
                          rows: 245000,
                          width: 80,
                          time: "95ms",
                          type: "hash",
                          children: [
                            {
                              id: "n8",
                              op: "Seq Scan",
                              detail: "order_items",
                              cost: 1800,
                              rows: 245000,
                              width: 80,
                              time: "95ms",
                              type: "scan-slow",
                            },
                          ],
                        },
                      ],
                    },
                    {
                      id: "n9",
                      op: "Index Scan",
                      detail: "idx_customers_pk on customers",
                      cost: 220,
                      rows: 12400,
                      width: 120,
                      time: "18ms",
                      type: "scan-fast",
                    },
                  ],
                },
              ],
            },
          ],
        },
      ],
    },
  ],
};

/* =============================================
   NODE COLORS by type
   ============================================= */
const NODE_STYLES = {
  parallel: { bg: "rgba(139,126,200,0.12)", border: "rgba(139,126,200,0.4)", icon: "#8B7EC8", label: "PARALLEL" },
  utility: { bg: "rgba(255,255,255,0.04)", border: "rgba(255,255,255,0.1)", icon: "var(--text-muted)", label: "" },
  sort: { bg: "rgba(91,141,184,0.1)", border: "rgba(91,141,184,0.3)", icon: "#5B8DB8", label: "" },
  aggregate: { bg: "rgba(201,169,110,0.08)", border: "rgba(201,169,110,0.3)", icon: "var(--gold)", label: "" },
  join: { bg: "rgba(91,141,184,0.08)", border: "rgba(91,141,184,0.25)", icon: "#7AADD4", label: "JOIN" },
  "scan-slow": { bg: "rgba(224,107,107,0.07)", border: "rgba(224,107,107,0.3)", icon: "#E06B6B", label: "SLOW" },
  "scan-fast": { bg: "rgba(76,175,125,0.08)", border: "rgba(76,175,125,0.3)", icon: "#4CAF7D", label: "FAST" },
  hash: { bg: "rgba(224,168,74,0.07)", border: "rgba(224,168,74,0.25)", icon: "#E0A84A", label: "" },
};

/* =============================================
   COST BAR
   ============================================= */
const CostBar = ({ cost, maxCost }) => {
  const pct = Math.min((cost / maxCost) * 100, 100);
  const color = pct > 70 ? "#E06B6B" : pct > 40 ? "#E0A84A" : "#4CAF7D";
  return (
    <div
      className="rounded-full overflow-hidden"
      style={{ height: "3px", background: "rgba(255,255,255,0.06)", width: "100%" }}
    >
      <div
        style={{
          height: "100%",
          width: `${pct}%`,
          background: color,
          borderRadius: "999px",
          transition: "width 0.6s ease",
        }}
      />
    </div>
  );
};

/* =============================================
   TREE NODE COMPONENT
   ============================================= */
const PlanNode = ({ node, maxCost, depth = 0, onSelect, selectedId }) => {
  const style = NODE_STYLES[node.type] || NODE_STYLES.utility;
  const isSelected = selectedId === node.id;
  const hasChildren = node.children && node.children.length > 0;
  const [collapsed, setCollapsed] = useState(false);

  return (
    <div
      className="flex flex-col items-center"
      style={{ gap: "0px" }}
    >
      {/* Node Box */}
      <div
        className="plan-node relative"
        onClick={() => onSelect(node)}
        style={{ width: "172px" }}
      >
        <div
          className="plan-node-box rounded-xl px-3 py-2.5 cursor-pointer"
          style={{
            background: isSelected ? "rgba(201,169,110,0.12)" : style.bg,
            border: `1px solid ${isSelected ? "rgba(201,169,110,0.5)" : style.border}`,
            boxShadow: isSelected ? "0 0 16px rgba(201,169,110,0.15)" : "none",
            transition: "all 0.2s",
          }}
        >
          {/* Op type label */}
          <div className="flex items-center justify-between gap-2 mb-1">
            <span
              style={{
                fontFamily: "var(--font-mono)",
                fontSize: "11px",
                fontWeight: "600",
                color: style.icon,
                letterSpacing: "0.01em",
              }}
            >
              {node.op}
            </span>
            {style.label && (
              <span
                className="rounded px-1.5 py-0.5"
                style={{
                  fontSize: "9px",
                  fontWeight: "600",
                  letterSpacing: "0.08em",
                  color: style.icon,
                  background: `${style.border}`,
                  border: `1px solid ${style.border}`,
                }}
              >
                {style.label}
              </span>
            )}
          </div>

          {/* Detail */}
          <p
            style={{
              fontSize: "10px",
              color: "var(--text-muted)",
              lineHeight: "1.4",
              marginBottom: "6px",
              whiteSpace: "nowrap",
              overflow: "hidden",
              textOverflow: "ellipsis",
            }}
          >
            {node.detail}
          </p>

          {/* Cost bar */}
          <CostBar cost={node.cost} maxCost={maxCost} />

          {/* Metrics */}
          <div className="flex items-center justify-between mt-1.5">
            <span
              style={{ fontSize: "10px", color: "var(--text-ghost)", fontFamily: "var(--font-mono)" }}
            >
              {node.rows.toLocaleString()} rows
            </span>
            <span
              style={{ fontSize: "10px", color: "var(--text-muted)", fontFamily: "var(--font-mono)" }}
            >
              {node.time}
            </span>
          </div>
        </div>
      </div>

      {/* Children */}
      {hasChildren && !collapsed && (
        <div className="flex flex-col items-center">
          {/* Vertical line down */}
          <div style={{ width: "1px", height: "16px", background: "rgba(255,255,255,0.08)" }} />

          {/* Collapse button */}
          {hasChildren && (
            <button
              onClick={(e) => { e.stopPropagation(); setCollapsed(!collapsed); }}
              className="flex items-center justify-center rounded-full mb-0"
              style={{
                width: "16px",
                height: "16px",
                background: "rgba(255,255,255,0.06)",
                border: "1px solid rgba(255,255,255,0.1)",
                zIndex: 2,
                fontSize: "10px",
                color: "var(--text-muted)",
              }}
            >
              <svg width="8" height="8" viewBox="0 0 8 8" fill="none">
                <path
                  d={collapsed ? "M2 3l2 2 2-2" : "M2 5l2-2 2 2"}
                  stroke="currentColor"
                  strokeWidth="1.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </button>
          )}

          {/* Horizontal spread */}
          {node.children.length > 1 && (
            <div style={{ position: "relative", display: "flex", alignItems: "flex-start" }}>
              {/* Horizontal line */}
              <div
                style={{
                  position: "absolute",
                  top: 0,
                  left: "50%",
                  transform: "translateX(-50%)",
                  width: `${node.children.length * 200}px`,
                  height: "1px",
                  background: "rgba(255,255,255,0.08)",
                }}
              />
              {node.children.map((child, i) => (
                <div key={child.id} className="flex flex-col items-center" style={{ margin: "0 12px" }}>
                  {/* Vertical line up to horizontal */}
                  <div style={{ width: "1px", height: "16px", background: "rgba(255,255,255,0.08)" }} />
                  <PlanNode
                    node={child}
                    maxCost={maxCost}
                    depth={depth + 1}
                    onSelect={onSelect}
                    selectedId={selectedId}
                  />
                </div>
              ))}
            </div>
          )}

          {node.children.length === 1 && (
            <div className="flex flex-col items-center">
              <div style={{ width: "1px", height: "16px", background: "rgba(255,255,255,0.08)" }} />
              <PlanNode
                node={node.children[0]}
                maxCost={maxCost}
                depth={depth + 1}
                onSelect={onSelect}
                selectedId={selectedId}
              />
            </div>
          )}
        </div>
      )}
    </div>
  );
};

/* =============================================
   NODE DETAIL PANEL
   ============================================= */
const NodeDetail = ({ node }) => {
  if (!node) return null;
  const style = NODE_STYLES[node.type] || NODE_STYLES.utility;

  return (
    <div
      className="rounded-xl p-4"
      style={{
        background: "rgba(14,14,22,0.95)",
        border: `1px solid ${style.border}`,
        minWidth: "220px",
        animation: "fadeUp 0.2s ease-out",
      }}
    >
      <div className="flex items-center justify-between mb-3">
        <span
          style={{
            fontFamily: "var(--font-serif)",
            fontSize: "14px",
            fontWeight: "500",
            color: style.icon,
          }}
        >
          {node.op}
        </span>
        {style.label && (
          <span className="badge" style={{
            background: style.bg,
            border: `1px solid ${style.border}`,
            color: style.icon,
            fontSize: "9px",
          }}>
            {style.label}
          </span>
        )}
      </div>
      <div className="divider mb-3" />
      {[
        { label: "Detail", value: node.detail },
        { label: "Estimated Cost", value: node.cost.toLocaleString() },
        { label: "Estimated Rows", value: node.rows.toLocaleString() },
        { label: "Row Width", value: `${node.width} bytes` },
        { label: "Actual Time", value: node.time },
      ].map(({ label, value }) => (
        <div key={label} className="flex justify-between items-baseline mb-2">
          <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>{label}</span>
          <span style={{ fontSize: "11px", color: "var(--text-secondary)", fontFamily: "var(--font-mono)" }}>
            {value}
          </span>
        </div>
      ))}
    </div>
  );
};

/* =============================================
   EXECUTION PLAN PANEL
   ============================================= */
const ExecutionPlan = ({ isExpanded, onToggle }) => {
  const [selectedNode, setSelectedNode] = useState(null);
  const [zoom, setZoom] = useState(0.85);
  const containerRef = useRef(null);

  const maxCost = PLAN_DATA.cost;

  const handleSelect = (node) => {
    setSelectedNode(selectedNode?.id === node.id ? null : node);
  };

  return (
    <div
      className="flex flex-col"
      style={{
        borderTop: "1px solid rgba(255,255,255,0.06)",
        background: "#0A0A10",
        transition: "height 0.35s cubic-bezier(0.4,0,0.2,1)",
        height: isExpanded ? "320px" : "42px",
        flexShrink: 0,
        overflow: "hidden",
      }}
    >
      {/* Header */}
      <button
        onClick={onToggle}
        className="flex items-center justify-between px-5 w-full"
        style={{
          height: "42px",
          borderBottom: isExpanded ? "1px solid rgba(255,255,255,0.05)" : "none",
          flexShrink: 0,
        }}
      >
        <div className="flex items-center gap-3">
          <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
            <rect x="1" y="5.5" width="4" height="3" rx="1" stroke="var(--sapphire)" strokeWidth="1.2" />
            <rect x="5.5" y="1" width="4" height="3" rx="1" stroke="var(--gold)" strokeWidth="1.2" />
            <rect x="5.5" y="10" width="4" height="3" rx="1" stroke="var(--violet)" strokeWidth="1.2" />
            <rect x="10" y="5.5" width="3" height="3" rx="1" stroke="var(--sapphire)" strokeWidth="1.2" />
            <path d="M5 7H3.5M7.5 4v1.5M7.5 8.5V10M11 7h-1" stroke="rgba(255,255,255,0.15)" strokeWidth="1" />
          </svg>
          <span
            style={{
              fontFamily: "var(--font-serif)",
              fontSize: "13px",
              fontWeight: "500",
              color: "var(--text-secondary)",
            }}
          >
            Execution Plan
          </span>
          <span
            className="rounded-full px-2 py-0.5"
            style={{
              fontSize: "10px",
              background: "rgba(224,107,107,0.1)",
              border: "1px solid rgba(224,107,107,0.2)",
              color: "#E06B6B",
            }}
          >
            Cost: 48,200
          </span>
          <span
            className="rounded-full px-2 py-0.5"
            style={{
              fontSize: "10px",
              background: "rgba(255,255,255,0.04)",
              border: "1px solid rgba(255,255,255,0.08)",
              color: "var(--text-muted)",
            }}
          >
            9 nodes
          </span>
        </div>

        <div className="flex items-center gap-3">
          {isExpanded && (
            <div className="flex items-center gap-2 mr-2">
              <button
                onClick={(e) => { e.stopPropagation(); setZoom(z => Math.max(0.5, z - 0.1)); }}
                className="btn-ghost w-6 h-6 rounded flex items-center justify-center"
                style={{ fontSize: "14px" }}
              >
                −
              </button>
              <span style={{ fontSize: "11px", color: "var(--text-muted)", fontFamily: "var(--font-mono)", minWidth: "36px", textAlign: "center" }}>
                {Math.round(zoom * 100)}%
              </span>
              <button
                onClick={(e) => { e.stopPropagation(); setZoom(z => Math.min(1.5, z + 0.1)); }}
                className="btn-ghost w-6 h-6 rounded flex items-center justify-center"
                style={{ fontSize: "14px" }}
              >
                +
              </button>
            </div>
          )}
          <svg
            width="14"
            height="14"
            viewBox="0 0 14 14"
            fill="none"
            style={{
              transition: "transform 0.3s",
              transform: isExpanded ? "rotate(180deg)" : "rotate(0)",
              color: "var(--text-ghost)",
            }}
          >
            <path d="M3 5l4 4 4-4" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        </div>
      </button>

      {/* Plan content */}
      {isExpanded && (
        <div className="flex flex-1 overflow-hidden" style={{ position: "relative" }}>
          {/* Tree Area */}
          <div
            ref={containerRef}
            className="flex-1 overflow-auto"
            style={{ padding: "24px 32px" }}
          >
            <div
              style={{
                transform: `scale(${zoom})`,
                transformOrigin: "top center",
                display: "inline-flex",
                minWidth: "100%",
                justifyContent: "center",
              }}
            >
              <PlanNode
                node={PLAN_DATA}
                maxCost={maxCost}
                onSelect={handleSelect}
                selectedId={selectedNode?.id}
              />
            </div>
          </div>

          {/* Node Detail Sidebar */}
          {selectedNode && (
            <div
              className="overflow-y-auto"
              style={{
                width: "240px",
                padding: "16px",
                borderLeft: "1px solid rgba(255,255,255,0.05)",
                background: "#08080D",
                flexShrink: 0,
              }}
            >
              <div className="flex items-center justify-between mb-3">
                <span className="section-label">Node Detail</span>
                <button
                  onClick={() => setSelectedNode(null)}
                  style={{ color: "var(--text-ghost)" }}
                >
                  <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
                    <path d="M2 2l8 8M10 2L2 10" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" />
                  </svg>
                </button>
              </div>
              <NodeDetail node={selectedNode} />
            </div>
          )}

          {/* Legend */}
          <div
            className="absolute bottom-3 left-4 flex items-center gap-3"
            style={{ pointerEvents: "none" }}
          >
            {[
              { type: "scan-fast", label: "Fast Scan" },
              { type: "scan-slow", label: "Slow Scan" },
              { type: "join", label: "Join" },
              { type: "aggregate", label: "Aggregate" },
            ].map(({ type, label }) => {
              const s = NODE_STYLES[type];
              return (
                <div key={type} className="flex items-center gap-1.5">
                  <span
                    className="rounded"
                    style={{ width: "8px", height: "8px", background: s.icon, opacity: 0.7 }}
                  />
                  <span style={{ fontSize: "10px", color: "var(--text-ghost)" }}>{label}</span>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
};

export default ExecutionPlan;