import React, { useState, useRef, useEffect, useCallback } from "react";

/* =============================================
   SQL Syntax Highlighter
   ============================================= */
const SQL_KEYWORDS = [
  "SELECT", "FROM", "WHERE", "JOIN", "LEFT", "RIGHT", "INNER", "OUTER", "FULL",
  "CROSS", "ON", "AS", "AND", "OR", "NOT", "IN", "EXISTS", "HAVING", "GROUP",
  "BY", "ORDER", "LIMIT", "OFFSET", "INSERT", "INTO", "UPDATE", "SET", "DELETE",
  "CREATE", "DROP", "ALTER", "TABLE", "INDEX", "VIEW", "WITH", "UNION", "ALL",
  "DISTINCT", "CASE", "WHEN", "THEN", "ELSE", "END", "NULL", "IS", "LIKE",
  "BETWEEN", "ASC", "DESC", "USING", "VALUES", "RETURNING", "EXPLAIN", "ANALYZE",
];

const SQL_FUNCTIONS = [
  "COUNT", "SUM", "AVG", "MIN", "MAX", "COALESCE", "NULLIF", "CAST", "CONVERT",
  "DATE_TRUNC", "DATE_PART", "NOW", "CURRENT_TIMESTAMP", "EXTRACT", "TO_CHAR",
  "CONCAT", "LOWER", "UPPER", "TRIM", "LENGTH", "SUBSTRING", "REPLACE",
  "ROW_NUMBER", "RANK", "DENSE_RANK", "LEAD", "LAG", "FIRST_VALUE", "LAST_VALUE",
  "OVER", "PARTITION", "INTERVAL", "ARRAY_AGG", "STRING_AGG", "JSONB_AGG",
];

function highlightSQL(code) {
  // Escape HTML first
  const escaped = code
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");

  // Split into tokens and apply highlighting
  const lines = escaped.split("\n").map((line) => {
    // Comments
    let result = line.replace(/(--[^\n]*)/g, '<span class="sql-comment">$1</span>');

    // Strings (single-quoted)
    result = result.replace(/('(?:[^']|'')*')/g, '<span class="sql-string">$1</span>');

    // Keywords
    const kwPattern = new RegExp(
      `\\b(${SQL_KEYWORDS.join("|")})\\b`,
      "gi"
    );
    result = result.replace(kwPattern, (match) =>
      `<span class="sql-keyword">${match.toUpperCase()}</span>`
    );

    // Functions (before parenthesis)
    const fnPattern = new RegExp(
      `\\b(${SQL_FUNCTIONS.join("|")})(?=\\s*\\()`,
      "gi"
    );
    result = result.replace(fnPattern, (match) =>
      `<span class="sql-function">${match.toUpperCase()}</span>`
    );

    // Numbers
    result = result.replace(
      /\b(\d+\.?\d*)\b/g,
      '<span class="sql-number">$1</span>'
    );

    // Operators
    result = result.replace(
      /(=|!=|<>|<=|>=|<|>|\*)/g,
      '<span class="sql-operator">$1</span>'
    );

    return result;
  });

  return lines.join("\n");
}

/* =============================================
   Line Numbers Component
   ============================================= */
const LineNumbers = ({ code, scrollTop }) => {
  const lines = code.split("\n");
  const ref = useRef(null);

  useEffect(() => {
    if (ref.current) {
      ref.current.scrollTop = scrollTop;
    }
  }, [scrollTop]);

  return (
    <div
      ref={ref}
      className="overflow-hidden select-none"
      style={{
        width: "48px",
        padding: "16px 0",
        background: "rgba(0,0,0,0.2)",
        borderRight: "1px solid rgba(255,255,255,0.04)",
        fontFamily: "var(--font-mono)",
        fontSize: "13px",
        lineHeight: "1.7",
        color: "var(--text-ghost)",
        textAlign: "right",
        paddingRight: "12px",
        flexShrink: 0,
      }}
    >
      {lines.map((_, i) => (
        <div key={i} style={{ color: i === lines.length - 1 && lines[i] === "" ? "transparent" : undefined }}>
          {i + 1}
        </div>
      ))}
    </div>
  );
};

/* =============================================
   Action Button
   ============================================= */
