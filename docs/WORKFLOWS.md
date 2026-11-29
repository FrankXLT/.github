# Living Workflows Baseline — FrankXLT GitHub Community (FrankXLT/.github)

`workflow_delta=bootstrap`

This document defines the living workflows, community health defaults, and verification invariants for `FrankXLT/.github`. It serves as the source of truth for profile presentation, repository-wide sponsor/issue defaults, and automated supporters banner generation across the `FrankXLT` namespace.

---

## Common Terms Glossary

- **Public Profile Overview** (`profile/README.md`): Organization/community landing page rendered on GitHub's profile tab. Introduces Frank's engineering focus, links the four Open Agentic Workbench (OAW) spaces, indexes flagship open-source tools, and displays the Token Tip Jar invitation and theme-aware `<picture>` supporters banner.
- **Universal Sponsor Button** (`.github/FUNDING.yml`): Org-wide funding configuration inherited by all `FrankXLT` repositories, surfacing GitHub Sponsors (`FrankXLT`) and the `#supporters-hall-of-fame` custom link in the repository Sponsor modal.
- **Light and Dark Supporters Banners** (`sponsors.svg` + `sponsors-dark.svg` + `sponsorkit.config.ts`): Paired 800px vector graphics (default light `sponsors.svg` and deep-slate `sponsors-dark.svg`) generated deterministically by `scripts/render_starter_banner.mjs` in zero-sponsor fallback mode and by SponsorKit `renders` on live runs. Paired with `SPONSORS_TOKEN` missing-secret safety in CI so absent credentials never fail builds or overwrite either banner.
- **Theme-Aware Picture Embed**: Standard HTML `<picture>` element pairing `<source media="(prefers-color-scheme: dark)" srcset="...sponsors-dark.svg" />` with an `<img>` fallback to `sponsors.svg` across `profile/README.md`, `README.md`, and the copy-ready footer snippet.
- **Dark Preview Rendering**: Local preview server (`scripts/preview_profile.py`) serving `/sponsors-dark.svg` alongside `/sponsors.svg` and synchronizing `<picture>` media rules under `dark` / `dark-paper` themes so automated `390px`, `900px`, and `1440px` dark captures match GitHub dark theme behavior.
- **Token Tip Jar Tiers**: Five optional sponsorship tiers supporting open-source maintenance and AI/compute token costs with zero paywalls or priority SLAs:
  - `SPARK-5` — $5 one-time
  - `VERIFY-10` — $10 one-time
  - `CTX-2` — $2 monthly
  - `LOOP-5` — $5 monthly
  - `MAX-10` — $10 monthly
- **Default Issue Chooser** (`.github/ISSUE_TEMPLATE/config.yml`, `bug_report.yml`, `feature_request.yml`): Community default issue form suite with `blank_issues_enabled: false`, routing contributors to structured forms or external links (OAW Projects Hub, Private Security Vulnerability Reporting, and Token Tip Jar).

---

## Bound Workflows

### WF-01 — Public GitHub Profile Overview (390px, 900px, and 1440px)

- **Trigger**: A visitor opens the `FrankXLT` GitHub profile or renders `profile/README.md` across mobile (`390x844`), tablet (`900x1000`), and desktop (`1440x900`) viewports in light or dark theme.
- **Expected Behavior**:
  - Written in Frank's direct systems-engineering voice—active sentences, em-dashes, zero buzzwords.
  - Links directly to all four Open Agentic Workbench spaces:
    - `Home`: `https://oaworkbench.org/`
    - `Projects Hub`: `https://projects.oaworkbench.org/`
    - `Learn`: `https://learn.oaworkbench.org/`
    - `Research`: `https://research.oaworkbench.org/`
  - Presents a scannable tool table covering the three flagship repositories with their licenses and `Overview`, `Docs`, and `GitHub` links:
    - `Antigravity Nexus` — `AGPL-3.0-or-later`
    - `Quiet User Interface Skills` — `Apache-2.0 AND MIT`
    - `Advanced Network Utilities` — `MIT`
  - Displays the Token Tip Jar invitation directly above the theme-aware `<picture>` embed serving `sponsors-dark.svg` in dark mode and `sponsors.svg` in light mode at `800px` max width, with zero broken image icons or horizontal overflow across all three viewports.
- **Mirroring Consideration**: GitHub renders `FrankXLT/.github/profile/README.md` on Organization profiles, whereas personal user accounts render `FrankXLT/FrankXLT/README.md`. Keep `profile/README.md` as the canonical template here and mirror it to `FrankXLT/FrankXLT/README.md` if targeting a personal profile landing page.

