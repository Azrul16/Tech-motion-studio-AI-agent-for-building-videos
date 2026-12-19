/* TechMotion Studio V2 - Code Editor Primitive */
import React from "react";
import { AbsoluteFill, interpolate } from "remotion";

interface CodeEditorProps {
  language: string;
  code: string;
  revealProgress: number; // 0 to 1
  theme?: "dark" | "light";
  fontSize?: number;
  readOnly?: boolean;
  highlightLine?: number;
  showCursor?: boolean;
  cursorLine?: number;
  cursorColumn?: number;
}

const themes = {
  dark: {
    background: "#0d1117",
    foreground: "#e6edf3",
    lineHighlight: "rgba(88, 166, 255, 0.1)",
    lineNumber: "#484f58",
    cursor: "#58a6ff",
    selection: "rgba(88, 166, 255, 0.3)",
    keyword: "#ff7b72",
    string: "#a5d6ff",
    comment: "#8b949e",
    function: "#d2a8ff",
    number: "#79c0ff",
    operator: "#ff7b72",
  },
  light: {
    background: "#ffffff",
    foreground: "#24292f",
    lineHighlight: "rgba(88, 166, 255, 0.1)",
    lineNumber: "#6e7781",
    cursor: "#0969da",
    selection: "rgba(9, 105, 218, 0.3)",
    keyword: "#cf222e",
    string: "#0a3069",
    comment: "#6e7781",
    function: "#8250df",
    number: "#0550ae",
    operator: "#cf222e",
  },
};

// Simple syntax highlighter for demo
function highlightCode(code: string, language: string, theme: typeof themes.dark) {
  const lines = code.split("\n");
  const keywords = {
    html: ["<!DOCTYPE", "html", "head", "body", "div", "span", "class", "id", "style", "script", "title", "meta", "button", "h1", "p", "a", "img"],
    css: ["body", "color", "background", "font", "margin", "padding", "display", "flex", "align", "justify", "border", "radius", "hover"],
    javascript: ["const", "let", "var", "function", "return", "if", "else", "for", "while", "addEventListener", "getElementById", "querySelector", "textContent", "style", "click"],
  };

  const langKeywords = keywords[language as keyof typeof keywords] || [];

  return lines.map((line, lineIndex) => {
    let highlighted = line
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/ /g, "&nbsp;");

    // Highlight strings
    highlighted = highlighted.replace(/(".*?"|'.*?'|`.*?`)/g, `<span style="color:${theme.string}">$1</span>`);

    // Highlight comments
    highlighted = highlighted.replace(/(\/\/.*|\/\*[\s\S]*?\*\/)/g, `<span style="color:${theme.comment}">$1</span>`);

    // Highlight numbers
    highlighted = highlighted.replace(/\b(\d+\.?\d*)\b/g, `<span style="color:${theme.number}">$1</span>`);

    // Highlight keywords
    langKeywords.forEach(kw => {
      const regex = new RegExp(`\\b${kw}\\b`, "g");
      highlighted = highlighted.replace(regex, `<span style="color:${theme.keyword}">${kw}</span>`);
    });

    return highlighted;
  });
}

export const CodeEditor: React.FC<CodeEditorProps> = ({
  language,
  code,
  revealProgress,
  theme = "dark",
  fontSize = 14,
  readOnly = false,
  highlightLine = -1,
  showCursor = false,
  cursorLine = 0,
  cursorColumn = 0,
}) => {
  const t = themes[theme];
  const lines = code.split("\n");
  const visibleLines = Math.ceil(lines.length * revealProgress);

  return (
    <AbsoluteFill
      style={{
        display: "flex",
        flexDirection: "column",
        background: t.background,
        border: "1px solid #30363d",
        borderRadius: 8,
        overflow: "hidden",
        fontFamily: "'JetBrains Mono', 'Fira Code', monospace",
        fontSize,
        lineHeight: 1.6,
        color: t.foreground,
        maxWidth: "100%",
      }}
    >
      {/* Editor Header */}
      <div
        style={{
          height: 32,
          background: "#161b22",
          borderBottom: "1px solid #30363d",
          display: "flex",
          alignItems: "center",
          padding: "0 12px",
          gap: 8,
          fontSize: 11,
          color: "#8b949e",
        }}
      >
        <div style={{ display: "flex", gap: 6 }}>
          <div style={{ width: 10, height: 10, borderRadius: "50%", background: "#ff5f57" }} />
          <div style={{ width: 10, height: 10, borderRadius: "50%", background: "#ffbd2e" }} />
          <div style={{ width: 10, height: 10, borderRadius: "50%", background: "#28ca42" }} />
        </div>
        <span>{language}</span>
        <div style={{ flex: 1 }} />
        <span>{lines.length} lines</span>
      </div>

      {/* Editor Content */}
      <div style={{ flex: 1, overflow: "auto", padding: "8px 12px" }}>
        <div style={{ display: "flex", minHeight: "100%" }}>
          {/* Line Numbers */}
          <div
            style={{
              paddingRight: 16,
              textAlign: "right",
              color: t.lineNumber,
              userSelect: "none",
              lineHeight: 1.6,
              minWidth: 40,
            }}
          >
            {lines.map((_, i) => (
              <div key={i} style={{ height: "1.6em" }}>
                {i + 1}
              </div>
            ))}
          </div>

          {/* Code Lines */}
          <div style={{ flex: 1, whiteSpace: "pre", lineHeight: 1.6 }}>
            {lines.map((line, i) => {
              const isHighlighted = i === highlightLine;
              const isVisible = i < visibleLines;
              const isCursorLine = showCursor && i === cursorLine;

              const highlightedCode = highlightCode(line, language, t)[i] || line;

              return (
                <div
                  key={i}
                  style={{
                    height: "1.6em",
                    opacity: isVisible ? 1 : 0,
                    transform: isVisible ? "translateX(0)" : "translateX(-20px)",
                    transition: "opacity 0.2s, transform 0.2s",
                    background: isHighlighted ? t.lineHighlight : "transparent",
                    borderRadius: 3,
                    padding: "0 4px",
                    position: "relative",
                  }}
                >
                  <span dangerouslySetInnerHTML={{ __html: highlightedCode }} />
                  {isCursorLine && (
                    <span
                      style={{
                        position: "absolute",
                        left: `${cursorColumn * fontSize * 0.6}px`,
                        top: 0,
                        bottom: 0,
                        width: 2,
                        background: t.cursor,
                        animation: "blink 1s infinite",
                      }}
                    />
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </div>

      <style jsx>{`
        @keyframes blink {
          50% { opacity: 0; }
        }
      `}</style>
    </AbsoluteFill>
  );
};