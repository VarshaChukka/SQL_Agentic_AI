import React, { useState, useCallback } from "react";
import EditorPanel, { DEFAULT_QUERY } from "../components/EditorPanel";
import AssistantPanel, { generateResponse } from "../components/AssistantPanel";
import ExecutionPlan from "../components/ExecutionPlan";
import OutputTable from "../components/OutputTable";
import HistorySidebar from "../components/HistorySidebar";

/* =============================================
   RESIZABLE DIVIDER
   ============================================= */
const ResizeDivider = ({ onDrag }) => {
  const [dragging, setDragging] = useState(false);

  const handleMouseDown = (e) => {
    e.preventDefault();
    setDragging(true);
    const startX = e.clientX;
    const move = (ev) => onDrag(ev.clientX - startX);
    const up = () => {
      setDragging(false);
      window.removeEventListener("mousemove", move);
      window.removeEventListener("mouseup", up);
    };
    window.addEventListener("mousemove", move);
    window.addEventListener("mouseup", up);
  };

  return (
    <div
      onMouseDown={handleMouseDown}
      className={`resize-handle ${dragging ? "dragging" : ""}`}
      style={{
        width: "4px",
        cursor: "col-resize",
        background: dragging ? "rgba(201,169,110,0.3)" : "transparent",
        transition: "background 0.2s",
        flexShrink: 0,
        position: "relative",
        zIndex: 10,
      }}
    >
      {/* Visual handle */}
      <div
        style={{
          position: "absolute",
          top: "50%",
          left: "50%",
          transform: "translate(-50%, -50%)",
          width: "4px",
          height: "40px",
          borderRadius: "2px",
          background: dragging ? "rgba(201,169,110,0.5)" : "rgba(255,255,255,0.08)",
          transition: "background 0.2s",
        }}
      />
    </div>
  );
};

/* =============================================
   BOTTOM TABS
   ============================================= */
const BottomTab = ({ id, label, icon, active, onClick, badge }) => (
  <button
    onClick={() => onClick(id)}
    className="flex items-center gap-2 px-4 py-0 h-full relative"
    style={{
      color: active ? "var(--text-primary)" : "var(--text-muted)",
      fontSize: "12px",
      fontWeight: "500",
      borderRight: "1px solid rgba(255,255,255,0.05)",
      background: active ? "rgba(255,255,255,0.03)" : "transparent",
      transition: "all 0.15s",
    }}
  >
    <span style={{ color: active ? "var(--gold)" : "var(--text-ghost)" }}>{icon}</span>
    {label}
    {badge && (
      <span
        className="rounded-full px-1.5 py-0.5"
        style={{
          fontSize: "9px",
          background: "rgba(76,175,125,0.15)",
          border: "1px solid rgba(76,175,125,0.2)",
          color: "#4CAF7D",
        }}
      >
        {badge}
      </span>
    )}
    {active && (
      <span
        style={{
          position: "absolute",
          bottom: 0,
          left: 0,
          right: 0,
          height: "2px",
          background: "var(--gold)",
          opacity: 0.7,
        }}
      />
    )}
  </button>
);

/* =============================================
   DASHBOARD
   ============================================= */