const ActionButton = ({ icon, label, onClick, variant = "ghost", disabled = false, loading = false }) => {
  const variantStyles = {
    ghost: "btn-ghost",
    primary: "btn-primary",
    sapphire: "btn-sapphire",
  };

  return (
    <button
      onClick={onClick}
      disabled={disabled || loading}
      className={`${variantStyles[variant]} flex items-center gap-2 px-3 py-1.5 rounded-lg text-sm font-medium tooltip`}
      data-tip={label}
      style={{ opacity: disabled ? 0.4 : 1 }}
    >
      {loading ? (
        <svg
          width="14"
          height="14"
          viewBox="0 0 14 14"
          fill="none"
          className="animate-spin"
        >
          <circle cx="7" cy="7" r="5.5" stroke="currentColor" strokeWidth="1.5" strokeDasharray="17.28" strokeDashoffset="8.64" />
        </svg>
      ) : (
        icon
      )}
      <span className="hidden sm:inline">{label}</span>
    </button>
  );
};

/* =============================================
   Run Icon
   ============================================= */
const RunIcon = () => (
  <svg width="12" height="13" viewBox="0 0 12 13" fill="none">
    <path d="M2.5 2L10.5 6.5L2.5 11V2Z" fill="currentColor" />
  </svg>
);

const DebugIcon = () => (
  <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
    <path d="M5 2h4M7 2v3M3 5h8M4 5l-1.5 1.5M10 5l1.5 1.5M2.5 7H4M10 7h1.5M4 10l-1.5 1.5M10 10l1.5 1.5M4 12h6M7 9v3" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" />
    <rect x="4" y="5" width="6" height="7" rx="1" stroke="currentColor" strokeWidth="1.2" />
  </svg>
);

const OptimizeIcon = () => (
  <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
    <path d="M7 1l1.5 3.5L12 5.5l-2.5 2.5.6 3.5L7 9.75 3.9 11.5l.6-3.5L2 5.5l3.5-1L7 1z" stroke="currentColor" strokeWidth="1.2" strokeLinejoin="round" />
  </svg>
);

const FormatIcon = () => (
  <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
    <path d="M2 3h10M2 7h6M2 11h8M10 9l2 2-2 2" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
  </svg>
);

/* =============================================
   Default Query
   ============================================= */
const DEFAULT_QUERY = `-- Analyze customer order patterns with revenue metrics
SELECT
  c.customer_id,
  c.name,
  c.segment,
  COUNT(DISTINCT o.order_id)    AS total_orders,
  SUM(oi.quantity * oi.price)   AS total_revenue,
  AVG(oi.quantity * oi.price)   AS avg_order_value,
  MAX(o.created_at)             AS last_order_date
FROM customers c
INNER JOIN orders o
  ON c.customer_id = o.customer_id
INNER JOIN order_items oi
  ON o.order_id = oi.order_id
WHERE
  o.status != 'cancelled'
  AND o.created_at >= DATE_TRUNC('year', NOW())
GROUP BY
  c.customer_id, c.name, c.segment
HAVING
  COUNT(DISTINCT o.order_id) > 5
ORDER BY
  total_revenue DESC
LIMIT 100;`;

/* =============================================
   EDITOR PANEL
   ============================================= */
