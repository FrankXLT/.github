import { readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const VIEWBOX_WIDTH = 800;
const VIEWBOX_HEIGHT = 320;

export const STARTER_TIERS = Object.freeze([
  Object.freeze({
    code: "MAX-10",
    price: "$10/mo",
    label: "Full-Context Backer",
    cadence: "recurring",
  }),
  Object.freeze({
    code: "VERIFY-10",
    price: "$10 one-time",
    label: "Verification Pass",
    cadence: "one-time",
  }),
  Object.freeze({
    code: "LOOP-5",
    price: "$5/mo",
    label: "Steady Loop",
    cadence: "recurring",
  }),
  Object.freeze({
    code: "SPARK-5",
    price: "$5 one-time",
    label: "Prompt Spark",
    cadence: "one-time",
  }),
  Object.freeze({
    code: "CTX-2",
    price: "$2/mo",
    label: "Context Sip",
    cadence: "recurring",
  }),
]);

export const THEME_PALETTES = Object.freeze({
  light: Object.freeze({
    bgCanvas: "#f6f8fa",
    bgCard: "#ffffff",
    bgPill: "#ddf4ff",
    bgPrice: "#f6f8fa",
    border: "#d0d7de",
    borderCard: "#d0d7de",
    textPrimary: "#1f2328",
    textMuted: "#57606a",
    accent: "#0969da",
  }),
  dark: Object.freeze({
    bgCanvas: "#161b22",
    bgCard: "#0d1117",
    bgPill: "#13233a",
    bgPrice: "#161b22",
    border: "#30363d",
    borderCard: "#30363d",
    textPrimary: "#f0f6fc",
    textMuted: "#9198a1",
    accent: "#58a6ff",
  }),
});

export const BANNER_TARGETS = Object.freeze([
  Object.freeze({ filename: "sponsors.svg", theme: "light" }),
  Object.freeze({ filename: "sponsors-dark.svg", theme: "dark" }),
]);

function resolvePalette(theme) {
  return theme === "dark" ? THEME_PALETTES.dark : THEME_PALETTES.light;
}

function escapeXml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

function buildStyles(theme) {
  const p = resolvePalette(theme);
  return `<style>
    :root {
      --bg-canvas: ${p.bgCanvas};
      --bg-card: ${p.bgCard};
      --bg-pill: ${p.bgPill};
      --bg-price: ${p.bgPrice};
      --border: ${p.border};
      --border-card: ${p.borderCard};
      --text-primary: ${p.textPrimary};
      --text-muted: ${p.textMuted};
      --accent: ${p.accent};
    }
    .canvas { fill: var(--bg-canvas); stroke: var(--border); stroke-width: 1.5; }
    .divider { stroke: var(--border); stroke-width: 1; }
    .eyebrow {
      font: 700 11px/1.2 ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
      letter-spacing: 0.08em;
      fill: var(--accent);
    }
    .title {
      font: 700 19px/1.25 ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
      fill: var(--text-primary);
    }
    .pill-bg { fill: var(--bg-pill); stroke: var(--border); stroke-width: 1; }
    .pill-text {
      font: 600 11px/1 ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
      fill: var(--accent);
    }
    .tier-card { fill: var(--bg-card); stroke: var(--border-card); stroke-width: 1.2; }
    .tier-code {
      font: 700 13px/1 ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      fill: var(--accent);
    }
    .price-bg { fill: var(--bg-price); stroke: var(--border); stroke-width: 1; }
    .price-text {
      font: 600 11px/1 ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
      fill: var(--text-primary);
    }
    .tier-label {
      font: 500 13px/1.2 ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
      fill: var(--text-muted);
    }
    .footer {
      font: 500 11.5px/1.2 ui-sans-serif, -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
      fill: var(--text-muted);
    }
  </style>`;
}

function renderTierCard(tier, x, y, width, height) {
  const priceWidth = tier.price.length * 6.5 + 18;
  const priceX = x + width - 14 - priceWidth;
  const priceCenterX = priceX + priceWidth / 2;

  return [
    `  <g>`,
    `    <rect class="tier-card" x="${x}" y="${y}" width="${width}" height="${height}" rx="10"/>`,
    `    <text class="tier-code" x="${x + 14}" y="${y + 27}">${escapeXml(tier.code)}</text>`,
    `    <rect class="price-bg" x="${priceX}" y="${y + 12}" width="${priceWidth}" height="21" rx="10.5"/>`,
    `    <text class="price-text" x="${priceCenterX}" y="${y + 26}" text-anchor="middle">${escapeXml(tier.price)}</text>`,
    `    <text class="tier-label" x="${x + 14}" y="${y + 53}">${escapeXml(tier.label)}</text>`,
    `  </g>`,
  ].join("\n");
}

function renderTierRows() {
  const topRow = [
    renderTierCard(STARTER_TIERS[0], 28, 106, 365, 72),
    renderTierCard(STARTER_TIERS[1], 407, 106, 365, 72),
  ];
  const bottomRow = [
    renderTierCard(STARTER_TIERS[2], 28, 192, 238, 72),
    renderTierCard(STARTER_TIERS[3], 281, 192, 238, 72),
    renderTierCard(STARTER_TIERS[4], 534, 192, 238, 72),
  ];
  return [...topRow, ...bottomRow].join("\n");
}

export function renderStarterBannerSvg(theme = "light") {
  const title = "FrankXLT Supporters Hall of Fame — Token Tip Jar";
  const description =
    "Starter appreciation banner listing five optional spare-time tiers " +
    "(MAX-10, VERIFY-10, LOOP-5, SPARK-5, CTX-2) with zero paywalls or obligations.";

  return [
    `<svg xmlns="http://www.w3.org/2000/svg" width="${VIEWBOX_WIDTH}" height="${VIEWBOX_HEIGHT}" viewBox="0 0 ${VIEWBOX_WIDTH} ${VIEWBOX_HEIGHT}" role="img" aria-labelledby="banner-title banner-desc">`,
    `  <title id="banner-title">${escapeXml(title)}</title>`,
    `  <desc id="banner-desc">${escapeXml(description)}</desc>`,
    `  ${buildStyles(theme)}`,
    `  <rect class="canvas" x="1" y="1" width="798" height="318" rx="14"/>`,
    `  <text class="eyebrow" x="28" y="41">SUPPORTERS HALL OF FAME</text>`,
    `  <rect class="pill-bg" x="456" y="25" width="316" height="24" rx="12"/>`,
    `  <text class="pill-text" x="614" y="41" text-anchor="middle">Starter Wall · Waiting for First Public Backer</text>`,
    `  <text class="title" x="28" y="72">Token Tip Jar · Zero Paywalls, Zero Obligations</text>`,
    `  <line class="divider" x1="28" y1="92" x2="772" y2="92"/>`,
    renderTierRows(),
    `  <line class="divider" x1="28" y1="278" x2="772" y2="278"/>`,
    `  <text class="footer" x="400" y="301" text-anchor="middle">Choose Public visibility on GitHub Sponsors (github.com/sponsors/FrankXLT) to appear here automatically.</text>`,
    `</svg>`,
    "",
  ].join("\n");
}

export function decorateLiveBannerSvg(svg, theme = "light") {
  if (!svg || svg.includes('class="sponsorkit-canvas"')) {
    return svg;
  }
  const p = resolvePalette(theme);
  const vbMatch = svg.match(/viewBox="0 0 (\d+(?:\.\d+)?) (\d+(?:\.\d+)?)"/);
  const width = vbMatch ? Number(vbMatch[1]) : VIEWBOX_WIDTH;
  const height = vbMatch ? Number(vbMatch[2]) : VIEWBOX_HEIGHT;
  const frameRect = `<rect class="sponsorkit-canvas" x="1" y="1" width="${Math.max(10, width - 2)}" height="${Math.max(10, height - 2)}" rx="14" fill="${p.bgCanvas}" stroke="${p.border}" stroke-width="1.5"/>`;
  return svg.replace("</style>", `</style>\n${frameRect}`);
}

function checkBannerTarget(repoRoot, { filename, theme }) {
  const outputPath = resolve(repoRoot, filename);
  const expected = renderStarterBannerSvg(theme);
  let current = "";
  try {
    current = readFileSync(outputPath, "utf8");
  } catch {
    console.error(`Missing ${outputPath}; run node scripts/render_starter_banner.mjs first.`);
    return false;
  }
  if (current.includes('class="sponsorkit-link"')) {
    if (!current.trimStart().startsWith("<svg") || !current.includes('width="800"') || !expected.includes('width="800"')) {
      console.error(`Live SponsorKit wall or starter generator in ${filename} failed width="800" / <svg validation.`);
      return false;
    }
    console.log(`Live SponsorKit wall detected in ${filename}; starter generator verified cleanly.`);
    return true;
  }
  if (current !== expected) {
    console.error(`${filename} is out of date; run node scripts/render_starter_banner.mjs.`);
    return false;
  }
  console.log(`${filename} matches renderStarterBannerSvg("${theme}") byte-for-byte.`);
  return true;
}

function runCli(args) {
  const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..");
  if (args.includes("--check")) {
    const allOk = BANNER_TARGETS.every((target) => checkBannerTarget(repoRoot, target));
    if (!allOk) {
      process.exitCode = 1;
    }
    return;
  }
  for (const { filename, theme } of BANNER_TARGETS) {
    const outputPath = resolve(repoRoot, filename);
    const svg = renderStarterBannerSvg(theme);
    writeFileSync(outputPath, svg, "utf8");
    console.log(`Wrote ${outputPath} (${Buffer.byteLength(svg, "utf8")} bytes).`);
  }
}

if (process.argv[1] && pathToFileURL(process.argv[1]).href === import.meta.url) {
  runCli(process.argv.slice(2));
}
