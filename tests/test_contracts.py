"""Contract verification suite for FrankXLT/.github (WF-01, WF-02, WF-03)."""

from __future__ import annotations

from http.server import ThreadingHTTPServer
import json
import re
import subprocess
import sys
import threading
import unittest
from urllib.request import urlopen
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from preview_profile import _PreviewHandler, markdown_to_html, render_markdown_document  # noqa: E402

TIER_CODES = ("SPARK-5", "VERIFY-10", "CTX-2", "LOOP-5", "MAX-10")
OAW_URLS = (
    "https://oaworkbench.org/",
    "https://projects.oaworkbench.org/",
    "https://learn.oaworkbench.org/",
    "https://research.oaworkbench.org/",
)


def _read_text(rel_path: str) -> str:
    return (REPO_ROOT / rel_path).read_text(encoding="utf-8")


def _load_yaml(rel_path: str) -> dict:
    data = yaml.safe_load(_read_text(rel_path))
    assert isinstance(data, dict), f"Expected mapping in {rel_path}"
    return data


def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


class RepoContractTests(unittest.TestCase):
    """Structural and content invariants across all repository contracts."""

    def test_gitignore_exclusions(self) -> None:
        lines = {
            line.strip()
            for line in _read_text(".gitignore").splitlines()
            if line.strip() and not line.strip().startswith("#")
        }
        for entry in ("node_modules/", ".cache/", ".venv/", "__pycache__/", ".env"):
            self.assertIn(entry, lines)

    def test_package_json_contract(self) -> None:
        pkg = json.loads(_read_text("package.json"))
        self.assertIs(pkg.get("private"), True)
        self.assertIn("sponsorkit", pkg.get("devDependencies", {}))
        scripts = pkg.get("scripts", {})
        for name in ("sponsors:starter", "sponsors:starter:check", "sponsors:sync"):
            self.assertIn(name, scripts)

    def test_sponsorkit_config_contract(self) -> None:
        src = _read_text("sponsorkit.config.ts")
        expected_tokens = (
            "login: 'FrankXLT'",
            "type: 'user'",
            "outputDir: '.'",
            "name: 'sponsors'",
            "width: 800",
            "includePastSponsors: true",
            "prorateOnetime: true",
            "includePrivate: false",
            "onSponsorsReady",
            "onSvgGenerated",
            "renderStarterBannerSvg",
            "decorateLiveBannerSvg",
            "renders:",
            "name: 'sponsors-dark'",
        )
        for token in expected_tokens:
            self.assertIn(token, src)

        tiers_match = re.search(r"tiers:\s*\[(.*?)\]\s*,", src, re.DOTALL)
        self.assertIsNotNone(tiers_match, "tiers array missing in sponsorkit.config.ts")
        blocks = re.findall(r"\{([^{}]+)\}", tiers_match.group(1))
        self.assertGreaterEqual(len(blocks), 4)

        thresholds: set[str] = set()
        catch_alls: list[str] = []
        for block in blocks:
            title_match = re.search(r"title:\s*(['\"])(.*?)\1", block)
            self.assertIsNotNone(title_match, f"Tier missing title in: {block}")
            self.assertNotIn(" & ", title_match.group(2))
            m = re.search(r"monthlyDollars:\s*(-?\d+)", block)
            if m:
                thresholds.add(m.group(1))
            else:
                catch_alls.append(block)

        self.assertEqual(thresholds, {"10", "5", "-1"})
        self.assertEqual(len(catch_alls), 1)
        self.assertIn("CTX-2", catch_alls[0])

    def test_sponsors_svg_structure(self) -> None:
        expected_palettes = {
            "sponsors.svg": ("#f6f8fa", "#ffffff", "#1f2328"),
            "sponsors-dark.svg": ("#161b22", "#0d1117", "#f0f6fc"),
        }
        for filename, palette_tokens in expected_palettes.items():
            svg_text = _read_text(filename)
            root = ET.fromstring(svg_text)
            self.assertTrue(root.tag.endswith("svg"), filename)
            self.assertEqual(root.attrib.get("width"), "800", filename)

            tags = [_local_tag(el.tag) for el in root.iter()]
            self.assertNotIn("script", tags)
            self.assertNotRegex(svg_text, r"url\(\s*['\"]?https?://")

            is_live_wall = 'class="sponsorkit-link"' in svg_text
            for el in root.iter():
                tag_name = _local_tag(el.tag)
                for attr_name, attr_val in el.attrib.items():
                    if attr_name.endswith("href") or attr_name in {"src", "xlink:href"}:
                        if tag_name == "image":
                            self.assertNotRegex(attr_val, r"^https?://")
                            if is_live_wall:
                                self.assertTrue(attr_val.startswith("data:image/"))

            if not is_live_wall:
                self.assertIn("title", tags)
                self.assertIn("desc", tags)
                self.assertNotIn("image", tags)
                for token in palette_tokens:
                    self.assertIn(token, svg_text, f"Missing palette token {token} in {filename}")
                full_text = "".join(root.itertext())
                for code in TIER_CODES:
                    self.assertIn(code, full_text)

    def test_starter_banner_generator_check(self) -> None:
        proc = subprocess.run(
            ["node", str(SCRIPTS_DIR / "render_starter_banner.mjs"), "--check"],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            proc.returncode,
            0,
            msg=f"render_starter_banner --check failed:\n{proc.stdout}\n{proc.stderr}",
        )

        probe_js = (
            "import { decorateLiveBannerSvg } from './scripts/render_starter_banner.mjs';\n"
            "const sample = '<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"800\" height=\"240\" viewBox=\"0 0 800 240\">"
            "<style>.sponsorkit-name{}</style><g class=\"sponsorkit-link\"/></svg>';\n"
            "const light = decorateLiveBannerSvg(sample, 'light');\n"
            "const dark = decorateLiveBannerSvg(sample, 'dark');\n"
            "const idem = decorateLiveBannerSvg(dark, 'dark');\n"
            "console.log(JSON.stringify({ light, dark, idem }));\n"
        )
        node_proc = subprocess.run(
            ["node", "--input-type=module"],
            input=probe_js,
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        rendered = json.loads(node_proc.stdout)
        for theme_key, bg_hex, stroke_hex in (
            ("light", "#f6f8fa", "#d0d7de"),
            ("dark", "#161b22", "#30363d"),
        ):
            svg_out = rendered[theme_key]
            root = ET.fromstring(svg_out)
            self.assertTrue(root.tag.endswith("svg"))
            self.assertEqual(svg_out.count('class="sponsorkit-canvas"'), 1)
            self.assertIn(f'fill="{bg_hex}"', svg_out)
            self.assertIn(f'stroke="{stroke_hex}"', svg_out)
            self.assertIn('width="798" height="238"', svg_out)
        self.assertEqual(rendered["idem"], rendered["dark"])

    def test_funding_and_issue_template_config(self) -> None:
        funding = _load_yaml(".github/FUNDING.yml")
        self.assertIn("FrankXLT", funding.get("github", []))
        self.assertIn(
            "https://github.com/FrankXLT/.github#supporters-hall-of-fame",
            funding.get("custom", []),
        )

        config = _load_yaml(".github/ISSUE_TEMPLATE/config.yml")
        self.assertIs(config.get("blank_issues_enabled"), False)
        links = config.get("contact_links", [])
        self.assertEqual(len(links), 3)
        urls = [link.get("url", "") for link in links]
        self.assertIn("https://projects.oaworkbench.org/", urls)
        self.assertTrue(any("SECURITY.md" in url for url in urls))
        self.assertIn("https://github.com/sponsors/FrankXLT", urls)

    def test_issue_templates_fields(self) -> None:
        bug = _load_yaml(".github/ISSUE_TEMPLATE/bug_report.yml")
        for key in ("name", "title", "labels", "body"):
            self.assertIn(key, bug)
        bug_fields = {item.get("id"): item for item in bug["body"] if "id" in item}
        for field_id in ("summary", "steps", "expected_actual"):
            self.assertIn(field_id, bug_fields)
            self.assertIs(bug_fields[field_id].get("validations", {}).get("required"), True)

        feat = _load_yaml(".github/ISSUE_TEMPLATE/feature_request.yml")
        feat_fields = {item.get("id"): item for item in feat["body"] if "id" in item}

        badge = feat_fields["supporter_badge"]
        self.assertEqual(badge.get("type"), "dropdown")
        self.assertIs(badge.get("validations", {}).get("required"), False)
        options_joined = "\n".join(badge.get("attributes", {}).get("options", []))
        for code in TIER_CODES:
            self.assertIn(code, options_joined)

        ack = feat_fields["spare_time_ack"]
        self.assertEqual(ack.get("type"), "checkboxes")
        ack_options = ack.get("attributes", {}).get("options", [])
        self.assertTrue(any(opt.get("required") is True for opt in ack_options))

    def test_workflows_contracts(self) -> None:
        sponsors_wf = _load_yaml(".github/workflows/sponsors.yml")
        triggers = sponsors_wf.get("on") or sponsors_wf.get(True)
        self.assertIsInstance(triggers, dict)
        self.assertIn("schedule", triggers)
        self.assertIn("workflow_dispatch", triggers)
        self.assertEqual(sponsors_wf.get("permissions", {}).get("contents"), "write")

        steps = sponsors_wf["jobs"]["update-sponsors"]["steps"]
        uses_list = [step.get("uses", "") for step in steps]
        self.assertIn("actions/checkout@v6", uses_list)
        node_steps = [s for s in steps if s.get("uses") == "actions/setup-node@v6"]
        self.assertEqual(len(node_steps), 1)
        self.assertEqual(str(node_steps[0].get("with", {}).get("node-version")), "24")

        token_step = next(s for s in steps if s.get("id") == "token_check")
        self.assertEqual(
            token_step.get("env", {}).get("SPONSORS_TOKEN"),
            "${{ secrets.SPONSORS_TOKEN }}",
        )
        self.assertIn("::notice::", token_step.get("run", ""))
        self.assertIn("sponsors-dark.svg", token_step.get("run", ""))
        self.assertIn("exit 0", token_step.get("run", ""))

        gen_steps = [
            s
            for s in steps
            if s.get("env", {}).get("SPONSORKIT_GITHUB_TOKEN")
            == "${{ secrets.SPONSORS_TOKEN }}"
        ]
        self.assertEqual(len(gen_steps), 1)

        commit_step = steps[-1]
        self.assertIn("sponsors.svg", commit_step.get("run", ""))
        self.assertIn("sponsors-dark.svg", commit_step.get("run", ""))

        ci_wf = _load_yaml(".github/workflows/ci.yml")
        ci_runs = "\n".join(
            step.get("run", "")
            for job in ci_wf["jobs"].values()
            for step in job.get("steps", [])
        )
        self.assertIn("unittest", ci_runs)
        self.assertIn("--check", ci_runs)

    def test_profile_readme_contract(self) -> None:
        text = _read_text("profile/README.md")
        for url in OAW_URLS:
            self.assertIn(url, text)

        for slug in ("agy-nexus-mcp", "quiet-ui-skills", "mcp-adv-netutils"):
            row = next((ln for ln in text.splitlines() if slug in ln), "")
            self.assertTrue(row, f"Missing table row for {slug}")
            self.assertIn("[Overview](", row)
            self.assertIn("[Docs](", row)
            self.assertIn("[GitHub](", row)

        for lic in ("AGPL-3.0-or-later", "Apache-2.0", "MIT"):
            self.assertIn(lic, text)

        self.assertIn("https://github.com/sponsors/FrankXLT", text)
        self.assertIn("<picture>", text)
        self.assertIn('media="(prefers-color-scheme: dark)"', text)
        self.assertIn("https://raw.githubusercontent.com/FrankXLT/.github/main/sponsors-dark.svg", text)
        self.assertIn("https://raw.githubusercontent.com/FrankXLT/.github/main/sponsors.svg", text)
        self.assertIn('width="800"', text)
        self.assertNotRegex(text, r"(?i)<hr\b")
        self.assertNotRegex(text, r"(?m)^\s*---+\s*$")

    def test_root_readme_support_security_workflows_docs(self) -> None:
        readme = _read_text("README.md")
        for code in TIER_CODES:
            self.assertIn(code, readme)
        self.assertIn("## Supporters Hall of Fame", readme)
        self.assertIn("<picture>", readme)
        self.assertIn("./sponsors-dark.svg", readme)
        self.assertIn("./sponsors.svg", readme)
        self.assertIn(
            "https://raw.githubusercontent.com/FrankXLT/.github/main/sponsors-dark.svg",
            readme,
        )
        self.assertIn(
            "https://raw.githubusercontent.com/FrankXLT/.github/main/sponsors.svg",
            readme,
        )

        support = _read_text("SUPPORT.md")
        for url in OAW_URLS:
            self.assertIn(url, support)
        self.assertIn("SECURITY.md", support)
        self.assertIn("spare time", support.lower())

        security = _read_text("SECURITY.md")
        self.assertIn("Advisories", security)
        self.assertIn("Report a vulnerability", security)
        self.assertIn("spare time", security.lower())

        workflows_doc = _read_text("docs/WORKFLOWS.md")
        for token in (
            "workflow_delta=bootstrap",
            "WF-01",
            "WF-02",
            "WF-03",
            "Common Terms",
            "sponsors-dark.svg",
            "<picture>",
        ):
            self.assertIn(token, workflows_doc)

    def test_preview_renderer_smoke(self) -> None:
        cases = (
            ("/", REPO_ROOT / "profile" / "README.md"),
            ("/readme", REPO_ROOT / "README.md"),
        )
        for route, md_path in cases:
            rendered = render_markdown_document(md_path, route)
            self.assertIn("<main>", rendered)
            self.assertIn('<meta name="color-scheme" content="light dark" />', rendered)
            self.assertIn(":root{color-scheme:light dark;", rendered)
            self.assertNotIn(':root,:root[data-theme="white"]{color-scheme:light;', rendered)
            self.assertIn(':root:not([data-theme="white"]):not([data-theme="paper"]){color-scheme:dark;', rendered)
            self.assertIn('class="table-wrapper"', rendered)
            self.assertIn("<picture>", rendered)
            self.assertIn('data-base-media="(prefers-color-scheme: dark)"', rendered)
            self.assertIn('srcset="/sponsors-dark.svg"', rendered)
            self.assertIn('src="/sponsors.svg"', rendered)
            self.assertNotRegex(rendered, r'(?:src|srcset)=["\']https?://raw\.githubusercontent\.com')
            if route == "/":
                self.assertNotIn("raw.githubusercontent.com", rendered)

        _, xss_body = markdown_to_html('<p align="center"><img src="javascript:alert(1)"></p>')
        self.assertNotRegex(xss_body, r"(?i)<(?:img|a|picture|source)\b")
        self.assertNotRegex(xss_body, r"(?i)src\s*=\s*['\"]?javascript:")
        self.assertNotRegex(xss_body, r"(?i)href\s*=\s*['\"]?javascript:")

        malformed_cases = (
            '<p align="center"><picture><source media="(prefers-color-scheme: dark)" '
            'srcset="javascript:alert(1)" /><img src="./sponsors.svg" alt="ok" /></picture></p>',
            '<p align="center"><picture><source media="(prefers-color-scheme: dark)" '
            'srcset="https://example.com/ok.svg 1x, data:image/svg+xml,<svg/> 2x" />'
            '<img src="./sponsors.svg" alt="ok" /></picture></p>',
            '<p align="center"><source media="(prefers-color-scheme: dark)" srcset="javascript:alert(1)" />'
            '<a href="https://github.com/sponsors/FrankXLT"><img src="./sponsors.svg" alt="ok" /></a></p>',
        )
        for raw_html in malformed_cases:
            _, escaped_out = markdown_to_html(raw_html)
            self.assertNotRegex(escaped_out, r"(?i)<(?:picture|source|img)\b")

        _, note_body = markdown_to_html('<p align="center">plain note</p>')
        self.assertIn("plain note", note_body)
        self.assertNotRegex(note_body, r"(?i)<img\b")

        class _QuietPreviewHandler(_PreviewHandler):
            def log_message(self, format: str, *args: object) -> None:
                return None

        server = ThreadingHTTPServer(("127.0.0.1", 0), _QuietPreviewHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = server.server_address[1]
            for path, expected_ct, expected_token in (
                ("/sponsors.svg", "image/svg+xml", "#f6f8fa"),
                ("/sponsors-dark.svg", "image/svg+xml", "#161b22"),
                ("/", "text/html", "/sponsors-dark.svg"),
                ("/health", "application/json", '"status": "ok"'),
            ):
                with urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn(expected_ct, resp.headers.get("Content-Type", ""))
                    if expected_ct == "image/svg+xml":
                        self.assertIn("sandbox;", resp.headers.get("Content-Security-Policy", ""))
                    body_text = resp.read().decode("utf-8")
                    self.assertIn(expected_token, body_text)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