const EditorPanel = ({ onRun, onDebug, onOptimize, isLoading, query, setQuery }) => {
  const textareaRef = useRef(null);
  const highlightRef = useRef(null);
  const [scrollTop, setScrollTop] = useState(0);
  const [cursorLine, setCursorLine] = useState(1);

  const syncScroll = useCallback(() => {
    if (textareaRef.current && highlightRef.current) {
      highlightRef.current.scrollTop = textareaRef.current.scrollTop;
      highlightRef.current.scrollLeft = textareaRef.current.scrollLeft;
      setScrollTop(textareaRef.current.scrollTop);
    }
  }, []);

  const handleChange = (e) => {
    setQuery(e.target.value);
  };

  const handleKeyDown = (e) => {
    // Tab → 2 spaces
    if (e.key === "Tab") {
      e.preventDefault();
      const start = e.target.selectionStart;
      const end = e.target.selectionEnd;
      const newVal = query.substring(0, start) + "  " + query.substring(end);
      setQuery(newVal);
      requestAnimationFrame(() => {
        textareaRef.current.selectionStart = start + 2;
        textareaRef.current.selectionEnd = start + 2;
      });
    }
    // Ctrl/Cmd + Enter → Run
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      onRun(query);
    }
    // Track cursor line
    requestAnimationFrame(() => {
      if (textareaRef.current) {
        const pos = textareaRef.current.selectionStart;
        const lines = query.substring(0, pos).split("\n");
        setCursorLine(lines.length);
      }
    });
  };

  // Format SQL (simple pretty-printer)
  const formatSQL = () => {
    const keywords = ["SELECT", "FROM", "WHERE", "JOIN", "LEFT JOIN", "RIGHT JOIN", "INNER JOIN",
      "OUTER JOIN", "ON", "GROUP BY", "ORDER BY", "HAVING", "LIMIT", "OFFSET",
      "UNION", "UNION ALL", "WITH", "INSERT INTO", "UPDATE", "SET", "VALUES"];
    let formatted = query;
    keywords.forEach((kw) => {
      const re = new RegExp(`\\b${kw}\\b`, "gi");
      formatted = formatted.replace(re, `\n${kw.toUpperCase()}`);
    });
    // Clean up extra blank lines
    formatted = formatted.replace(/\n{3,}/g, "\n\n").trim();
    setQuery(formatted);
  };

  return (
    <div
      className="flex flex-col h-full"
      style={{ background: "#0D0D13" }}
    >
      {/* Editor Toolbar */}
      <div
        className="flex items-center justify-between px-4 py-2"
        style={{
          borderBottom: "1px solid rgba(255,255,255,0.05)",
          background: "#0A0A0F",
          flexShrink: 0,
        }}
      >
        {/* Left — File label */}
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2">
            <svg width="12" height="14" viewBox="0 0 12 14" fill="none">
              <path d="M1 1.5A.5.5 0 011.5 1h6l3 3v9a.5.5 0 01-.5.5h-8A.5.5 0 011 13V1.5z" stroke="var(--text-muted)" strokeWidth="1" />
              <path d="M7.5 1v3h3" stroke="var(--text-muted)" strokeWidth="1" />
            </svg>
            <span style={{ fontSize: "12px", color: "var(--text-muted)", fontFamily: "var(--font-mono)" }}>
              query.sql
            </span>
          </div>
          <span
            className="rounded-full px-2 py-0.5"
            style={{
              fontSize: "10px",
              background: "rgba(76,175,125,0.1)",
              border: "1px solid rgba(76,175,125,0.2)",
              color: "#4CAF7D",
            }}
          >
            SQL
          </span>
        </div>

        {/* Right — Actions */}
        <div className="flex items-center gap-2">
          <ActionButton
            icon={<FormatIcon />}
            label="Format"
            onClick={formatSQL}
            variant="ghost"
          />
          <ActionButton
            icon={<DebugIcon />}
            label="Debug"
            onClick={() => onDebug(query)}
            variant="ghost"
            loading={isLoading === "debug"}
          />
          <ActionButton
            icon={<OptimizeIcon />}
            label="Optimize"
            onClick={() => onOptimize(query)}
            variant="ghost"
            loading={isLoading === "optimize"}
          />
          <div style={{ width: "1px", height: "20px", background: "rgba(255,255,255,0.06)" }} />
          <ActionButton
            icon={<RunIcon />}
            label="Run"
            onClick={() => onRun(query)}
            variant="primary"
            loading={isLoading === "run"}
          />
        </div>
      </div>

      {/* Editor Body */}
      <div className="flex flex-1 overflow-hidden">
        {/* Line Numbers */}
        <LineNumbers code={query} scrollTop={scrollTop} />

        {/* Editor + Highlight area */}
        <div className="editor-wrapper flex-1">
          {/* Syntax Highlight Layer */}
          <pre
            ref={highlightRef}
            className="editor-highlight"
            aria-hidden="true"
            dangerouslySetInnerHTML={{ __html: highlightSQL(query) + "\n" }}
          />

          {/* Textarea input */}
          <textarea
            ref={textareaRef}
            className="editor-textarea"
            value={query}
            onChange={handleChange}
            onKeyDown={handleKeyDown}
            onScroll={syncScroll}
            spellCheck={false}
            autoCorrect="off"
            autoCapitalize="off"
            autoComplete="off"
            data-gramm="false"
            placeholder="Enter your SQL query…"
          />
        </div>
      </div>

      {/* Status Bar */}
      <div
        className="flex items-center justify-between px-4"
        style={{
          height: "28px",
          borderTop: "1px solid rgba(255,255,255,0.04)",
          background: "#08080D",
          flexShrink: 0,
        }}
      >
        <div className="flex items-center gap-4">
          <span style={{ fontSize: "11px", color: "var(--text-ghost)", fontFamily: "var(--font-mono)" }}>
            Ln {cursorLine}, Col 1
          </span>
          <span style={{ fontSize: "11px", color: "var(--text-ghost)" }}>
            {query.split("\n").length} lines
          </span>
          <span style={{ fontSize: "11px", color: "var(--text-ghost)" }}>
            {query.length} chars
          </span>
        </div>
        <div className="flex items-center gap-3">
          <span style={{ fontSize: "11px", color: "var(--text-ghost)" }}>
            ⌘+Enter to run
          </span>
          <span style={{ fontSize: "11px", color: "var(--text-ghost)" }}>
            UTF-8
          </span>
        </div>
      </div>
    </div>
  );
};

export { DEFAULT_QUERY };
export default EditorPanel;