### WF-02 — Universal Sponsor Button, Default Issue Chooser & Community Guides

- **Trigger**: A user clicks **Sponsor**, opens **New Issue**, or views **Support** / **Security** tabs on any `FrankXLT` repository lacking a local override.
- **Expected Behavior**:
  - `.github/FUNDING.yml` configures `github: [FrankXLT]` and a custom funding link to `#supporters-hall-of-fame`. Because `.github/FUNDING.yml` acts as the namespace default, it applies everywhere across `FrankXLT` repositories unless explicitly overridden.
  - `.github/ISSUE_TEMPLATE/config.yml` sets `blank_issues_enabled: false` and provides three external chooser links:
    1. **OAW Projects Hub** (`https://projects.oaworkbench.org/`)
    2. **Private Security Vulnerability Reporting** (`https://github.com/FrankXLT/.github/blob/main/SECURITY.md` / private advisory flow)
    3. **Token Tip Jar** (`https://github.com/sponsors/FrankXLT`)
  - `.github/ISSUE_TEMPLATE/bug_report.yml` provides structured bug intake (`summary`, `steps`, `expected_actual`, and optional sanitized `environment`).
  - `.github/ISSUE_TEMPLATE/feature_request.yml` provides feature and cross-repo idea intake containing:
    - The optional `supporter_badge` dropdown listing `CTX-2`, `LOOP-5`, `MAX-10`, `SPARK-5`, and `VERIFY-10`.
    - The required `spare_time_ack` spare-time, zero-obligation checkbox confirming that sponsorship does not buy priority support or SLA guarantees.
  - Root `SUPPORT.md` and `SECURITY.md` establish default community help and vulnerability disclosure paths. Sibling repositories that define their own local `ISSUE_TEMPLATE/`, `SUPPORT.md`, or `SECURITY.md` files keep their local overrides, while `.github/FUNDING.yml` applies universally.

### WF-03 — Daily Automated Supporters Wall & Secret-Missing Safety

- **Trigger**: GitHub Actions scheduled cron (`06:15 UTC` daily) or manual `workflow_dispatch` on `.github/workflows/sponsors.yml`.
- **Expected Behavior**:
  - Root `README.md` documents all 5 Token Tip Jar tiers (`SPARK-5`, `VERIFY-10`, `CTX-2`, `LOOP-5`, `MAX-10`), embeds the theme-aware `#supporters-hall-of-fame` `<picture>` (`sponsors-dark.svg` / `sponsors.svg`), and provides a copy-ready `<picture>` footer snippet for sibling repositories.
  - `.github/workflows/sponsors.yml` inspects `secrets.SPONSORS_TOKEN` before running Sponsorkit:
    - **When `SPONSORS_TOKEN` is absent**: logs a friendly notice explaining how to configure the secret, exits cleanly with status `0`, and preserves both `sponsors.svg` and `sponsors-dark.svg` untouched.
    - **When `SPONSORS_TOKEN` is present**: maps `SPONSORS_TOKEN` to `SPONSORKIT_GITHUB_TOKEN`, runs Sponsorkit using `sponsorkit.config.ts` `renders`, and commits updated `sponsors.svg` / `sponsors-dark.svg` only when content changes.
  - `sponsorkit.config.ts` sets `includePastSponsors: true`, `prorateOnetime: true`, `includePrivate: false`, sanitizes sponsor URLs in `onSponsorsReady`, and configures dual `renders` (`sponsors` and `sponsors-dark`) emitting light and deep-slate dark starter SVGs on zero public sponsors or framed live walls when public backers exist.

---

## Verification Invariants

1. **Automated Unit & Structural Checks**:
   - Run `python3 -B -m unittest discover -s tests -v` and confirm all checks pass with zero errors or skipped assertions.
   - Verifies `.gitignore`, `FUNDING.yml`, `ISSUE_TEMPLATE` schemas (`blank_issues_enabled: false`, tier dropdowns, spare-time checkbox), workflow YAML secret-missing safety, `sponsorkit.config.ts` dual-render flags, `sponsors.svg` + `sponsors-dark.svg` validity, `<picture>` embeds, and markdown links/content invariants.
2. **3-Viewport Light & Dark Visual Geometry Verification**:
   - Run `scripts/preview_profile.py` across `390x844` (mobile), `900x1000` (tablet), and `1440x900` (desktop) viewports in both `white` and `dark` themes.
   - Confirm zero broken image icons (`sponsors.svg` in light mode and `sponsors-dark.svg` in dark mode render cleanly at 800px max width), readable table layout, and zero horizontal clipping across all three viewports.
