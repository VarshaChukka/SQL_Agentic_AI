import React, { useState } from "react";

const SAMPLE_RESULTS = {
  columns: [
    "customer_id", "name", "segment", "total_orders", "total_revenue", "avg_order_value", "last_order_date"
  ],
  rows: [
    ["C-10482", "Meridian Technologies", "Enterprise", 24, "$148,230.00", "$6,176.25", "2024-03-12"],
    ["C-00291", "Apex Solutions Ltd.", "Enterprise", 18, "$94,870.50", "$5,270.58", "2024-03-10"],
    ["C-03847", "Stellar Dynamics", "Mid-Market", 31, "$76,440.00", "$2,466.45", "2024-03-11"],
    ["C-07291", "Northbridge Corp.", "Enterprise", 12, "$65,200.75", "$5,433.40", "2024-03-09"],
    ["C-01938", "Blue Harbor Ventures", "Mid-Market", 22, "$54,110.25", "$2,459.56", "2024-03-08"],
    ["C-05621", "Cascade Platforms", "SMB", 41, "$48,930.00", "$1,193.41", "2024-03-12"],
    ["C-08834", "Ironwood Systems", "Enterprise", 9, "$43,750.00", "$4,861.11", "2024-03-07"],
    ["C-02017", "Prism Analytics", "Mid-Market", 17, "$38,200.50", "$2,247.09", "2024-03-06"],
  ],
  totalRows: 100,
  executionTime: "142ms",
  affectedRows: null,
};

