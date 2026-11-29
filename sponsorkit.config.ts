import { defineConfig, tierPresets } from 'sponsorkit'
import {
  THEME_PALETTES,
  decorateLiveBannerSvg,
  renderStarterBannerSvg,
} from './scripts/render_starter_banner.mjs'

type BannerTheme = 'light' | 'dark'

function sanitizeSponsorUrl(rawUrl?: string): string | undefined {
  if (typeof rawUrl !== 'string') {
    return undefined
  }
  const trimmed = rawUrl.trim()
  if (!trimmed) {
    return undefined
  }
  try {
    const parsed = new URL(trimmed)
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
      return undefined
    }
    return parsed.href.replace(/&/g, '&amp;')
  } catch {
    return undefined
  }
}

function buildSvgInlineCss(theme: BannerTheme): string {
  const palette = THEME_PALETTES[theme]
  return `
    text { fill: ${palette.textMuted}; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
    .sponsorkit-tier-title { font-weight: 600; font-size: 18px; fill: ${palette.textPrimary}; }
    .sponsorkit-name { fill: ${palette.textMuted}; font-size: 13px; }
    .sponsorkit-link { cursor: pointer; }
  `
}

function createBannerPostProcessor(theme: BannerTheme) {
  return (svg: string): string => {
    if (!svg || !svg.includes('class="sponsorkit-link"')) {
      return renderStarterBannerSvg(theme)
    }
    return decorateLiveBannerSvg(svg, theme)
  }
}

export default defineConfig({
  github: {
    login: 'FrankXLT',
    type: 'user',
  },
  outputDir: '.',
  name: 'sponsors',
  cacheFile: '.cache/sponsorkit.json',
  width: 800,
  renderer: 'tiers',
  formats: ['svg'],
  includePastSponsors: true,
  prorateOnetime: true,
  includePrivate: false,
  tiers: [
    {
      title: 'MAX-10 + VERIFY-10 · Full-Context ($10/mo) / Verification Pass ($10)',
      monthlyDollars: 10,
      preset: tierPresets.large,
    },
    {
      title: 'LOOP-5 + SPARK-5 · Steady Loop ($5/mo) / Prompt Spark ($5)',
      monthlyDollars: 5,
      preset: tierPresets.medium,
    },
    {
      title: 'CTX-2 · Context Sip ($2/mo)',
      preset: tierPresets.base,
    },
    {
      title: 'Past Supporters · Token Tip Jar Alumni',
      monthlyDollars: -1,
      preset: tierPresets.xs,
    },
  ],
  svgInlineCSS: buildSvgInlineCss('light'),
  onSponsorsReady(sponsors) {
    for (const entry of sponsors) {
      if (!entry?.sponsor) {
        continue
      }
      entry.sponsor.websiteUrl = sanitizeSponsorUrl(entry.sponsor.websiteUrl)
      entry.sponsor.linkUrl = sanitizeSponsorUrl(entry.sponsor.linkUrl)
    }
    return sponsors
  },
  renders: [
    {
      name: 'sponsors',
      svgInlineCSS: buildSvgInlineCss('light'),
      onSvgGenerated: createBannerPostProcessor('light'),
    },
    {
      name: 'sponsors-dark',
      svgInlineCSS: buildSvgInlineCss('dark'),
      onSvgGenerated: createBannerPostProcessor('dark'),
    },
  ],
})
