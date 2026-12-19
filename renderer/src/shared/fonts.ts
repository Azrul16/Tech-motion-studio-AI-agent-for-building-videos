/* TechMotion Studio V2 - Font Configuration */

export const FONT_FAMILIES = {
  // Bengali fonts
  bengali: {
    primary: '"Hind Siliguri", "Noto Sans Bengali", system-ui',
    fallback: '"Noto Sans Bengali", "Hind Siliguri", system-ui',
    weights: [400, 500, 600, 700],
  },
  // Latin/UI fonts
  ui: {
    primary: '"Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui',
    fallback: 'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI"',
    weights: [400, 500, 600, 700],
  },
  // Monospace/code fonts
  mono: {
    primary: '"JetBrains Mono", "Fira Code", "Consolas", monospace',
    fallback: '"Fira Code", "Consolas", monospace',
    weights: [400, 500, 600, 700],
  },
} as const;

export const FONT_CSS = `
@font-face {
  font-family: 'Hind Siliguri';
  src: url('/fonts/HindSiliguri-Regular.woff2') format('woff2');
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Hind Siliguri';
  src: url('/fonts/HindSiliguri-Medium.woff2') format('woff2');
  font-weight: 500;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Hind Siliguri';
  src: url('/fonts/HindSiliguri-SemiBold.woff2') format('woff2');
  font-weight: 600;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Hind Siliguri';
  src: url('/fonts/HindSiliguri-Bold.woff2') format('woff2');
  font-weight: 700;
  font-style: normal;
  font-display: swap;
}

@font-face {
  font-family: 'Noto Sans Bengali';
  src: url('/fonts/NotoSansBengali-Regular.woff2') format('woff2');
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Noto Sans Bengali';
  src: url('/fonts/NotoSansBengali-Medium.woff2') format('woff2');
  font-weight: 500;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Noto Sans Bengali';
  src: url('/fonts/NotoSansBengali-SemiBold.woff2') format('woff2');
  font-weight: 600;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Noto Sans Bengali';
  src: url('/fonts/NotoSansBengali-Bold.woff2') format('woff2');
  font-weight: 700;
  font-style: normal;
  font-display: swap;
}

@font-face {
  font-family: 'Inter';
  src: url('/fonts/Inter-Regular.woff2') format('woff2');
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Inter';
  src: url('/fonts/Inter-Medium.woff2') format('woff2');
  font-weight: 500;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Inter';
  src: url('/fonts/Inter-SemiBold.woff2') format('woff2');
  font-weight: 600;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'Inter';
  src: url('/fonts/Inter-Bold.woff2') format('woff2');
  font-weight: 700;
  font-style: normal;
  font-display: swap;
}

@font-face {
  font-family: 'JetBrains Mono';
  src: url('/fonts/JetBrainsMono-Regular.woff2') format('woff2');
  font-weight: 400;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'JetBrains Mono';
  src: url('/fonts/JetBrainsMono-Medium.woff2') format('woff2');
  font-weight: 500;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'JetBrains Mono';
  src: url('/fonts/JetBrainsMono-SemiBold.woff2') format('woff2');
  font-weight: 600;
  font-style: normal;
  font-display: swap;
}
@font-face {
  font-family: 'JetBrains Mono';
  src: url('/fonts/JetBrainsMono-Bold.woff2') format('woff2');
  font-weight: 700;
  font-style: normal;
  font-display: swap;
}
`;

export function getFontFamily(text: string): string {
  // Detect if text contains Bengali characters
  const bengaliRegex = /[ঀ-৿]/;
  if (bengaliRegex.test(text)) {
    return FONT_FAMILIES.bengali.primary;
  }
  return FONT_FAMILIES.ui.primary;
}

export function getMonoFontFamily(): string {
  return FONT_FAMILIES.mono.primary;
}