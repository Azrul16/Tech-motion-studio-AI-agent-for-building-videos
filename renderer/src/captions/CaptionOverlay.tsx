/* TechMotion Studio V2 - Caption Overlay Component */
import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame } from "remotion";
import { getFontFamily } from "../shared/fonts";

interface CaptionSegment {
  start_frame: number;
  end_frame: number;
  text: string;
  highlight_words?: string[];
}

interface CaptionOverlayProps {
  segments: CaptionSegment[];
  fps: number;
  orientation: "landscape" | "portrait";
  style?: "burned" | "overlay";
  safeArea?: boolean;
}

interface CaptionStyle {
  fontSize: number;
  lineHeight: number;
  maxWidth: number;
  bottom: number;
  padding: string;
  background: string;
  borderRadius: number;
  color: string;
  highlightColor: string;
  fontFamily: string;
}

// Default caption styles per orientation
const CAPTION_STYLES: Record<string, CaptionStyle> = {
  landscape: {
    fontSize: 36,
    lineHeight: 1.4,
    maxWidth: 2200,
    bottom: 120,
    padding: "16px 24px",
    background: "rgba(13, 17, 23, 0.85)",
    borderRadius: 8,
    color: "#e6edf3",
    highlightColor: "#58a6ff",
    fontFamily: "ui",
  },
  portrait: {
    fontSize: 32,
    lineHeight: 1.4,
    maxWidth: 1200,
    bottom: 180,
    padding: "14px 20px",
    background: "rgba(13, 17, 23, 0.85)",
    borderRadius: 8,
    color: "#e6edf3",
    highlightColor: "#58a6ff",
    fontFamily: "ui",
  },
};

function highlightText(text: string, highlightWords: string[] = [], highlightColor: string): React.ReactNode {
  if (!highlightWords || highlightWords.length === 0) {
    return text;
  }

  // Split text and highlight matching words
  const words = text.split(/(\s+)/);
  return words.map((word, idx) => {
    const cleanWord = word.replace(/[^\wঀ-৿]/g, '');
    const isHighlighted = highlightWords.some(hw =>
      hw.toLowerCase() === cleanWord.toLowerCase()
    );

    if (isHighlighted && cleanWord) {
      return <span key={idx} style={{ color: highlightColor, fontWeight: 600 }}>{word}</span>;
    }
    return <span key={idx}>{word}</span>;
  });
}