const Dashboard = () => {
  const [query, setQuery] = useState(DEFAULT_QUERY);
  const [aiResult, setAiResult] = useState(null);
  const [isLoading, setIsLoading] = useState(null); // 'run' | 'debug' | 'optimize' | null
  const [queryType, setQueryType] = useState(null);
  const [planExpanded, setPlanExpanded] = useState(false);
  const [bottomTab, setBottomTab] = useState("results");
  const [showHistory, setShowHistory] = useState(true);
  const [activeQueryId, setActiveQueryId] = useState(null);
  const [editorWidth, setEditorWidth] = useState(52); // percent
  const [bottomHeight, setBottomHeight] = useState(260); // px

  const runQuery = async (query) => {
  const res = await fetch("http://localhost:5000/query", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ query }),
  });

  return res.json();
};

  /* Simulate API call */
  const simulateQuery = useCallback(async (type) => {
  setIsLoading(type);
  setAiResult(null);
  setQueryType(type);

  try {
    if (type === "run") {
      const result = await runQuery(query);  // 🔥 real backend call
      setAiResult(result);
    } else {
      const response = generateResponse(type); // keep debug/optimize fake for now
      setAiResult(response);
    }
  } catch (err) {
    console.error(err);
  }

  setIsLoading(null);

  if (type === "run") setBottomTab("results");
}, [query]);

  const handleRun = async (q) => {   // ✅ must take 'q'
  setIsLoading("run");
  setAiResult(null);

  try {
    const res = await fetch("http://localhost:5000/query", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ query: q }), // ✅ use q here
    });

    const data = await res.json();
    setAiResult(data);
  } catch (err) {
    console.error(err);
  }

  setIsLoading(null);
  setBottomTab("results");
};

  const handleDebug = useCallback((q) => simulateQuery("debug"), [simulateQuery]);
  const handleOptimize = useCallback((q) => simulateQuery("optimize"), [simulateQuery]);

  const handleSelectHistory = (item) => {
    setQuery(item.query);
    setActiveQueryId(item.id);
    setAiResult(null);
    setQueryType(null);
  };

  const handleEditorResize = (dx) => {
    const totalPx = window.innerWidth - (showHistory ? 240 : 0);
    const pct = (dx / totalPx) * 100;
    setEditorWidth((w) => Math.min(75, Math.max(30, w + pct)));
  };

  return (
    <div
      className="flex flex-col"
      style={{ height: "100%", background: "var(--ink-950)", overflow: "hidden" }}
    >
      {/* Main Layout — Sidebar + Panels */}
      <div className="flex flex-1 overflow-hidden">
        {/* History Sidebar */}
        {showHistory && (
          <HistorySidebar
            onSelectQuery={handleSelectHistory}
            activeQueryId={activeQueryId}
          />
        )}

        {/* Center — Editor + Assistant (split) + bottom panels */}
        <div className="flex flex-col flex-1 overflow-hidden">
          {/* Top split area */}
          <div
            className="flex flex-1 overflow-hidden"
            style={{ minHeight: 0 }}
          >
            {/* Left — SQL Editor */}
            <div
              style={{
                width: `${editorWidth}%`,
                minWidth: "300px",
                flexShrink: 0,
                display: "flex",
                flexDirection: "column",
                overflow: "hidden",
              }}
            >
              <EditorPanel
                onRun={handleRun}
                onDebug={handleDebug}
                onOptimize={handleOptimize}
                isLoading={isLoading}
                query={query}
                setQuery={setQuery}
              />
            </div>

            {/* Resize Handle */}
            <ResizeDivider onDrag={handleEditorResize} />

            {/* Right — AI Assistant */}
            <div
              style={{
                flex: 1,
                minWidth: "280px",
                overflow: "hidden",
                display: "flex",
                flexDirection: "column",
              }}
            >
              <AssistantPanel
                result={aiResult}
                isLoading={!!isLoading}
                queryType={queryType}
              />
            </div>
          </div>

          {/* Bottom Panel Tabs */}
          <div
            className="flex flex-col"
            style={{
              borderTop: "1px solid rgba(255,255,255,0.05)",
              height: `${bottomHeight}px`,
              flexShrink: 0,
              background: "#0A0A10",
            }}
          >
            {/* Tab Bar */}
            <div
              className="flex items-center"
              style={{
                height: "38px",
                borderBottom: "1px solid rgba(255,255,255,0.05)",
                background: "#08080D",
                flexShrink: 0,
              }}
            >
              <BottomTab
                id="results"
                label="Results"
                icon={
                  <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
                    <rect x="1" y="1" width="10" height="10" rx="1.5" stroke="currentColor" strokeWidth="1" />
                    <path d="M1 4h10M4 4v7" stroke="currentColor" strokeWidth="1" />
                  </svg>
                }
                active={bottomTab === "results"}
                onClick={setBottomTab}
                badge="100"
              />
              <BottomTab
                id="plan"
                label="Execution Plan"
                icon={
                  <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
                    <rect x="1" y="1" width="4" height="3" rx="0.75" stroke="currentColor" strokeWidth="1" />
                    <rect x="7" y="1" width="4" height="3" rx="0.75" stroke="currentColor" strokeWidth="1" />
                    <rect x="4" y="8" width="4" height="3" rx="0.75" stroke="currentColor" strokeWidth="1" />
                    <path d="M3 4v2h3v2M9 4v2H6" stroke="currentColor" strokeWidth="1" />
                  </svg>
                }
                active={bottomTab === "plan"}
                onClick={setBottomTab}
              />
              <BottomTab
                id="messages"
                label="Messages"
                icon={
                  <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
                    <circle cx="6" cy="6" r="4.5" stroke="currentColor" strokeWidth="1" />
                    <path d="M4 6h4M6 4v4" stroke="currentColor" strokeWidth="1" strokeLinecap="round" />
                  </svg>
                }
                active={bottomTab === "messages"}
                onClick={setBottomTab}
              />

              {/* Right side controls */}
              <div className="ml-auto flex items-center gap-2 px-3">
                <button
                  onClick={() => setBottomHeight(h => h === 260 ? 380 : 260)}
                  className="btn-ghost w-7 h-7 rounded flex items-center justify-center tooltip"
                  data-tip="Toggle height"
                >
                  <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
                    <path
                      d={bottomHeight > 280 ? "M2 8l4-4 4 4" : "M2 4l4 4 4-4"}
                      stroke="currentColor"
                      strokeWidth="1.2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                </button>
              </div>
            </div>

            {/* Tab Content */}
            <div className="flex-1 overflow-hidden">
              {bottomTab === "results" && (
                <OutputTable 
                  results={aiResult?.results || { columns: [], rows: [], totalRows: 0, executionTime: "" }} 
                  isLoading={isLoading === "run"} 
                />
              )}
              {bottomTab === "plan" && (
                <ExecutionPlan
                  isExpanded={true}
                  onToggle={() => {}}
                />
              )}
              {bottomTab === "messages" && (
                <div className="flex items-center justify-center h-full">
                  <div className="text-center">
                    <p style={{ fontSize: "13px", color: "var(--text-muted)" }}>
                      No messages or warnings for this query.
                    </p>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;