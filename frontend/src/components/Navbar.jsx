import React, { useState } from "react";

const Navbar = ({ activeView, onViewChange, onToggleHistory }) => {
  const [showSettings, setShowSettings] = useState(false);

  const navItems = [
    { id: "dashboard", label: "Dashboard" },
    { id: "history", label: "History" },
    { id: "settings", label: "Settings" },
  ];

  return (
    <nav
      className="flex items-center justify-between px-6 border-b"
      style={{
        height: "56px",
        background: "linear-gradient(180deg, #0D0D13 0%, #0A0A0F 100%)",
        borderColor: "rgba(255,255,255,0.06)",
        flexShrink: 0,
      }}
    >
      {/* Left — Logo + Title */}
      <div className="flex items-center gap-4">
        {/* Sidebar toggle */}
        <button
          onClick={onToggleHistory}
          className="btn-ghost flex items-center justify-center rounded-lg p-2 tooltip"
          data-tip="Toggle History"
          style={{ width: "34px", height: "34px" }}
        >
          <svg width="15" height="12" viewBox="0 0 15 12" fill="none">
            <rect y="0" width="15" height="1.5" rx="0.75" fill="currentColor" opacity="0.6" />
            <rect y="5.25" width="10" height="1.5" rx="0.75" fill="currentColor" opacity="0.6" />
            <rect y="10.5" width="15" height="1.5" rx="0.75" fill="currentColor" opacity="0.6" />
          </svg>
        </button>

        {/* Logo mark */}
        <div className="flex items-center gap-2.5">
          <div
            className="flex items-center justify-center rounded-lg"
            style={{
              width: "32px",
              height: "32px",
              background: "linear-gradient(135deg, rgba(201,169,110,0.2), rgba(201,169,110,0.05))",
              border: "1px solid rgba(201,169,110,0.25)",
            }}
          >
            <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
              <path
                d="M2 4h12M2 8h8M2 12h10"
                stroke="#C9A96E"
                strokeWidth="1.5"
                strokeLinecap="round"
              />
              <circle cx="13" cy="8" r="2.5" stroke="#7AADD4" strokeWidth="1.2" fill="none" />
              <path d="M13 6.5v3M11.5 8h3" stroke="#7AADD4" strokeWidth="1" strokeLinecap="round" />
            </svg>
          </div>

          <div>
            <h1
              className="leading-none"
              style={{
                fontFamily: "var(--font-serif)",
                fontSize: "17px",
                fontWeight: "600",
                color: "var(--text-primary)",
                letterSpacing: "-0.01em",
              }}
            >
              QueryMind
            </h1>
            <p
              className="leading-none mt-0.5"
              style={{ fontSize: "10px", color: "var(--text-muted)", letterSpacing: "0.06em" }}
            >
              AI SQL DEBUGGER
            </p>
          </div>
        </div>
      </div>

      {/* Center — Nav Items */}
      <div className="flex items-center gap-1">
        {navItems.map((item) => (
          <button
            key={item.id}
            onClick={() => onViewChange(item.id)}
            className="relative px-4 py-1.5 rounded-lg text-sm font-medium transition-all duration-200"
            style={{
              color: activeView === item.id ? "var(--gold-light)" : "var(--text-muted)",
              background:
                activeView === item.id
                  ? "rgba(201,169,110,0.08)"
                  : "transparent",
              border:
                activeView === item.id
                  ? "1px solid rgba(201,169,110,0.15)"
                  : "1px solid transparent",
            }}
          >
            {item.label}
            {activeView === item.id && (
              <span
                className="absolute bottom-0 left-1/2 rounded-full"
                style={{
                  width: "20px",
                  height: "2px",
                  background: "var(--gold)",
                  transform: "translateX(-50%) translateY(1px)",
                  opacity: 0.7,
                }}
              />
            )}
          </button>
        ))}
      </div>

      {/* Right — Status + Actions */}
      <div className="flex items-center gap-3">
        {/* Connection status */}
        <div className="flex items-center gap-2">
          <span
            className="rounded-full animate-pulse"
            style={{ width: "7px", height: "7px", background: "#4CAF7D" }}
          />
          <span style={{ fontSize: "12px", color: "var(--text-muted)" }}>
            PostgreSQL 15
          </span>
        </div>

        <div style={{ width: "1px", height: "20px", background: "var(--border)" }} />

        {/* New query */}
        <button
          className="btn-primary flex items-center gap-2 px-3 py-1.5 rounded-lg text-sm font-medium"
        >
          <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
            <path d="M6 1v10M1 6h10" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
          </svg>
          New Query
        </button>

        {/* Settings */}
        <button
          onClick={() => setShowSettings(!showSettings)}
          className="btn-ghost flex items-center justify-center rounded-lg tooltip"
          data-tip="Settings"
          style={{ width: "34px", height: "34px" }}
        >
          <svg width="15" height="15" viewBox="0 0 15 15" fill="none">
            <path
              fillRule="evenodd"
              clipRule="evenodd"
              d="M7.5 9.5a2 2 0 100-4 2 2 0 000 4zM5.5 7.5a2 2 0 114 0 2 2 0 01-4 0z"
              fill="currentColor"
              opacity="0.6"
            />
            <path
              d="M7.5 1.5v1.2M7.5 12.3v1.2M1.5 7.5h1.2M12.3 7.5h1.2M3.08 3.08l.85.85M11.07 11.07l.85.85M11.07 3.08l-.85.85M3.93 11.07l-.85.85"
              stroke="currentColor"
              strokeWidth="1.2"
              strokeLinecap="round"
              opacity="0.6"
            />
          </svg>
        </button>
      </div>
    </nav>
  );
};

export default Navbar;