const OutputTable = ({ results = SAMPLE_RESULTS, isLoading = false }) => {
  const [sortCol, setSortCol] = useState(null);
  const [sortDir, setSortDir] = useState("asc");
  const [page, setPage] = useState(1);
  const rowsPerPage = 8;

  const handleSort = (col) => {
    if (sortCol === col) {
      setSortDir(sortDir === "asc" ? "desc" : "asc");
    } else {
      setSortCol(col);
      setSortDir("asc");
    }
  };

  if (!results) {
  return (
    <div style={{ padding: "20px", color: "gray" }}>
      No results yet. Run a query.
    </div>
  );
}

const { columns, rows, totalRows, executionTime } = results;
  return (
    <div
      className="flex flex-col h-full"
      style={{ background: "#0A0A10" }}
    >
      {/* Toolbar */}
      <div
        className="flex items-center justify-between px-4 py-2"
        style={{
          borderBottom: "1px solid rgba(255,255,255,0.05)",
          background: "#08080D",
          flexShrink: 0,
        }}
      >
        <div className="flex items-center gap-3">
          <span className="section-label">Query Results</span>
          <span
            className="badge badge-success"
          >
            {totalRows.toLocaleString()} rows
          </span>
          <span style={{ fontSize: "11px", color: "var(--text-muted)", fontFamily: "var(--font-mono)" }}>
            {executionTime}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button className="btn-ghost px-3 py-1.5 rounded-lg text-xs flex items-center gap-1.5">
            <svg width="11" height="11" viewBox="0 0 11 11" fill="none">
              <path d="M1 1h9v2L6.5 6.5V10l-2-1V6.5L1 3V1z" stroke="currentColor" strokeWidth="1" strokeLinejoin="round" />
            </svg>
            Filter
          </button>
          <button className="btn-ghost px-3 py-1.5 rounded-lg text-xs flex items-center gap-1.5">
            <svg width="11" height="11" viewBox="0 0 11 11" fill="none">
              <path d="M5.5 1v7M2 5l3.5 3.5L9 5" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
              <path d="M1 10h9" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" />
            </svg>
            Export CSV
          </button>
        </div>
      </div>

      {/* Table */}
      <div className="flex-1 overflow-auto">
        <table
          style={{
            width: "100%",
            borderCollapse: "collapse",
            fontFamily: "var(--font-mono)",
            fontSize: "12px",
          }}
        >
          <thead>
            <tr style={{ background: "#07070C", position: "sticky", top: 0, zIndex: 1 }}>
              <th
                style={{
                  width: "40px",
                  padding: "8px 12px",
                  textAlign: "center",
                  color: "var(--text-ghost)",
                  fontWeight: "400",
                  borderBottom: "1px solid rgba(255,255,255,0.06)",
                  fontSize: "10px",
                }}
              >
                #
              </th>
              {columns.map((col) => (
                <th
                  key={col}
                  onClick={() => handleSort(col)}
                  style={{
                    padding: "8px 14px",
                    textAlign: "left",
                    cursor: "pointer",
                    color: sortCol === col ? "var(--gold-light)" : "var(--text-muted)",
                    fontWeight: "500",
                    borderBottom: "1px solid rgba(255,255,255,0.06)",
                    fontSize: "10px",
                    letterSpacing: "0.05em",
                    textTransform: "uppercase",
                    whiteSpace: "nowrap",
                    userSelect: "none",
                    transition: "color 0.15s",
                  }}
                >
                  <div className="flex items-center gap-1.5">
                    {col}
                    {sortCol === col && (
                      <svg width="8" height="8" viewBox="0 0 8 8" fill="none">
                        <path
                          d={sortDir === "asc" ? "M4 6L1 2h6L4 6z" : "M4 2l3 4H1L4 2z"}
                          fill="var(--gold)"
                        />
                      </svg>
                    )}
                  </div>
                </th>
              ))}
            </tr>
          </thead>

          <tbody>
            {isLoading
              ? Array(5).fill(null).map((_, i) => (
                  <tr key={i}>
                    <td colSpan={columns.length + 1} style={{ padding: "0" }}>
                      <div
                        className="shimmer"
                        style={{
                          height: "38px",
                          background: "rgba(255,255,255,0.025)",
                          margin: "1px 0",
                        }}
                      />
                    </td>
                  </tr>
                ))
              : rows.map((row, rowIdx) => (
                  <tr
                    key={rowIdx}
                    className="group"
                    style={{
                      borderBottom: "1px solid rgba(255,255,255,0.03)",
                      transition: "background 0.1s",
                    }}
                    onMouseEnter={(e) => {
                      e.currentTarget.style.background = "rgba(255,255,255,0.025)";
                    }}
                    onMouseLeave={(e) => {
                      e.currentTarget.style.background = "transparent";
                    }}
                  >
                    <td
                      style={{
                        padding: "8px 12px",
                        textAlign: "center",
                        color: "var(--text-ghost)",
                        fontSize: "11px",
                      }}
                    >
                      {rowIdx + 1}
                    </td>
                    {row.map((cell, colIdx) => {
                      const isRevenue = columns[colIdx] === "total_revenue";
                      const isId = columns[colIdx] === "customer_id";
                      const isDate = columns[colIdx] === "last_order_date";
                      const isSegment = columns[colIdx] === "segment";

                      let cellContent = cell;
                      let cellStyle = {
                        padding: "8px 14px",
                        color: "var(--text-secondary)",
                        whiteSpace: "nowrap",
                      };

                      if (isRevenue) {
                        cellStyle.color = "#4CAF7D";
                        cellStyle.fontWeight = "500";
                      } else if (isId) {
                        cellStyle.color = "var(--text-muted)";
                      } else if (isDate) {
                        cellStyle.color = "var(--sapphire-light)";
                      }

                      return (
                        <td key={colIdx} style={cellStyle}>
                          {isSegment ? (
                            <span
                              className="rounded px-2 py-0.5"
                              style={{
                                fontSize: "10px",
                                fontFamily: "var(--font-sans)",
                                background:
                                  cell === "Enterprise"
                                    ? "rgba(201,169,110,0.1)"
                                    : cell === "Mid-Market"
                                    ? "rgba(91,141,184,0.1)"
                                    : "rgba(255,255,255,0.05)",
                                border:
                                  cell === "Enterprise"
                                    ? "1px solid rgba(201,169,110,0.2)"
                                    : cell === "Mid-Market"
                                    ? "1px solid rgba(91,141,184,0.2)"
                                    : "1px solid rgba(255,255,255,0.08)",
                                color:
                                  cell === "Enterprise"
                                    ? "var(--gold-light)"
                                    : cell === "Mid-Market"
                                    ? "var(--sapphire-light)"
                                    : "var(--text-muted)",
                              }}
                            >
                              {cell}
                            </span>
                          ) : (
                            cellContent
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      <div
        className="flex items-center justify-between px-4 py-2"
        style={{
          borderTop: "1px solid rgba(255,255,255,0.05)",
          background: "#07070C",
          flexShrink: 0,
        }}
      >
        <span style={{ fontSize: "11px", color: "var(--text-muted)", fontFamily: "var(--font-mono)" }}>
          Showing 1–{rows.length} of {totalRows} rows
        </span>

        <div className="flex items-center gap-1">
          <button
            className="btn-ghost w-7 h-7 rounded flex items-center justify-center"
            disabled={page === 1}
            onClick={() => setPage(p => Math.max(1, p - 1))}
          >
            <svg width="10" height="10" viewBox="0 0 10 10" fill="none">
              <path d="M6 2L3 5l3 3" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
          {[1, 2, 3].map((p) => (
            <button
              key={p}
              onClick={() => setPage(p)}
              className="w-7 h-7 rounded flex items-center justify-center"
              style={{
                fontSize: "11px",
                background: page === p ? "rgba(201,169,110,0.1)" : "transparent",
                border: page === p ? "1px solid rgba(201,169,110,0.2)" : "1px solid transparent",
                color: page === p ? "var(--gold-light)" : "var(--text-muted)",
              }}
            >
              {p}
            </button>
          ))}
          <button
            className="btn-ghost w-7 h-7 rounded flex items-center justify-center"
            onClick={() => setPage(p => p + 1)}
          >
            <svg width="10" height="10" viewBox="0 0 10 10" fill="none">
              <path d="M4 2l3 3-3 3" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
        </div>
      </div>
    </div>
  );
};

export default OutputTable;