export const CaptionOverlay: React.FC<CaptionOverlayProps> = ({
  segments,
  fps = 30,
  orientation = "landscape",
  style = "burned",
  safeArea = true,
}) => {
  const frame = useCurrentFrame();
  const currentTime = frame / fps;

  // Find active caption segment
  const activeSegment = segments.find(
    s => frame >= s.start_frame && frame < s.end_frame
  );

  if (!activeSegment) {
    return null;
  }

  const styleConfig = CAPTION_STYLES[orientation];
  const segmentProgress = (frame - activeSegment.start_frame) / (activeSegment.end_frame - activeSegment.start_frame);

  // Fade in/out at segment boundaries
  const fadeInFrames = Math.min(15, (activeSegment.end_frame - activeSegment.start_frame) * 0.1);
  const fadeOutFrames = Math.min(15, (activeSegment.end_frame - activeSegment.start_frame) * 0.1);

  let opacity = 1;
  if (segmentProgress < fadeInFrames / (activeSegment.end_frame - activeSegment.start_frame)) {
    opacity = segmentProgress / (fadeInFrames / (activeSegment.end_frame - activeSegment.start_frame));
  } else if (segmentProgress > 1 - fadeOutFrames / (activeSegment.end_frame - activeSegment.start_frame)) {
    opacity = (1 - segmentProgress) / (fadeOutFrames / (activeSegment.end_frame - activeSegment.start_frame));
  }

  // Determine font family based on text content
  const fontFamily = getFontFamily(activeSegment.text);

  const captionStyles: React.CSSProperties = {
    position: "absolute",
    bottom: safeArea ? styleConfig.bottom : styleConfig.bottom / 2,
    left: "50%",
    transform: "translateX(-50%)",
    maxWidth: styleConfig.maxWidth,
    padding: styleConfig.padding,
    background: styleConfig.background,
    borderRadius: styleConfig.borderRadius,
    color: styleConfig.color,
    fontSize: styleConfig.fontSize,
    lineHeight: styleConfig.lineHeight,
    fontFamily: fontFamily,
    textAlign: "center",
    opacity,
    pointerEvents: "none",
    zIndex: 1000,
    boxShadow: "0 4px 24px rgba(0,0,0,0.4)",
    backdropFilter: "blur(4px)",
    WebkitBackdropFilter: "blur(4px)",
  };

  // Split into lines if too long (simple word wrap)
  const words = activeSegment.text.split(" ");
  const lines: string[] = [];
  let currentLine = "";

  for (const word of words) {
    const testLine = currentLine ? `${currentLine} ${word}` : word;
    // Rough character estimate for max width
    if (testLine.length > 80 && currentLine) {
      lines.push(currentLine);
      currentLine = word;
    } else {
      currentLine = testLine;
    }
  }
  if (currentLine) lines.push(currentLine);

  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div style={captionStyles}>
        {lines.map((line, lineIdx) => (
          <div key={lineIdx} style={{ display: "inline" }}>
            {highlightText(line, activeSegment.highlight_words, styleConfig.highlightColor)}
            {lineIdx < lines.length - 1 && <br />}
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};

// Multi-line caption for longer text
interface MultiLineCaptionProps {
  segments: CaptionSegment[];
  fps: number;
  orientation: "landscape" | "portrait";
  maxLines?: number;
}

export const MultiLineCaption: React.FC<MultiLineCaptionProps> = ({
  segments,
  fps = 30,
  orientation = "landscape",
  maxLines = 2,
}) => {
  const frame = useCurrentFrame();

  const activeSegment = segments.find(
    s => frame >= s.start_frame && frame < s.end_frame
  );

  if (!activeSegment) return null;

  const styleConfig = CAPTION_STYLES[orientation];
  const segmentProgress = (frame - activeSegment.start_frame) / (activeSegment.end_frame - activeSegment.start_frame);

  // Fade
  const fadeFrames = Math.min(15, (activeSegment.end_frame - activeSegment.start_frame) * 0.1);
  let opacity = 1;
  if (segmentProgress < fadeFrames / (activeSegment.end_frame - activeSegment.start_frame)) {
    opacity = segmentProgress / (fadeFrames / (activeSegment.end_frame - activeSegment.start_frame));
  } else if (segmentProgress > 1 - fadeFrames / (activeSegment.end_frame - activeSegment.start_frame)) {
    opacity = (1 - segmentProgress) / (fadeFrames / (activeSegment.end_frame - activeSegment.start_frame));
  }

  const fontFamily = getFontFamily(activeSegment.text);

  // Smart line breaking
  const words = activeSegment.text.split(" ");
  const lines: string[] = [];
  let currentLine = "";

  for (const word of words) {
    const testLine = currentLine ? `${currentLine} ${word}` : word;
    if (testLine.length > 70 && currentLine) {
      lines.push(currentLine);
      currentLine = word;
    } else {
      currentLine = testLine;
    }
  }
  if (currentLine) lines.push(currentLine);

  // Limit lines
  const displayLines = lines.slice(0, maxLines);
  const hasOverflow = lines.length > maxLines;

  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <div
        style={{
          position: "absolute",
          bottom: safeArea ? styleConfig.bottom : styleConfig.bottom / 2,
          left: "50%",
          transform: "translateX(-50%)",
          maxWidth: styleConfig.maxWidth,
          padding: styleConfig.padding,
          background: styleConfig.background,
          borderRadius: styleConfig.borderRadius,
          color: styleConfig.color,
          fontSize: styleConfig.fontSize,
          lineHeight: styleConfig.lineHeight,
          fontFamily: fontFamily,
          textAlign: "center",
          opacity,
          pointerEvents: "none",
          zIndex: 1000,
          boxShadow: "0 4px 24px rgba(0,0,0,0.4)",
        }}
      >
        {displayLines.map((line, idx) => (
          <div key={idx} style={{ display: "inline" }}>
            {highlightText(line, activeSegment.highlight_words, styleConfig.highlightColor)}
            {idx < displayLines.length - 1 && <br />}
          </div>
        ))}
        {hasOverflow && (
          <div style={{ fontSize: styleConfig.fontSize * 0.7, opacity: 0.7, marginTop: 4 }}>
            ... (+{lines.length - maxLines} more lines)
          </div>
        )}
      </div>
    </AbsoluteFill>
  );
};

// Caption data converter from alignment
export function alignmentToCaptions(
  alignment: any, // NarrationAlignment
  fps: number = 30
): CaptionSegment[] {
  if (!alignment?.aligned_clauses) return [];

  return alignment.aligned_clauses.map((clause: any) => ({
    start_frame: clause.start_frame,
    end_frame: clause.end_frame,
    text: clause.script_text || clause.asr_text || "",
    highlight_words: clause.matched_words || [],
  }));
}

// SRT/VTT to caption segments
export function srtToCaptions(srtContent: string, fps: number = 30): CaptionSegment[] {
  const segments: CaptionSegment[] = [];
  const blocks = srtContent.trim().split(/\n\s*\n/);

  for (const block of blocks) {
    const lines = block.trim().split("\n");
    if (lines.length < 3) continue;

    // Parse timestamp line (e.g., "00:00:01,500 --> 00:00:04,200")
    const timeMatch = lines[1].match(/(\d{2}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[,.]\d{3})/);
    if (!timeMatch) continue;

    const startTime = parseTimestamp(timeMatch[1]);
    const endTime = parseTimestamp(timeMatch[2]);

    const text = lines.slice(2).join("\n");

    segments.push({
      start_frame: Math.round(startTime * fps),
      end_frame: Math.round(endTime * fps),
      text,
    });
  }

  return segments;
}

function parseTimestamp(ts: string): number {
  // Handle both SRT (,) and VTT (.) formats
  const normalized = ts.replace(",", ".");
  const [time, ms] = normalized.split(".");
  const [hours, minutes, seconds] = time.split(":").map(Number);
  return hours * 3600 + minutes * 60 + seconds + Number(ms) / 1000;
}

// VTT to caption segments
export function vttToCaptions(vttContent: string, fps: number = 30): CaptionSegment[] {
  const segments: CaptionSegment[] = [];
  const lines = vttContent.trim().split("\n");

  let i = 0;
  while (i < lines.length) {
    const line = lines[i].trim();

    // Skip WEBVTT header and empty lines
    if (line === "WEBVTT" || line === "" || line.startsWith("NOTE")) {
      i++;
      continue;
    }

    // Check for timestamp line
    const timeMatch = line.match(/(\d{2}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2}[,.]\d{3})/);
    if (timeMatch) {
      const startTime = parseTimestamp(timeMatch[1]);
      const endTime = parseTimestamp(timeMatch[2]);

      // Collect caption text (may span multiple lines)
      let text = "";
      i++;
      while (i < lines.length && lines[i].trim() !== "") {
        text += (text ? "\n" : "") + lines[i].trim();
        i++;
      }

      if (text) {
        segments.push({
          start_frame: Math.round(startTime * fps),
          end_frame: Math.round(endTime * fps),
          text,
        });
      }
    }
    i++;
  }

  return segments;
}