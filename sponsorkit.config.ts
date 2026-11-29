import { defineConfig, tierPresets } from 'sponsorkit'
import { renderStarterBannerSvg } from './scripts/render_starter_banner.mjs'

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
  svgInlineCSS: `
    text { fill: #57606a; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }
    .sponsorkit-tier-title { font-weight: 600; font-size: 18px; fill: #1f2328; }
    .sponsorkit-name { fill: #57606a; font-size: 13px; }
    @media (prefers-color-scheme: dark) {
      text, .sponsorkit-name { fill: #8b949e; }
      .sponsorkit-tier-title { fill: #f0f6fc; }
    }
  `,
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
  onSvgGenerated(svg) {
    if (!svg || !svg.includes('class="sponsorkit-link"')) {
      return renderStarterBannerSvg()
    }
    return svg
  },
})
