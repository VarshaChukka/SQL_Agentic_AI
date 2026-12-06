import React, { useState } from "react";

const sampleHistory = [
  {
    id: 1,
    label: "Customer Revenue Analysis",
    time: "2m ago",
    status: "optimized",
    rows: 1240,
    duration: "142ms",
    query: `SELECT c.customer_id, c.name,\n  SUM(o.amount) as total_revenue\nFROM customers c\nINNER JOIN orders o ON c.id = o.customer_id\nWHERE o.created_at >= '2024-01-01'\nGROUP BY c.customer_id\nORDER BY total_revenue DESC\nLIMIT 100;`,
  },
  {
    id: 2,
    label: "Product Inventory Check",
    time: "18m ago",
    status: "error",
    rows: 0,
    duration: "—",
    query: `SELECT p.sku, p.name, i.quantity\nFROM products p\nLEFT JOIN inventory i ON p.id = i.product_id\nWHERE i.quantity < 10\nORDER BY i.quantity ASC;`,
  },
  {
    id: 3,
    label: "Monthly Sales Summary",
    time: "1h ago",
    status: "success",
    rows: 12,
    duration: "38ms",
    query: `SELECT DATE_TRUNC('month', created_at) as month,\n  COUNT(*) as order_count,\n  SUM(total) as revenue\nFROM orders\nGROUP BY month\nORDER BY month DESC;`,
  },
  {
    id: 4,
    label: "User Cohort Retention",
    time: "3h ago",
    status: "optimized",
    rows: 540,
    duration: "890ms",
    query: `WITH cohorts AS (\n  SELECT user_id,\n    DATE_TRUNC('month', created_at) as cohort_month\n  FROM users\n)\nSELECT * FROM cohorts;`,
  },
  {
    id: 5,
    label: "Slow Query Debug",
    time: "Yesterday",
    status: "warning",
    rows: 50000,
    duration: "12.3s",
    query: `SELECT * FROM events\nWHERE event_type = 'click'\nAND session_id IS NOT NULL;`,
  },
  {
    id: 6,
    label: "Index Performance Test",
    time: "Yesterday",
    status: "success",
    rows: 200,
    duration: "12ms",
    query: `SELECT e.*, u.email\nFROM events e\nJOIN users u ON e.user_id = u.id\nWHERE e.created_at > NOW() - INTERVAL '1 day';`,
  },
];

const statusColors = {
  success: { dot: "#4CAF7D", text: "#4CAF7D", label: "Success" },
  error: { dot: "#E06B6B", text: "#E06B6B", label: "Error" },
  optimized: { dot: "#C9A96E", text: "#C9A96E", label: "Optimized" },
  warning: { dot: "#E0A84A", text: "#E0A84A", label: "Warning" },
};

