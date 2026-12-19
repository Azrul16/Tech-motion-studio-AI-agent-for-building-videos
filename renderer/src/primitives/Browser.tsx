/* TechMotion Studio V2 - Browser Primitive */
import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";

interface BrowserProps {
  url: string;
  typeProgress?: number;
  showSpinner?: boolean;
  showDNSQuery?: boolean;
  queryProgress?: number;
  showConnectionState?: boolean;
  tcpProgress?: number;
  tlsProgress?: number;
  established?: boolean;
  showRequest?: boolean;
  requestProgress?: number;
  responseProgress?: number;
  pageLoaded?: boolean;
  finalProgress?: number;
}

export const Browser: React.FC<BrowserProps> = ({
  url,
  typeProgress = 0,
  showSpinner = false,
  showDNSQuery = false,
  queryProgress = 0,
  showConnectionState = false,
  tcpProgress = 0,
  tlsProgress = 0,
  established = false,
  showRequest = false,
  requestProgress = 0,
  responseProgress = 0,
  pageLoaded = false,
  finalProgress = 0,
}) => {
  const frame = useCurrentFrame();
  const spinnerRotation = (frame * 10) % 360;

  const typedUrl = url.slice(0, Math.floor(url.length * typeProgress));

  const connectionState = showConnectionState ? (
    <div
      style={{
        position: "absolute",
        top: 8,
        right: 8,
        display: "flex",
        gap: 8,
        alignItems: "center",
        fontSize: 11,
        fontFamily: "'JetBrains Mono', monospace",
      }}
    >
      <div
        style={{
          padding: "2px 6px",
          borderRadius: 3,
          background: tcpProgress > 0 ? "#3fb950" : "#21262d",
          color: tcpProgress > 0 ? "#0d1117" : "#8b949e",
        }}
      >
        TCP
      </div>
      <div
        style={{
          padding: "2px 6px",
          borderRadius: 3,
          background: tlsProgress > 0 ? "#a371f7" : "#21262d",
          color: tlsProgress > 0 ? "#0d1117" : "#8b949e",
        }}
      >
        TLS
      </div>
      {established && (
        <div
          style={{
            padding: "2px 6px",
            borderRadius: 3,
            background: "#58a6ff",
            color: "#0d1117",
            animation: "pulse 1s infinite",
          }}
        >
          Secure
        </div>
      )}
    </div>
  ) : null;

  const dnsIndicator = showDNSQuery ? (
    <div
      style={{
        position: "absolute",
        top: 8,
        right: 8,
        display: "flex",
        gap: 8,
        alignItems: "center",
        fontSize: 11,
        fontFamily: "'JetBrains Mono', monospace",
      }}
    >
      <div
        style={{
          padding: "2px 6px",
          borderRadius: 3,
          background: queryProgress > 0 ? "#d29922" : "#21262d",
          color: queryProgress > 0 ? "#0d1117" : "#8b949e",
        }}
      >
        DNS Query
      </div>
      {queryProgress === 1 && (
        <div
          style={{
            padding: "2px 6px",
            borderRadius: 3,
            background: "#3fb950",
            color: "#0d1117",
          }}
        >
          Resolved
        </div>
      )}
    </div>
  ) : null;

  const requestIndicator = showRequest ? (
    <div
      style={{
        position: "absolute",
        top: 8,
        right: 8,
        display: "flex",
        gap: 8,
        alignItems: "center",
        fontSize: 11,
        fontFamily: "'JetBrains Mono', monospace",
      }}
    >
      <div
        style={{
          padding: "2px 6px",
          borderRadius: 3,
          background: requestProgress > 0 ? "#58a6ff" : "#21262d",
          color: requestProgress > 0 ? "#0d1117" : "#8b949e",
        }}
      >
        Request
      </div>
      {responseProgress > 0 && (
        <div
          style={{
            padding: "2px 6px",
            borderRadius: 3,
            background: "#3fb950",
            color: "#0d1117",
          }}
        >
          Response
        </div>
      )}
    </div>
  ) : null;

  const pageContent = pageLoaded ? (
    <div style={{ padding: 20, color: "#e6edf3", fontFamily: "system-ui, sans-serif" }}>
      <h1 style={{ color: "#58a6ff", marginBottom: 16 }}>Example Domain</h1>
      <p style={{ color: "#8b949e", lineHeight: 1.6, marginBottom: 24 }}>
        This domain is for use in illustrative examples in documents.
      </p>
      <button
        style={{
          background: "#58a6ff",
          color: "#0d1117",
          border: "none",
          padding: "12px 24px",
          fontSize: 14,
          borderRadius: 6,
          cursor: "pointer",
        }}
      >
        Click Me
      </button>
    </div>
  ) : (
    <div style={{ padding: 20, color: "#8b949e", fontFamily: "system-ui, sans-serif" }}>
      <div style={{ opacity: 0.5 }}>Loading...</div>
      {showSpinner && (
        <div
          style={{
            width: 20,
            height: 20,
            border: "2px solid #30363d",
            borderTopColor: "#58a6ff",
            borderRadius: "50%",
            marginTop: 16,
            animation: `spin 1s linear infinite`,
          }}
        />
      )}
    </div>
  );

  return (
    <AbsoluteFill
      style={{
        display: "flex",
        flexDirection: "column",
        background: "#0d1117",
        position: "relative",
      }}
    >
      {/* Browser Chrome */}
      <div
        style={{
          height: 36,
          background: "#161b22",
          borderBottom: "1px solid #30363d",
          display: "flex",
          alignItems: "center",
          padding: "0 12px",
          gap: 8,
        }}
      >
        {/* Traffic lights */}
        <div style={{ display: "flex", gap: 6 }}>
          <div style={{ width: 12, height: 12, borderRadius: "50%", background: "#ff5f57" }} />
          <div style={{ width: 12, height: 12, borderRadius: "50%", background: "#ffbd2e" }} />
          <div style={{ width: 12, height: 12, borderRadius: "50%", background: "#28ca42" }} />
        </div>

        {/* Address bar */}
        <div
          style={{
            flex: 1,
            height: 24,
            background: "#0d1117",
            border: "1px solid #30363d",
            borderRadius: 4,
            display: "flex",
            alignItems: "center",
            padding: "0 10px",
            fontSize: 12,
            fontFamily: "'JetBrains Mono', monospace",
            color: "#e6edf3",
            position: "relative",
          }}
        >
          <span style={{ color: "#8b949e", marginRight: 6 }}>🔒</span>
          <span>{typedUrl}</span>
          {typeProgress < 1 && typeProgress > 0 && (
            <span
              style={{
                position: "absolute",
                right: 10,
                width: 2,
                height: 14,
                background: "#58a6ff",
                animation: "blink 1s infinite",
              }}
            />
          )}
        </div>

        {connectionState}
        {dnsIndicator}
        {requestIndicator}

        {/* Reload button */}
        <button style={{ background: "none", border: "none", color: "#8b949e", cursor: "pointer", padding: 4 }}>
          ⟳
        </button>
      </div>

      {/* Page Content */}
      <div style={{ flex: 1, overflow: "auto" }}>{pageContent}</div>

      {/* Status bar */}
      <div
        style={{
          height: 20,
          background: "#161b22",
          borderTop: "1px solid #30363d",
          display: "flex",
          alignItems: "center",
          padding: "0 12px",
          fontSize: 10,
          color: "#8b949e",
          fontFamily: "'JetBrains Mono', monospace",
        }}
      >
        {established && <span>🔒 Secure connection</span>}
        {showDNSQuery && queryProgress > 0 && <span>🔍 Resolving DNS...</span>}
        {showRequest && requestProgress > 0 && <span>📡 Sending request...</span>}
        {showRequest && responseProgress > 0 && <span>✅ Response received</span>}
      </div>

      <style jsx>{`
        @keyframes spin {
          to { transform: rotate(360deg); }
        }
        @keyframes blink {
          50% { opacity: 0; }
        }
        @keyframes pulse {
          50% { opacity: 0.5; }
        }
      `}</style>
    </AbsoluteFill>
  );
};