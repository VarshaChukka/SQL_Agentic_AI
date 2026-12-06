import React, { useState } from "react";
import Navbar from "./components/Navbar";
import Dashboard from "./pages/Dashboard";
import "./index.css";

function App() {
  const [activeView, setActiveView] = useState("dashboard");
  const [showHistory, setShowHistory] = useState(true);

  return (
    <div
      className="flex flex-col noise-overlay"
      style={{
        height: "100vh",
        background: "var(--ink-950)",
        overflow: "hidden",
        position: "relative",
      }}
    >
      {/* Ambient gradient — top left */}
      <div
        style={{
          position: "fixed",
          top: "-120px",
          left: "-120px",
          width: "400px",
          height: "400px",
          borderRadius: "50%",
          background: "radial-gradient(circle, rgba(201,169,110,0.04) 0%, transparent 70%)",
          pointerEvents: "none",
          zIndex: 0,
        }}
      />
      {/* Ambient gradient — bottom right */}
      <div
        style={{
          position: "fixed",
          bottom: "-80px",
          right: "-80px",
          width: "320px",
          height: "320px",
          borderRadius: "50%",
          background: "radial-gradient(circle, rgba(91,141,184,0.04) 0%, transparent 70%)",
          pointerEvents: "none",
          zIndex: 0,
        }}
      />

      {/* Navbar */}
      <div style={{ position: "relative", zIndex: 10 }}>
        <Navbar
          activeView={activeView}
          onViewChange={setActiveView}
          onToggleHistory={() => setShowHistory((s) => !s)}
        />
      </div>

      {/* Main content */}
      <div
        className="flex-1 overflow-hidden"
        style={{ position: "relative", zIndex: 1 }}
      >
        {activeView === "dashboard" && (
          <Dashboard showHistory={showHistory} />
        )}
        {activeView === "history" && (
          <div className="flex items-center justify-center h-full">
            <div className="text-center">
              <h2
                style={{
                  fontFamily: "var(--font-serif)",
                  fontSize: "28px",
                  fontWeight: "500",
                  color: "var(--text-muted)",
                  marginBottom: "8px",
                }}
              >
                Full History
              </h2>
              <p style={{ fontSize: "14px", color: "var(--text-ghost)" }}>
                Complete query history with filtering and search
              </p>
            </div>
          </div>
        )}
        {activeView === "settings" && (
          <div className="flex items-center justify-center h-full">
            <div className="text-center">
              <h2
                style={{
                  fontFamily: "var(--font-serif)",
                  fontSize: "28px",
                  fontWeight: "500",
                  color: "var(--text-muted)",
                  marginBottom: "8px",
                }}
              >
                Settings
              </h2>
              <p style={{ fontSize: "14px", color: "var(--text-ghost)" }}>
                Database connections, AI preferences, and display settings
              </p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default App;