const HistorySidebar = ({ onSelectQuery, activeQueryId }) => {
  const [filter, setFilter] = useState("all");
  const [search, setSearch] = useState("");

  const filtered = sampleHistory.filter((h) => {
    const matchStatus = filter === "all" || h.status === filter;
    const matchSearch =
      search === "" ||
      h.label.toLowerCase().includes(search.toLowerCase());
    return matchStatus && matchSearch;
  });

  return (
    <aside
      className="flex flex-col h-full"
      style={{
        width: "240px",
        background: "#09090E",
        borderRight: "1px solid rgba(255,255,255,0.05)",
        flexShrink: 0,
      }}
    >
      {/* Header */}
      <div
        className="px-4 py-3.5"
        style={{ borderBottom: "1px solid rgba(255,255,255,0.05)" }}
      >
        <div className="flex items-center justify-between mb-3">
          <span
            className="section-label"
            style={{ color: "var(--text-muted)" }}
          >
            Query History
          </span>
          <span
            className="rounded-full px-2 py-0.5"
            style={{
              fontSize: "10px",
              background: "rgba(255,255,255,0.05)",
              color: "var(--text-muted)",
            }}
          >
            {sampleHistory.length}
          </span>
        </div>

        {/* Search */}
        <div className="relative">
          <svg
            className="absolute"
            style={{ left: "10px", top: "50%", transform: "translateY(-50%)" }}
            width="12"
            height="12"
            viewBox="0 0 12 12"
            fill="none"
          >
            <circle cx="5" cy="5" r="4" stroke="var(--text-muted)" strokeWidth="1.2" />
            <path d="M8.5 8.5l2 2" stroke="var(--text-muted)" strokeWidth="1.2" strokeLinecap="round" />
          </svg>
          <input
            type="text"
            placeholder="Search queries…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full rounded-lg pl-8 pr-3 py-1.5 text-xs"
            style={{
              background: "rgba(255,255,255,0.04)",
              border: "1px solid rgba(255,255,255,0.07)",
              color: "var(--text-secondary)",
              outline: "none",
            }}
          />
        </div>
      </div>

      {/* Filter tabs */}
      <div
        className="flex gap-1 px-3 py-2"
        style={{ borderBottom: "1px solid rgba(255,255,255,0.05)" }}
      >
        {["all", "success", "error", "optimized"].map((f) => (
          <button
            key={f}
            onClick={() => setFilter(f)}
            className="flex-1 py-1 rounded text-center"
            style={{
              fontSize: "10px",
              fontWeight: "500",
              letterSpacing: "0.03em",
              color:
                filter === f ? "var(--gold-light)" : "var(--text-muted)",
              background:
                filter === f
                  ? "rgba(201,169,110,0.1)"
                  : "transparent",
              border:
                filter === f
                  ? "1px solid rgba(201,169,110,0.2)"
                  : "1px solid transparent",
              transition: "all 0.15s",
              textTransform: "capitalize",
            }}
          >
            {f}
          </button>
        ))}
      </div>

      {/* History list */}
      <div className="flex-1 overflow-y-auto py-1">
        {filtered.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-32 gap-2">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
              <circle cx="12" cy="12" r="10" stroke="var(--text-ghost)" strokeWidth="1.5" />
              <path d="M12 8v4M12 16h.01" stroke="var(--text-ghost)" strokeWidth="1.5" strokeLinecap="round" />
            </svg>
            <span style={{ fontSize: "12px", color: "var(--text-ghost)" }}>
              No queries found
            </span>
          </div>
        ) : (
          filtered.map((item) => {
            const status = statusColors[item.status];
            const isActive = activeQueryId === item.id;
            return (
              <button
                key={item.id}
                onClick={() => onSelectQuery(item)}
                className={`history-item w-full text-left px-4 py-3 ${isActive ? "active" : ""}`}
                style={{
                  borderLeft: isActive
                    ? "2px solid var(--gold)"
                    : "2px solid transparent",
                  background: isActive
                    ? "rgba(201,169,110,0.05)"
                    : "transparent",
                }}
              >
                <div className="flex items-start justify-between gap-2 mb-1">
                  <span
                    className="leading-tight font-medium"
                    style={{
                      fontSize: "12px",
                      color: isActive ? "var(--text-primary)" : "var(--text-secondary)",
                      display: "-webkit-box",
                      WebkitLineClamp: 2,
                      WebkitBoxOrient: "vertical",
                      overflow: "hidden",
                    }}
                  >
                    {item.label}
                  </span>
                  <span
                    className="rounded-full mt-0.5 flex-shrink-0"
                    style={{
                      width: "6px",
                      height: "6px",
                      background: status.dot,
                      marginTop: "4px",
                    }}
                  />
                </div>

                <div className="flex items-center gap-3">
                  <span
                    style={{ fontSize: "10px", color: "var(--text-muted)", fontFamily: "var(--font-mono)" }}
                  >
                    {item.duration}
                  </span>
                  {item.rows > 0 && (
                    <span style={{ fontSize: "10px", color: "var(--text-ghost)" }}>
                      {item.rows.toLocaleString()} rows
                    </span>
                  )}
                  <span
                    className="ml-auto"
                    style={{ fontSize: "10px", color: "var(--text-ghost)" }}
                  >
                    {item.time}
                  </span>
                </div>
              </button>
            );
          })
        )}
      </div>

      {/* Footer */}
      <div
        className="px-4 py-3 flex items-center justify-between"
        style={{ borderTop: "1px solid rgba(255,255,255,0.05)" }}
      >
        <button
          className="btn-ghost px-3 py-1.5 rounded-lg text-xs"
          style={{ color: "var(--text-muted)" }}
        >
          Clear All
        </button>
        <button
          className="btn-ghost px-3 py-1.5 rounded-lg text-xs"
          style={{ color: "var(--text-muted)" }}
        >
          Export
        </button>
      </div>
    </aside>
  );
};

export default HistorySidebar;